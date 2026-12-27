"""What this machine draws, how busy it is and what the agents on it use, recorded over time.

Telegraf does the recording, set up by `config/telegraf/windows.conf`; this module starts it, looks after
it and adds its rows up. The rows are plain JSON lines under `~/.local/share/machine-usage/`, one file a
day, and nothing here or there sends them anywhere. docs/usage.md says what the numbers cover.
"""

import tomllib
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import TypedDict, cast

from invoke import Context, Exit, task

from . import scoop, tools, util, windows

_DATA = Path.home() / ".local" / "share" / "machine-usage"
_CURRENT = _DATA / "metrics.jsonl"
_LOG = Path.home() / ".local" / "state" / "telegraf" / "telegraf.log"
_CONFIG = Path.home() / ".config" / "telegraf" / "telegraf.conf"
_PRICES = Path.home() / ".config" / "machine-usage" / "config.toml"
_TASK = "PULSE usage recorder"

_JOULES_PER_WATT_HOUR = 3600
_PICO = 1e12
_LONGEST_GAP = 120  # seconds one reading of the graphics card may stand for
_FIVE_HOURS, _WEEK = 5 * 3600, 7 * 86400  # how long the two limits' windows last, in seconds
_DAILY_ROUND = 25 * 3600  # seconds until everything unchanged was written again, and some to spare
_SLOT = 300  # seconds: agents were at work in a slot if any session's spend grew in it


class Row(TypedDict):
    """One line of the store, as Telegraf's JSON format writes it."""

    name: str
    timestamp: int
    tags: dict[str, str]
    fields: dict[str, float]


@dataclass
class Agent:
    """One session: what it is, who started it, and what it used in the days asked for."""

    host: str
    model: str = "?"
    name: str = ""  # empty for one the user opened, which has no record
    kind: str = ""
    starter: str = ""
    spend_usd: float = 0
    slots: set[int] = field(default_factory=set)


class HostPrices(TypedDict, total=False):
    other_watts: float  # what no counter sees: board, memory, disks, fans
    supply_efficiency: float  # the share of what the wall gives that reaches the parts
    price_per_month: float  # the machine itself, its price spread over the months it is kept


class Prices(TypedDict, total=False):
    currency: str
    price_per_kwh: float
    hosts: dict[str, HostPrices]
    cloud: dict[str, float]  # a machine to compare with: its price for an hour


@dataclass
class Usage:
    """One host's numbers for one day, or for several added together."""

    days: int = 1
    minutes: int = 0
    processor_wh: float = 0
    graphics_wh: float = 0
    busy_sum: float = 0
    memory_peak: float = 0
    agent_slots: set[int] = field(default_factory=set)
    spend_usd: float = 0
    five_hour_peak: float = 0
    week_peak: float = 0
    five_hour_grown: float = 0
    week_grown: float = 0
    tokens: dict[str, float] = field(default_factory=lambda: defaultdict(float))

    @property
    def measured_kwh(self) -> float:
        return (self.processor_wh + self.graphics_wh) / 1000

    @property
    def hours(self) -> float:
        return self.minutes / 60

    @property
    def agent_hours(self) -> float:
        return len(self.agent_slots) * _SLOT / 3600

    @property
    def busy(self) -> float:
        return self.busy_sum / self.minutes if self.minutes else 0

    def add(self, other: Usage) -> None:
        self.days += other.days
        self.minutes += other.minutes
        self.processor_wh += other.processor_wh
        self.graphics_wh += other.graphics_wh
        self.busy_sum += other.busy_sum
        self.memory_peak = max(self.memory_peak, other.memory_peak)
        self.agent_slots |= other.agent_slots
        self.spend_usd += other.spend_usd
        self.five_hour_peak = max(self.five_hour_peak, other.five_hour_peak)
        self.week_peak = max(self.week_peak, other.week_peak)
        self.five_hour_grown += other.five_hour_grown
        self.week_grown += other.week_grown
        for kind, count in other.tokens.items():
            self.tokens[kind] += count


type Days = dict[tuple[str, date], Usage]


def rows_in(files: Iterable[Path]) -> Iterator[Row]:
    for path in files:
        with path.open(encoding="utf-8") as lines:
            for line in lines:
                try:
                    yield cast(Row, util.parse_json(line))
                except ValueError:
                    continue  # the line being written, or one a power cut left half done


def files_since(folder: Path, first: datetime) -> list[Path]:
    """The files that may hold rows from `first` on. One set aside earlier, which its name says, can't."""

    def set_aside(path: Path) -> float:
        stamp = path.stem.rpartition("-")[2]
        return float(stamp) if stamp.isdigit() else float("inf")

    return sorted(path for path in folder.rglob("metrics*.jsonl") if set_aside(path) >= first.timestamp())


def _growth(before: float | None, now: float) -> float:
    """How much a counter grew. One that is lower than before started again from nothing."""
    if before is None:
        return 0
    return now - before if now >= before else now


class Tally:
    """Adds rows up, oldest first. It remembers each counter's last value to know what a row adds."""

    def __init__(self, started: int, first: date = date.min, whole: bool = True) -> None:
        self.days: Days = defaultdict(Usage)
        self.agents: dict[str, Agent] = {}
        self._first: date = first  # agents are added up from this day on
        self._whole: bool = whole  # the rows go back to the start of the recording
        self._listed: float | None = None  # when every session there was had been seen
        self._window: dict[tuple[str, int, float], float] = {}
        self._started: int = started
        self._energy: dict[tuple[str, str], float] = {}
        self._graphics_at: dict[tuple[str, str], int] = {}
        self._spend: dict[tuple[str, str], float] = {}

    def add(self, row: Row) -> None:
        at, tags, values = row["timestamp"], row["tags"], row["fields"]
        host = tags.get("host", "?")
        day = self.days[host, datetime.fromtimestamp(at, UTC).astimezone().date()]
        match row["name"]:
            case "energy":
                counter = host, tags.get("instance", "")
                now = values.get("Energy_Raw", 0)
                day.processor_wh += _growth(self._energy.get(counter), now) / _PICO
                self._energy[counter] = now
            case "nvidia_smi" if "power_draw_mean" in values:
                card = host, tags.get("index", "")
                seconds = min(at - self._graphics_at.get(card, at), _LONGEST_GAP)
                day.graphics_wh += values["power_draw_mean"] * seconds / _JOULES_PER_WATT_HOUR
                self._graphics_at[card] = at
            case "cpu":
                day.minutes += 1
                day.busy_sum += values.get("usage_active", 0)
            case "mem":
                day.memory_peak = max(day.memory_peak, values.get("used", 0))
            case "claude_session":
                self._session(day, host, row)
                self._limits(day, host, row)
            case "agent_session":
                self._describe(host, row)
            case "head_office_sample":
                self._limits(day, host, row)
            case "claude_code.token.usage":
                day.tokens[tags.get("type", "?")] += values.get("gauge", 0)  # what is new since the row before
            case _:
                pass

    def _session(self, day: Usage, host: str, row: Row) -> None:
        at, values = row["timestamp"], row["fields"]
        if "cost_usd" in values:
            session, now = (host, row["tags"].get("session_id", "")), values["cost_usd"]
            before = self._spend.get(session)
            # The recorder lists every session there is when it starts, ended ones too, and again once a
            # day. One that began after such a round is new, so all it spent is.
            if self._listed is None:
                self._listed = at if self._whole else at + _DAILY_ROUND
            if before is None and at - values.get("duration_ms", 0) / 1000 >= self._listed and at > self._listed:
                before = 0
            agent = self.agents.setdefault(session[1], Agent(host))
            agent.model = row["tags"].get("model", agent.model)
            if grown := _growth(before, now):
                day.spend_usd += grown
                day.agent_slots.add(at // _SLOT)
                if datetime.fromtimestamp(at, UTC).astimezone().date() >= self._first:
                    agent.spend_usd += grown
                    agent.slots.add(at // _SLOT)
            self._spend[session] = now

    def _limits(self, day: Usage, host: str, row: Row) -> None:
        """Both limits belong to the account, and every session reports them as it last heard. So the
        highest share known of a window counts, and an ended session's is for a window that is over."""
        at, values = row["timestamp"], row["fields"]
        if values.get("five_hour_resets", 0) <= at:
            return
        five_hour, week = values.get("five_hour_pct", 0), values.get("week_pct", 0)
        day.five_hour_peak = max(day.five_hour_peak, five_hour)
        day.week_peak = max(day.week_peak, week)
        day.five_hour_grown += self._window_growth(host, _FIVE_HOURS, values["five_hour_resets"], five_hour)
        day.week_grown += self._window_growth(host, _WEEK, values.get("week_resets", 0), week)

    def _window_growth(self, host: str, length: int, resets: float, share: float) -> float:
        window = host, length, resets
        opened_since = resets - length >= self._started
        before = self._window.get(window, 0 if opened_since else share)
        self._window[window] = max(before, share)
        return max(0, share - before)

    def _describe(self, host: str, row: Row) -> None:
        said = cast(dict[str, str], cast(object, row["fields"]))
        agent = self.agents.setdefault(row["tags"].get("session_id", ""), Agent(host))
        agent.name, agent.kind = said.get("name", ""), said.get("kind", "")
        agent.starter = said.get("starter", "")


def tally(rows: Iterable[Row], first: date = date.min, whole: bool = True) -> Tally:
    ordered = sorted(rows, key=lambda row: row["timestamp"])
    adding = Tally(started=ordered[0]["timestamp"] if ordered else 0, first=first, whole=whole)
    for row in ordered:
        adding.add(row)
    return adding


@dataclass(frozen=True)
class Cost:
    """In kWh from the wall and in money. `estimated` says that a part of it is the user's own guess."""

    kwh: float
    electricity: float | None
    machine: float
    estimated: bool

    @property
    def total(self) -> float | None:
        return None if self.electricity is None else self.electricity + self.machine


def cost_of(usage: Usage, prices: Prices, host: str) -> Cost:
    own = prices.get("hosts", {}).get(host, {})
    other = own.get("other_watts", 0) * usage.hours / 1000
    kwh = (usage.measured_kwh + other) / own.get("supply_efficiency", 1)
    price = prices.get("price_per_kwh")
    return Cost(
        kwh=kwh,
        electricity=None if price is None else kwh * price,
        machine=own.get("price_per_month", 0) * usage.days * 12 / 365.25,
        estimated="other_watts" in own or "supply_efficiency" in own,
    )


def load_prices() -> Prices:
    if not _PRICES.is_file():
        return {}
    with _PRICES.open("rb") as file:
        return cast(Prices, cast(object, tomllib.load(file)))


def _cells(label: str, usage: Usage, cost: Cost) -> list[str]:
    return [
        label,
        f"{usage.hours:.1f}",
        f"{usage.processor_wh / 1000:.2f}",
        f"{usage.graphics_wh / 1000:.2f}",
        f"{cost.kwh:.2f}",
        "?" if cost.total is None else f"{cost.total:.2f}",
        f"{usage.busy:.0f}%",
        f"{usage.memory_peak / 1024**3:.0f}",
        f"{usage.agent_hours:.1f}",
        f"{usage.spend_usd:.2f}",
        f"{usage.five_hour_peak:.0f}% / {usage.week_peak:.0f}%",
    ]


def render(host: str, days: dict[date, Usage], prices: Prices) -> str:
    currency = prices.get("currency", "")
    total = Usage(days=0)
    rows: list[list[str]] = []
    for day, usage in sorted(days.items()):
        rows.append(_cells(day.isoformat(), usage, cost_of(usage, prices, host)))
        total.add(usage)
    cost = cost_of(total, prices, host)
    rows.append(_cells("total", total, cost))
    headers = ["day", "hours on", "CPU kWh", "GPU kWh", "kWh", f"cost {currency}".strip()]
    headers += ["CPU busy", "RAM peak GB", "agent hours", "API price USD", "5-hour / week peak"]
    lines = [host, "", util.markdown_table(headers, rows).rstrip(), ""]
    if cost.estimated:
        lines.append("kWh: processor and graphics card measured, the rest of the machine from your own estimate.")
    else:
        lines.append("kWh: processor and graphics card only, so less than the wall gives. See docs/usage.md.")
    if cost.electricity is None:
        lines.append(f"No price yet: set price_per_kwh in {_PRICES}.")
    lines.append(
        f"Limits used here and everywhere else on the account: {total.five_hour_grown:.0f} points of 5-hour windows, "
        f"{total.week_grown:.0f} points of the week."
    )
    if total.tokens:
        lines.append("Tokens: " + ", ".join(f"{kind} {count:,.0f}" for kind, count in sorted(total.tokens.items())))
    for name, hourly in prices.get("cloud", {}).items():
        while_working, while_on = hourly * total.agent_hours, hourly * total.hours
        lines.append(f"{name}: {while_working:.2f} for the agent hours, {while_on:.2f} for all hours on, {currency}")
    return "\n".join(lines)


def render_agents(agents: Iterable[Agent]) -> str:
    rows = [
        [
            agent.name or "opened by hand",
            agent.model,
            agent.kind,
            agent.starter,
            f"{len(agent.slots) * _SLOT / 3600:.1f}",
            f"{agent.spend_usd:.2f}",
        ]
        for agent in sorted(agents, key=lambda agent: -agent.spend_usd)
        if agent.spend_usd
    ]
    return util.markdown_table(["agent", "model", "kind", "started by", "hours", "API price USD"], rows).rstrip()


@task(
    help={
        "days": "How many days to add up, today included (default: 7)",
        "agents": "List every session too: its model, its kind, who started it and what it spent",
    }
)
def report(c: Context, days: int = 7, agents: bool = False):
    """Add up what each machine drew, cost and did, day by day, and set it against cloud prices.

    Prices and the estimate for what cannot be measured come from ~/.config/machine-usage/config.toml.
    """
    today = datetime.now().astimezone().date()
    first = today - timedelta(days=days - 1)
    # Two days more than asked: every counter has a row at least once a day, and the first one only
    # says where counting starts.
    start = datetime.combine(first, datetime.min.time()).astimezone() - timedelta(days=2)
    by_host: dict[str, dict[date, Usage]] = defaultdict(dict)
    files = files_since(_DATA, start)
    found = tally(rows_in(files), first, whole=len(files) == len(files_since(_DATA, datetime.fromtimestamp(0, UTC))))
    for (host, day), usage in found.days.items():
        if day >= first:
            by_host[host][day] = usage
    if not by_host:
        raise Exit(f"[usage] nothing recorded in {_DATA} for these days; `inv usage.record` starts recording")
    prices = load_prices()
    print("\n\n".join(render(host, usages, prices) for host, usages in sorted(by_host.items())))
    if agents:
        print("\n" + render_agents(found.agents.values()))


def recorder_command() -> tuple[str, str]:
    """The program and its arguments. `conhost --headless` gives a console program no window."""
    program = scoop.root() / "apps" / "telegraf" / "current" / "telegraf.exe"
    extra = _CONFIG.parent / "telegraf.d"
    return "conhost.exe", f'--headless "{program}" --config "{_CONFIG}" --config-directory "{extra}"'


def _register_script() -> str:
    """A task of the user's own, without admin. One that starts at sign-in would need it, so this starts
    every 5 minutes and does nothing while the recorder runs. That also brings it back if it ever ends.

    Priority 5 is normal. The default, 7, also puts its disk reads last, and on a busy PC it then took
    minutes to start."""
    program, arguments = recorder_command()
    return f"""
$action = New-ScheduledTaskAction -Execute {windows.quote(program)} -Argument {windows.quote(arguments)}
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -Priority 5
$null = Register-ScheduledTask {windows.quote(_TASK)} -Action $action -Trigger $trigger -Settings $settings -Force
Start-ScheduledTask {windows.quote(_TASK)}
"""


# The task first, so that it cannot start the recorder again, and then the recorder itself: ending the task
# ends only the conhost around it. Another Telegraf, with settings that are not ours, is left alone.
_STOP = f"""
Get-ScheduledTask | Where-Object TaskName -eq {windows.quote(_TASK)} | Unregister-ScheduledTask -Confirm:$false
$ours = Get-CimInstance Win32_Process -Filter "Name='telegraf.exe'" |
    Where-Object {{ "$($_.CommandLine)".Contains({windows.quote(_CONFIG)}) }}
foreach ($one in $ours) {{
    Stop-Process -Id $one.ProcessId -Force
    Wait-Process -Id $one.ProcessId -Timeout 20 -ErrorAction SilentlyContinue
}}
"""

_STATE = f"""
Get-ScheduledTask | Where-Object TaskName -eq {windows.quote(_TASK)} | ForEach-Object {{ "$($_.State)" }}
"""


def _require_windows() -> None:
    if util.current_platform() != util.Platform.WINDOWS:
        raise Exit("[usage] recording works on native Windows only so far; `inv usage.report` works anywhere")


@task
def record(c: Context):
    """Start recording power, load and agent usage on this PC, now and after every sign-in. No admin.

    Installs Telegraf where it is missing. Run it again after a change to the recorder's settings.
    Nothing leaves the PC. See docs/usage.md.
    """
    _require_windows()
    if util.DRY_RUN:
        print(f"[usage] recording: {util.ok_label(bool(windows.powershell(_STATE).strip()))}  ({_DATA})")
        return
    if not scoop.installed("telegraf"):
        tools.enable(c, "telegraf")
    for folder in (_DATA, _LOG.parent, _CONFIG.parent / "telegraf.d"):
        folder.mkdir(parents=True, exist_ok=True)
    _ = windows.powershell(_STOP + _register_script())
    print(f"[usage] recording to {_DATA}, once a minute; `inv usage.report` adds it up")


@task
def stop(c: Context):
    """Stop recording, now and after sign-in. What was recorded stays."""
    _require_windows()
    if util.DRY_RUN:
        print("[usage] would stop recording")
        return
    _ = windows.powershell(_STOP)
    print(f"[usage] not recording any more; {_DATA} is untouched")


def last_rows(path: Path, size: int = 65536) -> list[Row]:
    """The rows at the end of the file, without reading all of it."""
    with path.open("rb") as file:
        end = file.seek(0, 2)
        _ = file.seek(max(0, end - size))
        text = file.read().decode("utf-8", errors="replace")
    found: list[Row] = []
    for line in text.splitlines():
        try:
            row = util.parse_json(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            found.append(cast(Row, cast(object, row)))
    return found


@task
def status(c: Context):
    """Say whether this PC is recording, when it last wrote, and which measurements arrive. Read-only."""
    _require_windows()
    state = windows.powershell(_STATE).strip()
    print(f"[usage] recorder: {state or 'not set up; `inv usage.record` starts it'}")
    rows = last_rows(_CURRENT) if _CURRENT.is_file() else []
    if not rows:
        raise Exit(f"[usage] nothing in {_CURRENT} yet")
    age = datetime.now(UTC).timestamp() - max(row["timestamp"] for row in rows)
    print(f"[usage] last row: {age:.0f} s ago")
    print(f"[usage] measurements: {', '.join(sorted({row['name'] for row in rows}))}")
    if not any(row["name"] == "energy" for row in rows):
        print("[usage] no energy counter for the processor on this PC, so its power is not recorded")
    if state != "Running" or age > 180:
        raise Exit(f"[usage] not recording; the recorder's log is {_LOG}")
