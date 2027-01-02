"""LibreHardwareMonitor's settings, without its menus. Behind `inv windows.configure-hardware-monitor`.

The program reads `LibreHardwareMonitor.config` beside its exe when it starts and writes it whole when it
ends, so the file is changed only while the program is stopped, and it is stopped by force, which keeps
it from writing. The keys are the program's menu items, read from its source at v0.9.6 (UI/MainForm.cs).

Its web server can't be told to listen on this computer only: an address that is not one of the PC's
network addresses, 127.0.0.1 included, is replaced with "every address" (Utilities/HttpServer.cs). So a
firewall rule blocks the port from outside, and the server stays off until the rule exists.
"""

import csv
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from pathlib import Path

PORT = 8085
_LOG_PATTERN = "LibreHardwareMonitorLog-*.csv"

# Logging every 5 s into one file a day, every kind of hardware read, and out of the way in the tray.
_WANTED = {
    "logSensorsMenuItem": "true",
    "loggingInterval": "2",  # the third of 1, 2, 5, 10, 30 s, ...
    "logger.fileRotation": "1",  # daily
    "startMinMenuItem": "true",
    "minTrayMenuItem": "true",
    "minCloseMenuItem": "true",
    "listenerPort": str(PORT),
    **{
        f"{kind}MenuItem": "true"
        for kind in (
            "mainboard",
            "cpu",
            "ram",
            "gpu",
            "powerMonitor",
            "fanController",
            "hdd",
            "nic",
            "psu",
            "battery",
        )
    },
}

# (identifier's first part, sensor type, sensor name, colour in the tray)
_TRAY = (
    ("cpu", "temperature", "CPU Package", "FFFF8C3C"),
    ("cpu", "power", "CPU Package", "FFFFD24A"),
    ("cpu", "load", "CPU Total", "FFFFFFFF"),
    ("gpu", "temperature", "GPU Core", "FF5AE68C"),
    ("gpu", "load", "GPU Core", "FFC8A0FF"),
    ("gpu", "power", "GPU Package", "FF5AC8F0"),
)


def read(config: Path) -> dict[str, str]:
    """The settings in the file; none where there is no file yet."""
    if not config.is_file():
        return {}
    nodes = ET.parse(config).getroot().findall("./appSettings/add")
    return {node.get("key", ""): node.get("value", "") for node in nodes}


def write(config: Path, settings: Mapping[str, str]) -> None:
    root = ET.Element("configuration")
    section = ET.SubElement(root, "appSettings")
    for key, value in settings.items():
        _ = ET.SubElement(section, "add", key=key, value=value)
    ET.indent(root)
    partial = config.with_name(config.name + ".part")
    ET.ElementTree(root).write(partial, encoding="utf-8", xml_declaration=True)
    _ = partial.replace(config)


def tray(folder: Path) -> dict[str, str]:
    """The tray items, for the sensors the newest log names. A sensor's identifier differs between PCs,
    and the log's first two lines pair each with its name. No log yet, no items."""
    logs = sorted(folder.glob(_LOG_PATTERN))
    if not logs:
        return {}
    with logs[-1].open(encoding="utf-8-sig", errors="replace", newline="") as stream:
        rows = csv.reader(stream)
        empty: list[str] = []
        identifiers, names = next(rows, empty), next(rows, empty)
    found: dict[str, str] = {}
    for device, kind, name, colour in _TRAY:
        for identifier, sensor in zip(identifiers, names, strict=False):
            parts = identifier.strip("/").split("/")
            if sensor == name and device in parts[0] and kind in parts:
                found[f"{identifier}/tray"] = "true"
                found[f"{identifier}/traycolor"] = colour
                break
    return found


def wanted(current: Mapping[str, str], tray_items: Mapping[str, str], *, web_server: bool) -> dict[str, str]:
    """The settings the file should hold. A tray item the file names already keeps its choice and colour."""
    added = {key: value for key, value in tray_items.items() if key not in current}
    return {**current, **_WANTED, **added, "runWebServerMenuItem": "true" if web_server else "false"}
