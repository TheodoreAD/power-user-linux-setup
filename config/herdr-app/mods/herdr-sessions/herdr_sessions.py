"""Save Herdr's spaces, tabs and Claude Code sessions, and rebuild them after a reboot.

Herdr keeps spaces across a window restart, but a reboot loses every running program, and on
Windows (herdr-core 0.1.22) it can lose the spaces too: shutdown can make each shell look like a
normal exit, so the panes, tabs and spaces close. Some reboots keep them. Herdr never reruns a lost
program either way. This keeps a copy outside Herdr:

  save      record every space, tab and split, and the Claude Code session running in each pane
  list      show the saved snapshots
  restore   rebuild what a snapshot had: by default the newest one taken before this boot.
            A lost space is recreated, its Claude panes running `claude --resume <session id>`
            in the session's folder. A space that survived keeps its panes: `claude --resume`
            is typed into each pane whose terminal held a session and is now an idle shell.
            Sessions that are still running are skipped.
  pending   print how many things restore would do now; with --once, only the first time since
            this boot (the mod uses that to offer a restore by itself, once per boot)

The herdr-sessions mod beside this file runs `save` every 2 minutes and offers `restore` in the
command palette; it works from a terminal too. Snapshots go to
$XDG_STATE_HOME/herdr-sessions/snapshots/ (default ~/.local/state) on every OS. A snapshot
identical to the newest one, or with no spaces, is not written. Splits come back in the same
order and direction, not at their saved sizes.

Where the data comes from: the layout is herdr-core's `herdr-app` document (`doc.get` over
`hc connect`), terminals come from `terminal.list`, and Claude Code records each running session
in ~/.claude/sessions/<pid>.json. A pane's session is the one whose pid descends from the pane's
terminal process. Standard library only, for Windows, Linux and macOS.

It runs on Python 3.11 and up while this repo is formatted for 3.14, whose formatter drops the
parentheses in `except (A, B)`. Older Pythons require them, hence `# fmt: skip` on those lines.

Usage:
  python herdr_sessions.py save
  python herdr_sessions.py list
  python herdr_sessions.py restore --dry-run
  python herdr_sessions.py restore [snapshot file]
  python herdr_sessions.py pending [--once]
"""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 -- runs on whatever python3 it meets, so it checks
    sys.exit("herdr_sessions.py needs Python 3.11 or newer")

import argparse
import json
import os
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

Json = dict[str, Any]

HOME = Path.home()
STATE = Path(os.environ.get("XDG_STATE_HOME") or HOME / ".local" / "state") / "herdr-sessions"
SNAPSHOTS = STATE / "snapshots"
OFFERED = STATE / "offered-boot"  # the boot the mod last offered a restore for
CLAUDE_SESSIONS = HOME / ".claude" / "sessions"
CLAUDE_PROJECTS = HOME / ".claude" / "projects"
KEEP_SNAPSHOTS = 500
# Seconds. The boot time is derived from an uptime counter on Windows and moves if the clock is set.
BOOT_SLACK = 60
# Seconds between starting terminals on restore: shells started in the same second can race on a
# file their profile writes at start (seen on Windows with Terminal-Icons, since removed there).
LAUNCH_GAP = 2.0
# Run from the Herdr mod, a child console program would otherwise flash a window on Windows.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


# --- herdr-core and herdr-app -------------------------------------------------------------


def hc_call(*requests: tuple[str, Json]) -> list[Json]:
    """Send JSON-RPC requests to herdr-core over one `hc connect` and return their results."""
    lines = [
        json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
        for i, (method, params) in enumerate(requests)
    ]
    out = subprocess.run(
        ["hc", "connect", "--json"],
        input="\n".join(lines) + "\n",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        creationflags=NO_WINDOW,
    ).stdout
    replies = {r["id"]: r for r in map(json.loads, out.splitlines()) if r.get("id") is not None}
    results: list[Json] = []
    for i, (method, _) in enumerate(requests):
        reply = replies.get(i)
        if reply is None or "error" in reply:
            sys.exit(f"hc {method} failed: {reply and reply.get('error')}")
        results.append(reply["result"])
    return results


def app_do(command: str, args: Json) -> Json:
    """Run a herdr-app command, wait LAUNCH_GAP, and return its JSON reply."""
    proc = subprocess.run(
        ["herdr-app", "do", command, json.dumps(args)],
        check=False,  # its JSON reply carries the error, read below
        capture_output=True,
        text=True,
        encoding="utf-8",
        creationflags=NO_WINDOW,
    )
    try:
        reply: Json = json.loads(proc.stdout)
    except json.JSONDecodeError:
        reply = {"error": (proc.stdout + proc.stderr).strip() or f"exit code {proc.returncode}"}
    if "error" in reply:
        raise RuntimeError(f"herdr-app do {command}: {reply['error']}")
    time.sleep(LAUNCH_GAP)
    return reply


def layout() -> Json:
    (doc,) = hc_call(("doc.get", {"name": "herdr-app"}))
    return doc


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


def transcript_exists(session_id: str) -> bool:
    return any(CLAUDE_PROJECTS.glob(f"*/{session_id}.jsonl"))


# --- save -----------------------------------------------------------------------------------


def pane_entries(node: Json) -> list[Json]:
    """Flatten a tab's split tree into panes in order, each with the split that made it."""
    panes: list[Json] = []

    def walk(n: Json, direction: str) -> None:
        if n.get("type") == "block":
            panes.append({"id": n.get("id"), "direction": direction, "content": n.get("content", {})})
            return
        child_dir = "down" if n.get("type") == "column" else "right"
        for i, child in enumerate(n.get("children", [])):
            walk(child, direction if i == 0 else child_dir)

    walk(node, "right")
    return panes


def build_snapshot(doc: Json, terminals: list[Json], claude: list[Json], parents: dict[int, int]) -> Json:
    """The snapshot for one layout document, its terminals, and the running Claude sessions."""
    live = {t["address"]: t for t in terminals if t.get("state") == "live"}

    def describe(content: Json) -> Json:
        if "terminal" not in content:
            return {"mod": content}
        t = live.get(content["terminal"])
        if t is None:
            return {"terminal": content["terminal"], "live": False}
        fg = t.get("foreground") or {}
        pane: Json = {
            "terminal": t["address"],
            "live": True,
            "argv": t.get("argv"),
            "cwd": fg.get("cwd") or t.get("cwd"),
            "title": t.get("title"),
        }
        mine = [s for s in claude if t.get("pid") and descends_from(int(s["pid"]), int(t["pid"]), parents)]
        if mine:
            s = max(mine, key=lambda s: s.get("updatedAt") or 0)
            pane["claude"] = {"session": s["sessionId"], "cwd": s.get("cwd"), "name": s.get("name")}
        return pane

    spaces: list[Json] = []
    for sp in (doc.get("value") or {}).get("spaces", []):
        tabs = [
            {
                "id": tab.get("id"),
                "name": tab.get("name", ""),
                "panes": [
                    {"direction": p["direction"], **describe(p["content"])} for p in pane_entries(tab.get("root", {}))
                ],
            }
            for tab in sp.get("tabs", [])
        ]
        spaces.append({"id": sp.get("id"), "name": sp.get("name", ""), "folder": sp.get("folder"), "tabs": tabs})
    return {
        "taken": datetime.now().astimezone().isoformat(timespec="seconds"),
        "doc_version": doc.get("version"),
        "spaces": spaces,
    }


def take_snapshot() -> Json:
    doc, listing = hc_call(("doc.get", {"name": "herdr-app"}), ("terminal.list", {}))
    return build_snapshot(doc, listing["terminals"], running_claude_sessions(), parent_pids())


def snapshot_files() -> list[Path]:
    return sorted(SNAPSHOTS.glob("*.json"))


def read_snapshot(path: Path) -> Json:
    return json.loads(path.read_text(encoding="utf-8"))


def comparable(snap: Json) -> list[Json]:
    """What has to differ for a snapshot to be worth writing. Terminal titles are left out:
    Claude Code retitles its terminal as it works, which would write a snapshot every tick."""
    return [
        {
            **space,
            "tabs": [
                {**tab, "panes": [{k: v for k, v in p.items() if k != "title"} for p in tab["panes"]]}
                for tab in space["tabs"]
            ],
        }
        for space in snap["spaces"]
    ]


def write_snapshot(snap: Json) -> Path | None:
    """Write a snapshot unless it has no spaces or matches the newest one. Returns its path."""
    if not snap["spaces"]:
        return None
    files = snapshot_files()
    if files and comparable(read_snapshot(files[-1])) == comparable(snap):
        return None
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    # Local time in the name, for a person reading `list`; `taken` inside carries the offset.
    target = SNAPSHOTS / f"{datetime.now().astimezone().strftime('%Y%m%dT%H%M%S')}.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(snap, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(target)
    for old in snapshot_files()[:-KEEP_SNAPSHOTS]:
        old.unlink()
    return target


def summary(snap: Json) -> str:
    tabs = [t for s in snap["spaces"] for t in s["tabs"]]
    sessions = [p for t in tabs for p in t["panes"] if p.get("claude")]
    return f"{len(snap['spaces'])} spaces, {len(tabs)} tabs, {len(sessions)} Claude sessions"


def cmd_save(_: argparse.Namespace) -> None:
    snap = take_snapshot()
    target = write_snapshot(snap)
    if target:
        print(f"saved {target}: {summary(snap)}")
    elif not snap["spaces"]:
        print("no spaces, nothing saved")
    else:
        print(f"unchanged: {summary(snap)}")


# --- list -----------------------------------------------------------------------------------


def taken_at(path: Path) -> float:
    return datetime.fromisoformat(read_snapshot(path)["taken"]).timestamp()


def cmd_list(_: argparse.Namespace) -> None:
    files = snapshot_files()
    if not files:
        print(f"no snapshots in {SNAPSHOTS}")
        return
    boot = boot_time()
    for f in files:
        marker = "  (before this boot)" if taken_at(f) < boot else ""
        print(f"{f.name}  {summary(read_snapshot(f))}{marker}")


# --- restore --------------------------------------------------------------------------------


def pick_snapshot(path: str | None) -> Path:
    if path:
        return Path(path)
    boot = boot_time()
    before = [f for f in snapshot_files() if taken_at(f) < boot]
    if not before:
        sys.exit("no snapshot from before this boot; pass a file from `list`")
    return before[-1]


def resume_argv(saved: list[str], session: str) -> list[str]:
    """The pane's own shell, running `claude --resume` and staying a shell after claude exits."""
    resume = f"claude --resume {session}"
    if len(saved) >= 2 and saved[-2].lower() == "-command":
        # PowerShell: keep Herdr's own -Command script (its prompt hook reports the folder).
        return [*saved[:-1], f"{saved[-1]}; {resume}"]
    if sys.platform == "win32":
        return ["pwsh", "-NoExit", "-Command", resume]
    shell = (saved[0] if saved else "") or os.environ.get("SHELL") or "/bin/sh"
    return [shell, "-c", f'{resume}; exec "{shell}"']


def _quote(path: str, powershell: bool) -> str:
    if powershell:
        return "'" + path.replace("'", "''") + "'"
    return "'" + path.replace("'", "'\\''") + "'"


def resume_line(argv: list[str], cwd: str | None, session: str) -> str:
    """What to type into a live shell to resume a session in its folder."""
    exe = Path(argv[0]).name.lower() if argv else ""
    powershell = exe.startswith(("pwsh", "powershell")) or (not exe and sys.platform == "win32")
    resume = f"claude --resume {session}"
    if not cwd:
        return resume
    if powershell:
        return f"Set-Location -LiteralPath {_quote(cwd, True)}; {resume}"
    return f"cd {_quote(cwd, False)} && {resume}"


# A terminal reporting one of these is doing something; typing into it would answer or interrupt.
BUSY_STATES = {"working", "blocked"}


def resumes_in_place(
    space: Json, terminals: list[Json], claude: list[Json], parents: dict[int, int]
) -> list[tuple[str, str, str]]:
    """For a space that survived the reboot: (terminal, text to type, description) per pane whose
    saved Claude session can be resumed where it was.

    Terminal addresses survive a reboot (herdr-core recovers a kept terminal as a shell with the
    same address), so a saved pane is matched to its live terminal by address. Typing into the
    surviving pane keeps the splits at their sizes, which recreating the space could not. A pane is
    skipped when its terminal is gone, it reports a busy status, any Claude process runs under it,
    the session is running anywhere, or the session has no transcript."""
    live = {t["address"]: t for t in terminals if t.get("state") == "live"}
    running = {s["sessionId"] for s in claude}
    out: list[tuple[str, str, str]] = []
    for tab in space["tabs"]:
        for pane in tab["panes"]:
            session = pane.get("claude")
            t = live.get(pane.get("terminal") or "")
            if not session or t is None:
                continue
            sid = session["session"]
            if sid in running or not transcript_exists(sid):
                continue
            if (t.get("status") or {}).get("state") in BUSY_STATES:
                continue
            pid = int(t.get("pid") or 0)
            if pid and any(descends_from(int(s["pid"]), pid, parents) for s in claude):
                continue
            line = resume_line(list(t.get("argv") or []), session.get("cwd") or pane.get("cwd"), sid)
            out.append((t["address"], line, f"claude --resume {sid}"))
    return out


def hc_send(terminal: str, text: str) -> None:
    """Paste a line into a terminal and press Enter."""
    proc = subprocess.run(
        ["hc", "send", terminal, text],
        check=False,  # the failure is reported per pane, not raised
        capture_output=True,
        text=True,
        encoding="utf-8",
        creationflags=NO_WINDOW,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip() or f"hc send exit code {proc.returncode}")
    time.sleep(LAUNCH_GAP)


def pane_launch(pane: Json, running: set[str]) -> tuple[str | None, list[str] | None, str]:
    """Folder, argv (None: Herdr's default shell) and a description for recreating one pane."""
    session = pane.get("claude")
    if session and session["session"] not in running and transcript_exists(session["session"]):
        argv = resume_argv(list(pane.get("argv") or []), session["session"])
        return session.get("cwd") or pane.get("cwd"), argv, f"claude --resume {session['session']}"
    if session:
        why = "still running" if session["session"] in running else "no transcript"
        return pane.get("cwd"), None, f"shell (Claude session {session['session']} {why})"
    return pane.get("cwd"), None, "shell"


def pane_of(terminal: str) -> str:
    """The layout's pane id for a terminal (pane.split takes pane ids, not terminal addresses)."""
    for space in (layout().get("value") or {}).get("spaces", []):
        for tab in space.get("tabs", []):
            for p in pane_entries(tab.get("root", {})):
                if p["content"].get("terminal") == terminal:
                    return p["id"]
    raise RuntimeError(f"no pane holds {terminal}")


def restore_tab(space: Json, space_id: str | None, tab: Json, running: set[str]) -> str:
    """Recreate one tab (and its space, the first time). Returns the space id."""
    panes = [p for p in tab["panes"] if "terminal" in p]
    folder, argv, _ = pane_launch(panes[0], running)
    params: Json = {"folder": folder or space["folder"], "focus": False}
    if argv:
        params["argv"] = argv
    if space_id is None:
        if space["name"]:
            params["name"] = space["name"]
        if tab["name"]:
            params["tab"] = tab["name"]
        made = app_do("space.new", params)
        space_id = str(made["space"])
    else:
        params["space"] = space_id
        if tab["name"]:
            params["name"] = tab["name"]
        made = app_do("tab.new", params)
    last = str(made["terminal"])
    for p in panes[1:]:
        _, split_argv, _ = pane_launch(p, running)
        split: Json = {"direction": p["direction"], "pane": pane_of(last)}
        if split_argv:
            split["argv"] = split_argv
        last = str(app_do("pane.split", split).get("terminal", last))
    return space_id


def resume_space(label: str, resumes: list[tuple[str, str, str]], dry_run: bool) -> None:
    """Print, and unless dry_run type, the resumes for a space that survived."""
    if not resumes:
        print(f"- {label}: still open, nothing to resume")
        return
    print(f"- {label}: still open")
    for terminal, line, what in resumes:
        print(f"    resume in {terminal}: {what}")
        if dry_run:
            continue
        try:
            hc_send(terminal, line)
        except RuntimeError as e:
            print(f"      failed: {e}")


def cmd_restore(args: argparse.Namespace) -> None:
    source = pick_snapshot(args.snapshot)
    snap = read_snapshot(source)
    print(f"{'would restore' if args.dry_run else 'restoring'} {source.name}: {summary(snap)}")
    doc, listing = hc_call(("doc.get", {"name": "herdr-app"}), ("terminal.list", {}))
    existing = {s["id"] for s in (doc.get("value") or {}).get("spaces", [])}
    claude = running_claude_sessions()
    running = {s["sessionId"] for s in claude}
    parents = parent_pids()
    for space in snap["spaces"]:
        label = space["name"] or Path(space["folder"] or "~").name
        if space["id"] in existing:
            resume_space(label, resumes_in_place(space, listing["terminals"], claude, parents), args.dry_run)
            continue
        tabs = [t for t in space["tabs"] if any("terminal" in p for p in t["panes"])]
        if not tabs:
            continue
        print(f"- {label}")
        space_id = None
        for tab in tabs:
            panes = [p for p in tab["panes"] if "terminal" in p]
            print(f"    {tab['name'] or '(unnamed tab)'}: {pane_launch(panes[0], running)[2]}")
            for p in panes[1:]:
                print(f"      split {p['direction']}: {pane_launch(p, running)[2]}")
            if args.dry_run:
                continue
            try:
                space_id = restore_tab(space, space_id, tab, running)
            except RuntimeError as e:
                print(f"      failed: {e}")


# --- pending: what a restore would do, for the mod's offer after a boot ----------------------


def pending_work(snap: Json, doc: Json, terminals: list[Json], claude: list[Json], parents: dict[int, int]) -> int:
    """How many things restore would do: lost spaces to recreate plus sessions to resume in place."""
    existing = {s["id"] for s in (doc.get("value") or {}).get("spaces", [])}
    count = 0
    for space in snap["spaces"]:
        if space["id"] in existing:
            count += len(resumes_in_place(space, terminals, claude, parents))
        elif any("terminal" in p for t in space["tabs"] for p in t["panes"]):
            count += 1
    return count


def offered_this_boot(boot: float) -> bool:
    """Whether the offer was already made since this boot. The boot time is derived from an uptime
    counter on Windows, so two readings differ by milliseconds; a minute apart counts as one boot."""
    try:
        return abs(float(OFFERED.read_text(encoding="utf-8")) - boot) < BOOT_SLACK
    except (OSError, ValueError):  # fmt: skip
        return False


def cmd_pending(args: argparse.Namespace) -> None:
    """Print how many things restore would do. With --once, print 0 after the first nonzero answer
    since this boot, so the mod offers once per boot rather than on every reload."""
    boot = boot_time()
    if args.once and offered_this_boot(boot):
        print(0)
        return
    before = [f for f in snapshot_files() if taken_at(f) < boot]
    if not before:
        print(0)
        return
    doc, listing = hc_call(("doc.get", {"name": "herdr-app"}), ("terminal.list", {}))
    n = pending_work(read_snapshot(before[-1]), doc, listing["terminals"], running_claude_sessions(), parent_pids())
    if args.once and n:
        STATE.mkdir(parents=True, exist_ok=True)
        OFFERED.write_text(str(boot), encoding="utf-8")
    print(n)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("save").set_defaults(func=cmd_save)
    sub.add_parser("list").set_defaults(func=cmd_list)
    restore = sub.add_parser("restore")
    restore.add_argument("snapshot", nargs="?", help="a snapshot file (default: newest before this boot)")
    restore.add_argument("--dry-run", action="store_true", help="print what would be made")
    restore.set_defaults(func=cmd_restore)
    pending = sub.add_parser("pending", help="how many things restore would do now")
    pending.add_argument("--once", action="store_true", help="answer 0 after the first offer since this boot")
    pending.set_defaults(func=cmd_pending)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
