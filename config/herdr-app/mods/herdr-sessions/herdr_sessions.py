"""What the session-panel mod still borrows from the herdr-sessions mod: the process tree, the boot time
and Claude Code's records of its running sessions.

The herdr-sessions mod itself is JavaScript now (main.js over core/ and flows/). This file is what is
left of its Python helper, kept only because mods/session-panel/session_data.py loads it by path
(`herdr_sessions()`) for `running_claude_sessions()`, `parent_pids()` and `descends_from()`. It is
deleted when the session-panel helpers are ported to JavaScript, which is the next step of
plans/2026-12-21-herdr-helpers-javascript-port.md; nothing else uses it, and nothing here should grow.

It runs on Python 3.11 and up while this repo is formatted for 3.14, whose formatter drops the
parentheses in `except (A, B)`. Older Pythons require them, hence `# fmt: skip` on those lines.
"""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 -- runs on whatever python3 it meets, so it checks
    sys.exit("herdr_sessions.py needs Python 3.11 or newer")

import json
import re
import subprocess
import time
from pathlib import Path
from typing import Any

Json = dict[str, Any]

HOME = Path.home()
CLAUDE_SESSIONS = HOME / ".claude" / "sessions"
# Seconds. The boot time is derived from an uptime counter on Windows and moves if the clock is set.
BOOT_SLACK = 60
# Run from a Herdr mod, a child console program would otherwise flash a window on Windows.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# --- the process tree and the boot time, per OS ---------------------------------------------


def _windows_parents() -> dict[int, int]:
    import ctypes  # noqa: PLC0415 -- Windows only
    from ctypes import wintypes  # noqa: PLC0415

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)  # TH32CS_SNAPPROCESS
    if snap == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    parents: dict[int, int] = {}
    try:
        entry = PROCESSENTRY32W(dwSize=ctypes.sizeof(PROCESSENTRY32W))
        ok = k32.Process32FirstW(wintypes.HANDLE(snap), ctypes.byref(entry))
        while ok:
            parents[int(entry.th32ProcessID)] = int(entry.th32ParentProcessID)
            ok = k32.Process32NextW(wintypes.HANDLE(snap), ctypes.byref(entry))
    finally:
        k32.CloseHandle(wintypes.HANDLE(snap))
    return parents


def _proc_parents(proc: Path = Path("/proc")) -> dict[int, int]:
    """Linux: the parent is the field after the state, after the last `)` of the command name."""
    parents: dict[int, int] = {}
    for stat in proc.glob("[0-9]*/stat"):
        try:
            fields = stat.read_text(encoding="utf-8", errors="replace").rpartition(")")[2].split()
            parents[int(stat.parent.name)] = int(fields[1])
        except (OSError, IndexError, ValueError):  # fmt: skip
            continue  # the process ended while being read
    return parents


def _ps_parents() -> dict[int, int]:
    out = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, check=True).stdout
    parents: dict[int, int] = {}
    for line in out.splitlines():
        pid, _, ppid = line.strip().partition(" ")
        if pid.isdigit() and ppid.strip().isdigit():
            parents[int(pid)] = int(ppid.strip())
    return parents


def parent_pids() -> dict[int, int]:
    """Map every running process id to its parent's id."""
    if sys.platform == "win32":
        return _windows_parents()
    if Path("/proc/self/stat").exists():
        return _proc_parents()
    return _ps_parents()


def descends_from(pid: int, ancestor: int, parents: dict[int, int]) -> bool:
    seen: set[int] = set()
    while pid and pid not in seen:
        if pid == ancestor:
            return True
        seen.add(pid)
        pid = parents.get(pid, 0)
    return False


def boot_time() -> float:
    """When this machine started, as a Unix timestamp."""
    if sys.platform == "win32":
        import ctypes  # noqa: PLC0415 -- Windows only

        k32 = ctypes.WinDLL("kernel32")
        k32.GetTickCount64.restype = ctypes.c_ulonglong
        return time.time() - int(k32.GetTickCount64()) / 1000
    stat = Path("/proc/stat")
    if stat.exists():
        match = re.search(r"^btime (\d+)", stat.read_text(encoding="utf-8"), re.MULTILINE)
        if match:
            return float(match.group(1))
    out = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True, check=True).stdout
    match = re.search(r"sec = (\d+)", out)
    if not match:
        sys.exit(f"cannot read the boot time from: {out.strip()}")
    return float(match.group(1))


# --- Claude Code sessions -------------------------------------------------------------------


def running_claude_sessions() -> list[Json]:
    """Claude Code's records of its sessions, without the ones a reboot or a crash left behind.

    A record outlives a process that did not exit cleanly, and counting it as running makes restore
    skip the very session it should resume. So its pid has to be running, and the session has to
    have started since this boot: a live pid alone may belong to an unrelated process by now."""
    running = parent_pids()
    earliest = boot_time() - BOOT_SLACK
    sessions: list[Json] = []
    for f in CLAUDE_SESSIONS.glob("*.json"):
        try:
            s = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):  # fmt: skip
            continue
        if not (isinstance(s, dict) and s.get("sessionId") and s.get("pid")):
            continue
        started = s.get("startedAt")  # milliseconds since the epoch
        if int(s["pid"]) in running and (not started or started / 1000 >= earliest):
            sessions.append(s)
    return sessions
