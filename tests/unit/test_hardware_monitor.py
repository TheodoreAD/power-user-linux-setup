from pathlib import Path

from tasks import hardware_monitor


def test_write_then_read_keeps_every_setting(tmp_path: Path):
    config = tmp_path / "LibreHardwareMonitor.config"
    assert hardware_monitor.read(config) == {}
    hardware_monitor.write(config, {"theme": "auto", "/gpu-nvidia/0/temperature/0/tray": "true"})
    assert hardware_monitor.read(config) == {"theme": "auto", "/gpu-nvidia/0/temperature/0/tray": "true"}


def test_tray_names_the_sensors_of_the_newest_log(tmp_path: Path):
    assert hardware_monitor.tray(tmp_path) == {}
    _ = (tmp_path / "LibreHardwareMonitorLog-2027-01-02.csv").write_text(
        ",/intelcpu/0/temperature/6,/intelcpu/0/load/0,/gpu-nvidia/0/temperature/0,/hdd/1/temperature/0\n"
        'Time,"CPU Package","CPU Total","GPU Core","Temperature"\n',
        encoding="utf-8",
    )
    tray = hardware_monitor.tray(tmp_path)
    assert sorted(key for key in tray if key.endswith("/tray")) == [
        "/gpu-nvidia/0/temperature/0/tray",
        "/intelcpu/0/load/0/tray",
        "/intelcpu/0/temperature/6/tray",
    ]


def test_wanted_keeps_what_the_user_chose(tmp_path: Path):
    current = {"theme": "dark", "loggingInterval": "3", "/a/tray": "true", "/a/traycolor": "FF000000"}
    wanted = hardware_monitor.wanted(current, {"/a/traycolor": "FFFFFFFF", "/b/tray": "true"}, web_server=False)
    assert wanted["theme"] == "dark"
    assert wanted["loggingInterval"] == "2"
    assert wanted["/a/traycolor"] == "FF000000"
    assert wanted["/b/tray"] == "true"
    assert wanted["runWebServerMenuItem"] == "false"
