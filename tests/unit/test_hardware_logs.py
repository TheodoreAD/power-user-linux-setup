import gzip
from datetime import date
from pathlib import Path

import pytest

from tasks import hardware_logs, windows

_HEADER = ',/cpu/0/temperature/1,/cpu/0/load/0\nTime,"Core Max","Total"\n'
_TODAY = date(2026, 1, 10)


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "app"
    (folder / "1.0").mkdir(parents=True)
    return folder


def _log(source: Path, day: str, *rows: str) -> Path:
    path = source / "1.0" / f"LibreHardwareMonitorLog-{day}.csv"
    _ = path.write_bytes((_HEADER + "".join(f"{row}\n" for row in rows)).encode())
    return path


def _collect(source: Path, dest: Path) -> None:
    for log in hardware_logs.finished_logs([source], _TODAY):
        _ = hardware_logs.keep(log, dest)


def _kept(dest: Path, name: str) -> bytes:
    return gzip.decompress((dest / f"LibreHardwareMonitorLog-{name}.csv.gz").read_bytes())


def test_a_finished_day_is_moved_whole_with_its_peaks_and_today_stays(source: Path, tmp_path: Path):
    old = _log(source, "2026-01-01", "a,50,99", "b,71.5,3", "c,,1")
    content = old.read_bytes()
    today = _log(source, "2026-01-10", "a,40,1")
    dest = tmp_path / "kept"

    _collect(source, dest)

    assert not old.exists()
    assert today.exists()
    assert _kept(dest, "2026-01-01") == content
    peaks = (dest / "LibreHardwareMonitorLog-2026-01-01.max.csv").read_text(encoding="utf-8").splitlines()
    assert peaks == ["sensor,name,max", "/cpu/0/temperature/1,Core Max,71.5"]


def test_a_copy_of_the_same_day_never_loses_rows(source: Path, tmp_path: Path):
    dest = tmp_path / "kept"
    _ = _log(source, "2026-01-01", "a,50,1", "b,60,1")
    _collect(source, dest)
    longer = _kept(dest, "2026-01-01")

    # What Scoop puts back after an update: an older, shorter copy.
    stale = _log(source, "2026-01-01", "a,50,1")
    _collect(source, dest)
    assert not stale.exists()
    assert _kept(dest, "2026-01-01") == longer

    # Different rows under the same date are kept beside it.
    _ = _log(source, "2026-01-01", "z,10,1")
    _collect(source, dest)
    assert _kept(dest, "2026-01-01") == longer
    assert b"z,10,1" in _kept(dest, "2026-01-01.2")


def test_the_defaults_follow_scoop_and_xdg(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setenv("SCOOP", str(tmp_path / "scoop"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))

    assert hardware_logs.default_sources() == [
        tmp_path / "scoop" / "apps" / "librehardwaremonitor",
        tmp_path / "scoop" / "persist" / "librehardwaremonitor",
    ]
    assert hardware_logs.default_dest().parent == tmp_path / "data" / "hardware-logs"


def test_the_daily_task_runs_hidden_for_this_user_without_admin():
    arguments = windows.hardware_logs_arguments(Path("C:/a folder/spowse.exe"))

    assert arguments == f'--headless "{Path("C:/a folder/spowse.exe")}" windows.collect-hardware-logs'
    script = windows.register_hardware_logs_script(arguments)
    assert windows.quote(arguments) in script
    assert "-TaskName 'hardware-logs'" in script
    assert "-StartWhenAvailable" in script
    assert "-RunLevel Limited" in script
    assert "conhost.exe" in script
