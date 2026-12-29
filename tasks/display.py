"""The primary display's refresh rate on native Windows, over user32. Behind `inv windows.set-refresh-rate`."""

# pyrefly: ignore-errors[missing-attribute]
# Structural: ctypes.windll exists on Windows only, and pyrefly checks one platform per run.

import ctypes
from ctypes import wintypes

from invoke import Exit

_CURRENT = -1
_DM_DISPLAYFREQUENCY = 0x400000
_CDS_UPDATEREGISTRY = 0x1
_CHANGE_RESULTS = {1: "Windows wants a restart first", -1: "failed", -2: "no such mode", -5: "bad parameter"}


class _DevMode(ctypes.Structure):
    """DEVMODEW, every member up to the last one a display setting reads."""

    _fields_ = [
        ("dmDeviceName", wintypes.WCHAR * 32),
        ("dmSpecVersion", wintypes.WORD),
        ("dmDriverVersion", wintypes.WORD),
        ("dmSize", wintypes.WORD),
        ("dmDriverExtra", wintypes.WORD),
        ("dmFields", wintypes.DWORD),
        ("dmPositionX", wintypes.LONG),
        ("dmPositionY", wintypes.LONG),
        ("dmDisplayOrientation", wintypes.DWORD),
        ("dmDisplayFixedOutput", wintypes.DWORD),
        ("dmColor", wintypes.SHORT),
        ("dmDuplex", wintypes.SHORT),
        ("dmYResolution", wintypes.SHORT),
        ("dmTTOption", wintypes.SHORT),
        ("dmCollate", wintypes.SHORT),
        ("dmFormName", wintypes.WCHAR * 32),
        ("dmLogPixels", wintypes.WORD),
        ("dmBitsPerPel", wintypes.DWORD),
        ("dmPelsWidth", wintypes.DWORD),
        ("dmPelsHeight", wintypes.DWORD),
        ("dmDisplayFlags", wintypes.DWORD),
        ("dmDisplayFrequency", wintypes.DWORD),
        ("dmICMMethod", wintypes.DWORD),
        ("dmICMIntent", wintypes.DWORD),
        ("dmMediaType", wintypes.DWORD),
        ("dmDitherType", wintypes.DWORD),
        ("dmReserved1", wintypes.DWORD),
        ("dmReserved2", wintypes.DWORD),
        ("dmPanningWidth", wintypes.DWORD),
        ("dmPanningHeight", wintypes.DWORD),
    ]


def _mode(index: int) -> _DevMode | None:
    """The display's mode at `index`, `_CURRENT` for the one in use, or None past the last."""
    mode = _DevMode()
    mode.dmSize = ctypes.sizeof(_DevMode)
    found = ctypes.windll.user32.EnumDisplaySettingsW(None, index, ctypes.byref(mode))
    return mode if found else None


def read() -> tuple[int, int, int, list[int]]:
    """(width, height, refresh rate now, the rates the driver offers at that resolution)."""
    now = _mode(_CURRENT)
    if now is None:
        raise Exit("[windows] no display to read")
    size = (int(now.dmPelsWidth), int(now.dmPelsHeight))
    rates: set[int] = set()
    index = 0
    while (mode := _mode(index)) is not None:
        if (int(mode.dmPelsWidth), int(mode.dmPelsHeight)) == size:
            rates.add(int(mode.dmDisplayFrequency))
        index += 1
    return (*size, int(now.dmDisplayFrequency), sorted(rates))


def change(hz: int) -> None:
    """Switch to `hz` at the current resolution, saved to the registry, so it outlasts a restart."""
    now = _mode(_CURRENT)
    if now is None:
        raise Exit("[windows] no display to change")
    now.dmDisplayFrequency = hz
    now.dmFields = _DM_DISPLAYFREQUENCY
    code = ctypes.windll.user32.ChangeDisplaySettingsExW(None, ctypes.byref(now), None, _CDS_UPDATEREGISTRY, None)
    if code != 0:
        raise Exit(f"[windows] changing the refresh rate: {_CHANGE_RESULTS.get(code, code)}")
