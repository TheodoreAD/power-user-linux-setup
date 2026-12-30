"""Keep LibreHardwareMonitor's daily logs for good, outside Scoop's app folder. Behind
`inv windows.collect-hardware-logs` and `inv windows.schedule-hardware-logs`.

The monitor writes LibreHardwareMonitorLog-<date>.csv beside its own exe (Options > Log Sensors, File
rotation method: Daily). Scoop's manifest copies those files out and back on every update, and they only
grow. Each finished day is moved into ~/.local/share/hardware-logs/<computer>/ as .csv.gz, read back, and
only then is the original removed. That day's highest temperatures, voltages and powers go to
<date>.max.csv. Today's file is left alone.

The logs are kept forever: nothing here ever removes or rotates what was kept.
"""

import csv
import gzip
import io
import os
import platform
import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from . import scoop

_LOG_NAME = re.compile(r"LibreHardwareMonitorLog-(\d{4}-\d{2}-\d{2})(-\d+)?\.csv")
_PEAK_KINDS = {"temperature", "voltage", "power"}


def default_sources() -> list[Path]:
    """Both of Scoop's folders: an update copies the logs out to `persist` and back."""
    return [scoop.root() / part / "librehardwaremonitor" for part in ("apps", "persist")]


def default_dest() -> Path:
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return data / "hardware-logs" / platform.node()


def finished_logs(sources: Sequence[Path], today: date) -> list[Path]:
    """Every log before `today` in the sources and in the version folders below them, each file once."""
    logs: dict[Path, Path] = {}
    for source in sources:
        for path in [*source.glob("*.csv"), *source.glob("*/*.csv")]:
            match = _LOG_NAME.fullmatch(path.name)
            if match and date.fromisoformat(match[1]) < today:
                _ = logs.setdefault(path.resolve(), path)
    return sorted(logs.values())


def peaks(text: str) -> list[tuple[str, str, float]]:
    """(identifier, name, highest value) for each temperature, voltage and power column."""
    rows = csv.reader(io.StringIO(text))
    empty: list[str] = []
    identifiers, names = next(rows, empty), next(rows, empty)
    wanted = [i for i, identifier in enumerate(identifiers) if _PEAK_KINDS & set(identifier.split("/"))]
    highest: dict[int, float] = {}
    for row in rows:
        for i in wanted:
            try:
                value = float(row[i])
            except IndexError, ValueError:
                continue
            highest[i] = max(value, highest.get(i, value))
    return [(identifiers[i], names[i], highest[i]) for i in wanted if i in highest]


def _archived(dest: Path, stem: str, content: bytes) -> Path:
    """The .csv.gz that holds `content`, written if needed. Never overwrites a different day's data:
    a file that only continues an older copy replaces it, and anything else gets a number."""
    number = 1
    while True:
        target = dest / f"{stem}{'' if number == 1 else f'.{number}'}.csv.gz"
        if not target.exists():
            break
        kept = gzip.decompress(target.read_bytes())
        if kept.startswith(content):
            return target
        if content.startswith(kept):
            break
        number += 1
    partial = target.with_suffix(".part")
    _ = partial.write_bytes(gzip.compress(content))
    if gzip.decompress(partial.read_bytes()) != content:
        raise OSError(f"{partial} does not read back as written")
    _ = partial.replace(target)
    return target


def keep(log: Path, dest: Path) -> Path:
    """Move one finished log into `dest`, with its peaks beside it."""
    content = log.read_bytes()
    dest.mkdir(parents=True, exist_ok=True)
    target = _archived(dest, log.name.removesuffix(".csv"), content)
    with (dest / f"{target.name.removesuffix('.csv.gz')}.max.csv").open("w", newline="", encoding="utf-8") as out:
        writer = csv.writer(out)
        writer.writerow(("sensor", "name", "max"))
        writer.writerows(peaks(content.decode("utf-8-sig", errors="replace")))
    log.unlink()
    return target
