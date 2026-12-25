"""NVIDIA driver settings on native Windows. Optional: `inv setup` never runs anything here.

The driver keeps its settings in its own database, not in the registry or a file, and `nvidia-smi` can't reach
them. NVAPI, the library that comes with the driver, can, and without admin. Its functions have no names to load:
`nvapi_QueryInterface` returns each one for a number published in NVIDIA's NVAPI headers.

Linux has no counterpart here: this is the Windows driver's setting.
"""

# pyrefly: ignore-errors[missing-attribute, unbound-name]
# Structural, as in windows.py: ctypes.WinDLL does not exist to a check that runs as Linux.

import ctypes
import sys
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from typing import ClassVar, cast

from invoke import Context, Exit, task

from . import util

_INITIALIZE = 0x0150E828
_CREATE_SESSION, _DESTROY_SESSION = 0x0694D52E, 0xDAD9CFF8
_LOAD_SETTINGS, _SAVE_SETTINGS = 0x375DBD6B, 0xFCBC7E14
_GET_GLOBAL_PROFILE = 0x617BFF9F
_GET_SETTING, _SET_SETTING = 0x73BF8338, 0x577DD202

_FRAME_LIMIT = 0x10835002  # "Frame Rate Limiter", the app's Max Frame Rate. 0 is off.
_SETTING_NOT_FOUND = -160
_LOWEST, _HIGHEST = 20, 1000


class _Setting(ctypes.Structure):
    """NVDRS_SETTING, version 1. The two values are unions of 4100 bytes, of which a number uses the first 4."""

    _fields_: ClassVar[Sequence[tuple[str, type]]] = [
        ("version", ctypes.c_uint32),
        ("name", ctypes.c_uint16 * 2048),
        ("id", ctypes.c_uint32),
        ("type", ctypes.c_uint32),
        ("location", ctypes.c_uint32),
        ("is_predefined", ctypes.c_uint32),
        ("has_predefined", ctypes.c_uint32),
        ("predefined", ctypes.c_uint32 * 1025),
        ("current", ctypes.c_uint32 * 1025),
    ]


def _setting(value: int = 0) -> _Setting:
    size = ctypes.sizeof(_Setting)
    return _Setting(version=size | 1 << 16, id=_FRAME_LIMIT, current=(ctypes.c_uint32 * 1025)(value))


Call = Callable[..., int]


def _nvapi() -> Call:
    """A caller for NVAPI functions by number. It returns NVAPI's own status, 0 for success."""
    if sys.platform != "win32":
        raise Exit("[nvidia] runs on native Windows only")
    try:
        query = ctypes.WinDLL("nvapi64.dll").nvapi_QueryInterface
    except OSError as error:
        raise Exit("[nvidia] no NVIDIA driver found on this PC") from error
    query.restype, query.argtypes = ctypes.c_void_p, [ctypes.c_uint32]

    def call(number: int, *args: object) -> int:
        address = cast("int | None", query(number))
        if address is None:
            raise Exit(f"[nvidia] this driver has no NVAPI function {number:#x}")
        return cast(int, ctypes.CFUNCTYPE(ctypes.c_int)(address)(*args))

    return call


def _check(status: int, what: str) -> None:
    if status:
        raise Exit(f"[nvidia] the driver refused to {what} (NVAPI status {status})")


@contextmanager
def _global_profile() -> Generator[tuple[Call, ctypes.c_void_p, ctypes.c_void_p]]:
    """The driver's settings loaded, and the profile every program without its own setting gets."""
    call = _nvapi()
    session, profile = ctypes.c_void_p(), ctypes.c_void_p()
    _check(call(_INITIALIZE), "start")
    _check(call(_CREATE_SESSION, ctypes.byref(session)), "open its settings")
    try:
        _check(call(_LOAD_SETTINGS, session), "load its settings")
        _check(call(_GET_GLOBAL_PROFILE, session, ctypes.byref(profile)), "find the global profile")
        yield call, session, profile
    finally:
        _ = call(_DESTROY_SESSION, session)


def _read_limit() -> int:
    with _global_profile() as (call, session, profile):
        setting = _setting()
        status = call(_GET_SETTING, session, profile, ctypes.c_uint32(_FRAME_LIMIT), ctypes.byref(setting))
        if status == _SETTING_NOT_FOUND:
            return 0
        _check(status, "read the frame rate limit")
        return cast(int, setting.current[0])


def _write_limit(fps: int) -> None:
    with _global_profile() as (call, session, profile):
        _check(call(_SET_SETTING, session, profile, ctypes.byref(_setting(fps))), "set the frame rate limit")
        _check(call(_SAVE_SETTINGS, session), "save its settings")


def _spelled(fps: int) -> str:
    return f"{fps} fps" if fps else "no limit"


def _parsed(fps: str) -> int:
    """invoke hands over a number without a default as text."""
    if fps.isdecimal() and (int(fps) == 0 or _LOWEST <= int(fps) <= _HIGHEST):
        return int(fps)
    raise Exit(f"[nvidia] --fps is 0 for no limit, or {_LOWEST} to {_HIGHEST}")


@task(
    help={"fps": f"Most frames per second a game may draw, {_LOWEST} to {_HIGHEST}. 0 removes the limit."},
)
def cap_frame_rate(c: Context, fps: str):
    """Limit every game to this many frames per second, in the NVIDIA driver on Windows. No admin needed.

    It is Max Frame Rate among the global settings in the NVIDIA app, so it can be changed there too. A game with
    a limit of its own keeps that one. A game that is running takes it after a restart.
    """
    wanted = _parsed(fps)
    before = _read_limit()
    if before == wanted:
        print(f"[nvidia] frame rate limit: ok  ({_spelled(wanted)})")
        return
    if util.DRY_RUN:
        print(f"[nvidia] frame rate limit: {util.ok_label(False)}  ({_spelled(before)}, would be {_spelled(wanted)})")
        return
    _write_limit(wanted)
    if (now := _read_limit()) != wanted:
        raise Exit(f"[nvidia] the driver kept {_spelled(now)} instead of {_spelled(wanted)}")
    print(f"[nvidia] frame rate limit: {_spelled(wanted)}  (was {_spelled(before)})")
