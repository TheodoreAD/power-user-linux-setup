"""Native Windows host settings that a package needs and no other mechanism here writes: the user PATH
entries declared by `windows_path` (first user: [packages.venv-shims]), Python's UTF-8 mode, and
whether NordVPN starts by itself. `run_elevated` is for the few things that need admin.

The user PATH lives in the registry (HKCU\\Environment, value `Path`), not in a file, so the deploy
manifest cannot track it. `configure-path` puts each declared directory first, in declaration
order, and leaves every other entry where it was; `check-path` reports without changing anything.
Entries are written as `%USERPROFILE%\\...` in a REG_EXPAND_SZ value, so no username is spelled out.

Programs read the environment when they start, so a terminal, VS Code or Claude Code that was
already running keeps the old PATH until it is restarted.
"""

# pyrefly: ignore-errors[missing-attribute, unbound-name]
# Structural: this module is Windows-only and pyrefly checks one
# platform per run (linux, set in pyrefly.toml), so winreg and ctypes.windll do not exist to it. It does not
# treat code after if sys.platform != "win32": return as unreachable either.

import base64
import ntpath
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import cast

from invoke import Context, Exit, task

from . import display, hardware_logs, hardware_monitor, scoop, ui, util

_ENV_KEY = "Environment"
_FONTS_KEY = r"Software\Microsoft\Windows NT\CurrentVersion\Fonts"


def user_fonts_dir() -> Path:
    """Where Windows keeps one user's own fonts. The platform's folder, not an XDG one: it reads no other."""
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "Microsoft" / "Windows" / "Fonts"


def register_font(path: Path) -> None:
    """Register one font file for this user, and tell running programs. No admin."""
    import ctypes  # noqa: PLC0415 — windll exists on Windows only
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    _require_windows()
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, _FONTS_KEY) as key:
        winreg.SetValueEx(key, f"{path.stem} (TrueType)", 0, winreg.REG_SZ, str(path))
    ctypes.windll.gdi32.AddFontResourceW(str(path))
    # WM_FONTCHANGE to every window, giving up on a hung one after a second.
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)


def font_registered(path: Path) -> bool:
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    _require_windows()
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _FONTS_KEY) as key:
            return cast(object, winreg.QueryValueEx(key, f"{path.stem} (TrueType)")[0]) == str(path)
    except FileNotFoundError:
        return False


def _require_windows() -> None:
    if sys.platform != "win32":
        raise Exit("[windows] runs on native Windows only")


def quote(value: object) -> str:
    """A PowerShell string that nothing inside `value` can end."""
    return "'" + str(value).replace("'", "''") + "'"


def _encoded(script: str) -> str:
    """For -EncodedCommand, where no quoting rule applies. An error ends the script with exit 1."""
    prelude = "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'\n"
    return base64.b64encode((prelude + script).encode("utf-16-le")).decode()


def _start_powershell(script: str) -> subprocess.CompletedProcess[str]:
    command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", _encoded(script)]
    return subprocess.run(
        command, capture_output=True, text=True, errors="replace", check=False, env=util.windows_powershell_env()
    )


def powershell(script: str) -> str:
    """What `script` prints in Windows PowerShell, as this user."""
    done = _start_powershell(script)
    if done.returncode:
        raise Exit(f"[windows] PowerShell failed (exit {done.returncode}): {done.stderr.strip()}")
    return done.stdout


def is_managed(report: str) -> bool:
    """Whether `dsregcmd /status` says this PC is joined to an organisation: a domain, or Entra ID.

    A work account merely added to a personal PC is "WorkplaceJoined", and doesn't count.
    """
    joined = r"^\s*(AzureAdJoined|DomainJoined|EnterpriseJoined)\s*:\s*YES\s*$"
    return re.search(joined, report, re.MULTILINE) is not None


def managed_by_an_organisation() -> bool:
    program = Path(os.environ.get("SYSTEMROOT", r"C:\Windows")) / "System32" / "dsregcmd.exe"
    if sys.platform != "win32" or not program.is_file():
        return False
    done = subprocess.run([str(program), "/status"], capture_output=True, text=True, errors="replace", check=False)
    return is_managed(done.stdout)


_PROMPT_DECLINED = 1223  # Windows' own number for it, ERROR_CANCELLED


def run_elevated(script: str, why: str) -> int:
    """Run `script` as administrator and return its exit code. Windows asks the user first.

    `why` finishes "Windows will ask for admin, to ...", and has to name everything the script changes:
    the prompt itself only says that PowerShell wants to make changes. Never part of `inv setup`, which
    works without admin.

    Its output is lost, because Windows gives an elevated program no way back to this one. So a script
    says what went wrong with its exit code.
    """
    ui.block(
        f"Windows will ask for admin, to {why}.",
        'The prompt names "Windows PowerShell", from Microsoft Windows. Choose Yes to go on; No changes nothing.',
        "If you don't see it, look for a flashing shield in the taskbar.",
        label="admin needed",
    )
    done = _start_powershell(f"""
try {{
    $run = Start-Process powershell.exe -Verb RunAs -WindowStyle Hidden -Wait -PassThru -ArgumentList `
        '-NoProfile', '-NonInteractive', '-EncodedCommand', '{_encoded(script)}'
}} catch {{ exit {_PROMPT_DECLINED} }}
exit $run.ExitCode
""")
    if done.returncode == _PROMPT_DECLINED:
        raise Exit("[windows] the admin prompt was declined, so nothing was changed")
    return done.returncode


def declared_dirs() -> list[str]:
    """Every enabled package's `windows_path` entries, as `%USERPROFILE%`-relative strings."""
    dirs: list[str] = []
    for cfg in util.enabled_packages().values():
        for entry in cfg.get("windows_path", []):
            spelled = entry.replace("/", "\\")
            if spelled.startswith("~\\"):
                spelled = "%USERPROFILE%" + spelled[1:]
            if spelled not in dirs:
                dirs.append(spelled)
    return dirs


def _same(a: str, b: str, expand: dict[str, str]) -> bool:
    def norm(p: str) -> str:
        for var, value in expand.items():
            p = p.replace(f"%{var}%", value)
        return ntpath.normcase(ntpath.normpath(p)).rstrip("\\")

    return norm(a) == norm(b)


def with_dirs_first(entries: list[str], dirs: list[str], expand: dict[str, str]) -> list[str]:
    """`entries` with `dirs` moved or added to the front, in order; everything else keeps its order.

    `expand` maps variable names to values for comparison only, so an entry already present as an
    absolute path and declared as `%USERPROFILE%\\...` is recognised as the same directory.
    """
    rest = [e for e in entries if e and not any(_same(e, d, expand) for d in dirs)]
    return [*dirs, *rest]


def _read_user(variable: str) -> str:
    """One of the user's own environment variables as the registry has it, or empty."""
    if sys.platform != "win32":
        return ""
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ENV_KEY) as key:
        try:
            value = cast(object, winreg.QueryValueEx(key, variable)[0])
        except FileNotFoundError:
            return ""
    return value if isinstance(value, str) else ""


def user_environment() -> dict[str, str]:
    """All of the user's own environment variables, as the next program they start will get them."""
    if sys.platform != "win32":
        return {}
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ENV_KEY) as key:
        values = [winreg.EnumValue(key, i) for i in range(winreg.QueryInfoKey(key)[1])]
    return {name: cast(str, value) for name, value, kind in values if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ)}


def adopt_changes(before: dict[str, str], after: dict[str, str]) -> None:
    """Give this process what an installer changed in the user's environment between two readings.

    A new terminal would have it and this one doesn't. Without it, uv put its tools in one folder
    during `inv setup` and looked for them in another ever after.
    """
    for name, value in after.items():
        if before.get(name) == value:
            continue
        if name.upper() == "PATH":  # the registry spells it Path
            old = before.get(name, "").split(";")
            new = [os.path.expandvars(entry) for entry in value.split(";") if entry and entry not in old]
            os.environ["PATH"] = ";".join(with_dirs_first(os.environ["PATH"].split(";"), new, _expansions()))
        else:
            os.environ[name] = os.path.expandvars(value)


def adopt_user_path() -> None:
    """Add what the user's PATH has by now and this process doesn't: a terminal keeps the one it started
    with, and a program installed since would look missing."""
    had = os.environ["PATH"].split(";")
    now = [os.path.expandvars(entry) for entry in _read_user("Path").split(";") if entry]
    os.environ["PATH"] = ";".join([*had, *(e for e in now if not any(_same(e, h, _expansions()) for h in had))])


def set_user_variable(name: str, value: str) -> bool:
    """Set one of the user's own environment variables, for this process too. False if it was so."""
    os.environ[name] = value
    if _read_user(name) == value:
        return False
    _write_user(name, value)
    return True


def _write_user(variable: str, value: str) -> None:
    if sys.platform != "win32":
        return
    import ctypes  # noqa: PLC0415 — the broadcast below exists on Windows only
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ENV_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, variable, 0, winreg.REG_EXPAND_SZ, value)
    # Tell running programs (Explorer, and so anything started from it) that the environment changed.
    hwnd_broadcast, wm_settingchange, smto_abortifhung = 0xFFFF, 0x001A, 0x0002
    ctypes.windll.user32.SendMessageTimeoutW(
        hwnd_broadcast, wm_settingchange, 0, "Environment", smto_abortifhung, 5000, None
    )


def _expansions() -> dict[str, str]:
    return {"USERPROFILE": os.environ.get("USERPROFILE", str(Path.home()))}


@task
def check_path(c: Context):
    """Report whether every declared `windows_path` directory is first on the user PATH. Read-only."""
    _require_windows()
    dirs = declared_dirs()
    entries = _read_user("Path").split(";")
    wanted = with_dirs_first(entries, dirs, _expansions())
    ok = [e for e in entries if e] == wanted
    print(f"[windows] user PATH: {'ok' if ok else 'needs `inv windows.configure-path`'} ({len(dirs)} declared)")
    for d in dirs:
        print(f"[windows]   {d}")
    if not ok:
        raise Exit(code=1)


@task
def configure_path(c: Context):
    """Put every declared `windows_path` directory first on the user PATH (HKCU), in order.

    Every other entry keeps its place. Restart terminals, editors and Claude Code afterwards: a
    running program keeps the PATH it started with. This one gets them at once, so that later steps
    of `inv setup` find what they install there.
    """
    _require_windows()
    dirs = declared_dirs()
    if not util.DRY_RUN:
        expanded = [os.path.expandvars(d) for d in dirs]
        os.environ["PATH"] = ";".join(with_dirs_first(os.environ["PATH"].split(";"), expanded, _expansions()))
    entries = _read_user("Path").split(";")
    wanted = with_dirs_first(entries, dirs, _expansions())
    if [e for e in entries if e] == wanted:
        print(f"[windows] user PATH already starts with the {len(dirs)} declared director(y/ies)")
        return
    if util.DRY_RUN:
        print(f"[windows] user PATH: {util.ok_label(False)}  (would start with: {'; '.join(dirs)})")
        return
    _write_user("Path", ";".join(wanted))
    print(f"[windows] user PATH now starts with: {'; '.join(dirs)} (restart programs to pick it up)")


def wanted_environment(cfg: util.PackageConfig) -> dict[str, str]:
    """A package's `windows_env`, with a leading `~` spelled out, in forward slashes as git wants them."""
    return {
        name: Path(value).expanduser().as_posix() if value.startswith("~") else value
        for name, value in cfg.get("windows_env", {}).items()
    }


def environment_conflicts(wanted: dict[str, str], current: dict[str, str]) -> list[str]:
    """The variables of `wanted` that the user has set to something else. A path spelled with the other
    slashes or case is the same value."""
    return [name for name, value in wanted.items() if current.get(name) and not _same(current[name], value, {})]


@task
def configure_environment(c: Context):
    """Set every declared `windows_env` user variable (HKCU) that isn't set.

    A package's variables go together: where the user has set one of them to something else, none of that
    package's is touched, and it is said.
    """
    _require_windows()
    for package, cfg in util.enabled_packages().items():
        wanted = wanted_environment(cfg)
        if not wanted:
            continue
        current = {name: _read_user(name) for name in wanted}
        if conflicts := environment_conflicts(wanted, current):
            print(f"[windows] {package}: left alone, you have your own {', '.join(conflicts)}")
            continue
        missing = [name for name in wanted if not current[name]]
        if not missing:
            print(f"[windows] {package}: environment ok")
            continue
        if util.DRY_RUN:
            print(f"[windows] {package}: {util.ok_label(False)}  (would set {', '.join(missing)})")
            continue
        for name in missing:
            _ = set_user_variable(name, wanted[name])
        print(f"[windows] {package}: set {', '.join(missing)} (restart programs to pick it up)")


_VC_RUNTIME = ("vcruntime140.dll", "vcruntime140_1.dll")


@task
def configure_vc_runtime(c: Context):
    """Give programs the Visual C++ runtime where Windows has none, without admin. Herdr doesn't start without it.

    A new Windows lacks it and Microsoft's installer needs admin. Python comes with Microsoft's own signed
    files, so they are copied to a folder that is last on the user PATH, where Windows looks for them too.
    """
    _require_windows()
    system = Path(os.environ["SYSTEMROOT"]) / "System32"
    ours = Path.home() / ".local" / "share" / "vc-runtime"
    if (system / _VC_RUNTIME[0]).is_file():
        print("[windows] Visual C++ runtime: ok  (Windows has it)")
        return
    entries = [entry for entry in _read_user("Path").split(";") if entry]
    listed = any(_same(entry, str(ours), _expansions()) for entry in entries)
    if util.DRY_RUN or (listed and all((ours / name).is_file() for name in _VC_RUNTIME)):
        print(f"[windows] Visual C++ runtime: {util.ok_label(listed)}  ({ours})")
        return
    ours.mkdir(parents=True, exist_ok=True)
    for name in _VC_RUNTIME:
        source = Path(sys.base_prefix) / name
        if not source.is_file():
            raise Exit(f"[windows] this Python has no {name}, so the Visual C++ runtime is missing")
        _ = shutil.copy2(source, ours / name)
    if not listed:
        _write_user("Path", ";".join([*entries, r"%USERPROFILE%\.local\share\vc-runtime"]))
    os.environ["PATH"] += f";{ours}"
    print(f"[windows] Visual C++ runtime: Python's copy, in {ours} (restart programs to pick it up)")


@task
def configure_python_utf8(c: Context):
    """Make every Python the user runs read and write UTF-8 (PYTHONUTF8=1), unless they chose otherwise.

    Without it Python on Windows uses the machine's old code page for files, and for output that
    goes to a file or another program: a character that page lacks is an error, not a question mark.
    """
    _require_windows()
    current = _read_user("PYTHONUTF8")
    if current:
        print(f"[windows] PYTHONUTF8: ok  (already {current})")
        return
    if util.DRY_RUN:
        print(f"[windows] PYTHONUTF8: {util.ok_label(False)}")
        return
    _ = set_user_variable("PYTHONUTF8", "1")
    print("[windows] PYTHONUTF8=1 set for this user (restart programs to pick it up)")


@task(help={"hz": "Switch to this rate. Without it, the current rate and those offered are listed"})
def set_refresh_rate(c: Context, hz: int = 0):
    """Set the primary display's refresh rate at its current resolution, such as a low one for
    desktop work and the highest for games. Only a rate the driver offers there is accepted."""
    _require_windows()
    width, height, now, offered = display.read()
    print(f"[windows] display: {width}x{height} at {now} Hz; offered there: {', '.join(map(str, offered))}")
    if not hz or hz == now:
        return
    if hz not in offered:
        raise Exit(f"[windows] {hz} Hz is not offered at {width}x{height}")
    if util.DRY_RUN:
        print(f"[windows] would switch to {hz} Hz")
        return
    display.change(hz)
    print(f"[windows] now at {hz} Hz")


@task(
    iterable=["source"],
    help={
        "source": "A folder with logs (repeatable). Default: the monitor's, under Scoop",
        "dest": "Where to keep them",
    },
)
def collect_hardware_logs(c: Context, source: list[str], dest: str = ""):
    """Move LibreHardwareMonitor's finished daily logs into ~/.local/share/hardware-logs, compressed, with each
    day's peaks beside them. Today's is left alone, and nothing kept is ever removed."""
    _require_windows()
    sources = [Path(folder) for folder in source] or hardware_logs.default_sources()
    target = Path(dest) if dest else hardware_logs.default_dest()
    # The local day: the monitor names its files by the PC's clock.
    logs = hardware_logs.finished_logs(sources, datetime.now().astimezone().date())
    for log in logs:
        if util.DRY_RUN:
            print(f"[windows] would keep {log} in {target}")
        else:
            print(f"[windows] {log} -> {hardware_logs.keep(log, target)}")
    if not util.DRY_RUN:
        print(f"[windows] {len(logs)} day(s) moved")


_HARDWARE_LOGS_TASK = "hardware-logs"


def _installed_spowse() -> Path:
    """The `spowse` uv installed as a tool. Not the first one on PATH, which in a checkout is its .venv's."""
    done = subprocess.run(["uv", "tool", "dir", "--bin"], capture_output=True, text=True, check=False)
    program = Path(done.stdout.strip()) / "spowse.exe"
    if done.returncode or not program.is_file():
        raise Exit("[windows] spowse is not installed; run `inv python.install-tools` first")
    return program


def hardware_logs_arguments(spowse: Path) -> str:
    """What the daily task gives conhost.exe. `--headless`, so that no window takes the focus from a game."""
    return f'--headless "{spowse}" windows.collect-hardware-logs'


def register_hardware_logs_script(arguments: str) -> str:
    """Registers the task for this user, over any of the same name. Needs no admin."""
    return f"""
$action = New-ScheduledTaskAction -Execute "$env:SystemRoot\\System32\\conhost.exe" -Argument {quote(arguments)}
$trigger = New-ScheduledTaskTrigger -Daily -At '12:00'
# Not $env:USERDOMAIN and USERNAME, which name nobody over SSH.
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName '{_HARDWARE_LOGS_TASK}' -Action $action -Trigger $trigger `
    -Principal $principal -Settings $settings -Force | Out-Null
"""


@task
def schedule_hardware_logs(c: Context):
    """Run `windows.collect-hardware-logs` every day at 12:00, or as soon as the PC is on after that. The task
    "hardware-logs" is replaced where it exists. No admin."""
    _require_windows()
    arguments = hardware_logs_arguments(_installed_spowse())
    query = (
        f"Get-ScheduledTask | Where-Object {{ $_.TaskPath -eq '\\' -and $_.TaskName -eq '{_HARDWARE_LOGS_TASK}' }} |\n"
        "    ForEach-Object { $_.Actions[0].Arguments }"
    )
    if powershell(query).strip() == arguments:
        print("[windows] the daily hardware-logs task: ok")
        return
    if util.DRY_RUN:
        print(f"[windows] would register the daily task {_HARDWARE_LOGS_TASK}: conhost.exe {arguments}")
        return
    _ = powershell(register_hardware_logs_script(arguments))
    print("[windows] the daily hardware-logs task is registered")


_MONITOR = "librehardwaremonitor"
_MONITOR_TASK = "LibreHardwareMonitor"
_MONITOR_RULE = "LibreHardwareMonitor web server, this computer only"


def monitor_state_script() -> str:
    """Prints `admin`, `rule`, `task` and `running`, each with True or False."""
    return f"""
$me = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
"admin $($me.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator))"
"rule $([bool](Get-NetFirewallRule -DisplayName {quote(_MONITOR_RULE)} -ErrorAction SilentlyContinue))"
"task $([bool](Get-ScheduledTask -TaskName '{_MONITOR_TASK}' -ErrorAction SilentlyContinue))"
"running $([bool](Get-Process -Name '{_MONITOR_TASK}' -ErrorAction SilentlyContinue))"
"""


def monitor_rule_script() -> str:
    """A block rule wins over any allow rule, and traffic inside the computer passes the firewall by."""
    return (
        f"New-NetFirewallRule -DisplayName {quote(_MONITOR_RULE)} -Direction Inbound -Action Block "
        f"-Protocol TCP -LocalPort {hardware_monitor.PORT} | Out-Null"
    )


def monitor_task_script(program: Path) -> str:
    """Start at sign-in with the rights the sensors need. Without a time limit: the default ends it after 3 days."""
    return f"""
$user = [Security.Principal.WindowsIdentity]::GetCurrent().Name
$action = New-ScheduledTaskAction -Execute {quote(program)}
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName '{_MONITOR_TASK}' -Action $action -Trigger $trigger -Principal $principal `
    -Settings $settings | Out-Null
"""


@task
def configure_hardware_monitor(c: Context):
    """Set up LibreHardwareMonitor without its menus: every sensor logged every 5 s into a file a day, tray
    items, started at sign-in, its web server reachable from this computer only, and the daily collecting of
    the logs. Needs an administrator terminal when something has to change."""
    _require_windows()
    if _MONITOR not in util.enabled_packages():
        print(f"[windows] {_MONITOR} is off here (turn it on in overrides.toml)")
        return
    folder = scoop.root() / "apps" / _MONITOR / "current"
    program = folder / f"{_MONITOR_TASK}.exe"
    if not program.is_file():
        raise Exit(f"[windows] {program} is missing; run `inv scoop.install-packages` first")
    config = program.with_suffix(".config")

    state = dict(line.split() for line in powershell(monitor_state_script()).splitlines() if line.strip())
    admin, rule, registered, running = (state[key] == "True" for key in ("admin", "rule", "task", "running"))
    current = hardware_monitor.read(config)
    wanted = hardware_monitor.wanted(current, hardware_monitor.tray(folder), web_server=True)
    changes = sorted(key for key, value in wanted.items() if current.get(key) != value)

    if not (changes or not rule or not registered or not running):
        print("[windows] hardware monitor: ok")
    elif util.DRY_RUN or not admin:
        print(
            f"[windows] hardware monitor: {len(changes)} setting(s) to change, firewall rule "
            f"{'there' if rule else 'missing'}, start task {'there' if registered else 'missing'}, "
            f"{'running' if running else 'not running'}"
        )
        if not admin:
            print("[windows] in an administrator terminal, run: spowse windows.configure-hardware-monitor")
    else:
        if not rule:
            _ = powershell(monitor_rule_script())
        if not registered:
            _ = powershell(monitor_task_script(program))
        _ = powershell(f"Stop-Process -Name '{_MONITOR_TASK}' -Force -ErrorAction SilentlyContinue; Start-Sleep 2")
        hardware_monitor.write(config, wanted)
        _ = powershell(f"Start-ScheduledTask -TaskName '{_MONITOR_TASK}'")
        print(f"[windows] hardware monitor: {len(changes)} setting(s) changed, started")
        if not hardware_monitor.tray(folder):
            print("[windows] no log yet to name the sensors: run this once more for the tray items")
    schedule_hardware_logs(c)


_NORDVPN_TASK = "NordVPN scheduled start"

# What still starts NordVPN or runs, one per line. Its updater is a separate service, left alone.
_NORDVPN_ACTIVE = f"""
Get-CimInstance Win32_Service -Filter "Name='nordvpn-service'" |
    Where-Object {{ $_.StartMode -eq 'Auto' -or $_.State -ne 'Stopped' }} | ForEach-Object Name
Get-ScheduledTask | Where-Object {{ $_.TaskName -eq '{_NORDVPN_TASK}' -and $_.State -ne 'Disabled' }} |
    ForEach-Object TaskName
Get-Process | Where-Object Name -eq 'NordVPN' | ForEach-Object Name
"""

_STOP_NORDVPN = f"""
Get-ScheduledTask | Where-Object TaskName -eq '{_NORDVPN_TASK}' | Disable-ScheduledTask | Out-Null
Get-Service | Where-Object Name -eq 'nordvpn-service' | Set-Service -StartupType Manual
Get-Process | Where-Object Name -eq 'NordVPN' | Stop-Process -Force
Get-Service | Where-Object Name -in 'nordvpn-service', 'nordsec-threatprotection-service' |
    Where-Object Status -ne 'Stopped' | Stop-Service -Force
"""


@task
def disable_nordvpn_autostart(c: Context):
    """Stop NordVPN and keep it from starting with Windows. It still opens by hand.

    Windows asks for admin once, and not at all when there is nothing to change. Meshnet, NordVPN's
    own mesh, has no command or setting outside its app: turn it off there, under Devices in Meshnet.
    """
    _require_windows()
    active = powershell(_NORDVPN_ACTIVE).split("\n")
    names = [name.strip() for name in active if name.strip()]
    if not names:
        print("[windows] NordVPN: ok  (not running, and doesn't start with Windows)")
        return
    if util.DRY_RUN:
        print(f"[windows] NordVPN: {util.ok_label(False)}  (would stop: {', '.join(names)})")
        return
    if code := run_elevated(_STOP_NORDVPN, "stop NordVPN and turn off its start with Windows"):
        raise Exit(f"[windows] stopping NordVPN failed (exit {code})")
    print("[windows] NordVPN is stopped and no longer starts with Windows")
