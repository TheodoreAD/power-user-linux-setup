"""Rename Herdr tabs after what their agent session has been doing lately.

Claude Code titles a session once, from its first prompt, so a long session keeps that name. This
asks a small model for a name from the latest turns, and renames the tab.

A turn counts when something was really asked or done: a short "yes" that ran nothing does not. A
session is looked at again once two such turns have passed, or one and twenty minutes, so a name only
changes when the session has moved. The model sees the turns back to the last few that counted, with
what came of each, and keeps the current name when it still fits.

Only a name nobody typed is replaced: an unnamed tab, one still showing the terminal's title or the
agent's name, or the one set here before. A session renamed with `/rename` is left alone, and
renaming a tab to nothing hands it back.

Claude Code sessions are read from their transcripts, and named by Claude Code's small model run as
`claude -p` with no tools, settings or saved session, on the same account. Any other agent is read off
its terminal's screen, and only named when HERDR_NAMER_COMMAND says which model may see it: a command
that takes the question on standard input and prints the name. It replaces `claude -p` for every
session, so a local model works too.

Usage:
  python namer.py             name what is due
  python namer.py --force     name every session now
  python namer.py --dry-run   say what would be named, and why not the rest; no model is called
"""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 -- runs on whatever python3 it meets, so it checks
    sys.exit("namer.py needs Python 3.11 or newer")

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import time
from typing import Any

import herdr_sessions as hs
import sources

Json = dict[str, Any]

STATE_FILE = hs.STATE / "names.json"
MODEL = "haiku"
MOVED_TURNS = 2  # turns that counted, to look at a session again straight away
QUIET_SECONDS = 20 * 60  # one waits this long after the last look
FIRST_TURNS = 2  # a session with fewer is still about what it opened with
PER_RUN = 3
SHOWN_TURNS = 6  # that counted
MOST_TURNS = 14  # shown in all, short ones included
ASKED_CHARS = 40  # a prompt this long counts
BUSY_CALLS = 3  # as does a short one that set off this many tool calls
MAX_NAME = 48
CLAUDE = "claude-code"
AGENT_NAMES = {"claude", "claude code", "codex", "copilot", "gemini", "antigravity", "opencode"}
INSTRUCTION = (
    "You name a coding session for a narrow sidebar. Reply with the name only: at most five words, "
    "no quotes, no full stop. Say what the recent work is about, the latest counting most. If the "
    "current name still says that, reply with it unchanged."
)


def clean_title(title: str) -> str:
    """A terminal title without the status glyph in front of it."""
    return re.sub(r"^[^\w(\[~/]+", "", title or "").strip()


def counted(turn: Json) -> bool:
    """Whether a turn says something about the work."""
    return len(turn["prompt"]) >= ASKED_CHARS or turn["calls"] >= BUSY_CALLS


def due(session: Json, kept: Json, now: float) -> bool:
    """Whether the session has moved enough since it was last looked at."""
    if not kept:
        return len(session["turns"]) >= FIRST_TURNS and any(map(counted, session["turns"]))
    moved = sum(counted(t) for t in session["turns"] if t["at"] > kept.get("seen", 0))
    return moved >= MOVED_TURNS or (moved > 0 and now - kept.get("checked", 0) >= QUIET_SECONDS)


def screen_due(turn: int, kept: Json, now: float) -> bool:
    """The same for a session known only by Herdr's count of its turns."""
    if not kept:
        return turn >= FIRST_TURNS
    moved = turn - kept.get("turn", 0)
    return moved >= MOVED_TURNS or (moved > 0 and now - kept.get("checked", 0) >= QUIET_SECONDS)


def recent(turns: list[Json]) -> list[Json]:
    """The latest turns, reaching back until enough of them counted."""
    start, found = len(turns), 0
    while start and found < SHOWN_TURNS and len(turns) - start < MOST_TURNS:
        start -= 1
        found += counted(turns[start])
    return turns[start:]


def replaceable(name: str, title: str, kept: Json) -> bool:
    """Whether a tab's name was set by a program: nobody's typed name is replaced."""
    return name in {"", clean_title(title), kept.get("name")} or name.lower() in AGENT_NAMES


def candidates(doc: Json, terminals: list[Json], claude: list[Json], parents: dict[int, int]) -> list[Json]:
    """Each tab with an agent in it, with the session that was active last."""
    found: list[Json] = []
    live = {t["address"]: t for t in terminals if t.get("state") == "live"}
    for space in (doc.get("value") or {}).get("spaces", []):
        for tab in space.get("tabs", []):
            panes = [live.get(p["content"].get("terminal")) for p in hs.pane_entries(tab.get("root", {}))]
            agents = [t for t in panes if t and (t.get("status") or {}).get("app")]
            if not agents:
                continue
            terminal = max(agents, key=lambda t: t.get("status_ms") or 0)
            row = {
                "tab": tab.get("id"),
                "name": tab.get("name") or "",
                "title": terminal.get("title") or "",
                "app": terminal["status"]["app"],
                "terminal": terminal["address"],
                "turn": int(terminal.get("turn") or 0),
                "session": f"terminal:{terminal['address']}",
            }
            if row["app"] == CLAUDE:
                pid = terminal.get("pid")
                mine = [s for s in claude if pid and hs.descends_from(int(s["pid"]), int(pid), parents)]
                if not mine:
                    continue
                row["session"] = max(mine, key=lambda s: s.get("updatedAt") or 0)["sessionId"]
            found.append(row)
    return found


def question(current: str, session: Json) -> str:
    lines = [f"Current name: {current or '(none)'}"]
    if screen := session.get("screen"):
        lines += ["What is on the agent's screen now:", screen]
    else:
        lines.append("Recent turns, oldest first:")
        for turn in recent(session["turns"]):
            outcome = f" | came of it: {turn['reply']}" if turn["reply"] else ""
            lines.append(f"- asked: {turn['prompt']}{outcome}")
    if session.get("recap"):
        lines.append(f"Latest recap: {session['recap']}")
    return "\n".join(lines)


def tidy(reply: str) -> str | None:
    """The model's reply as a tab name, or None when it isn't one."""
    name = " ".join(reply.split()).strip("\"'`*. ")
    return name if name and len(name) <= MAX_NAME and len(name.split()) <= 8 else None


def model_command() -> tuple[list[str], str]:
    """The command that names, and the text to put before the question on its standard input."""
    if custom := os.environ.get("HERDR_NAMER_COMMAND"):
        return shlex.split(custom, posix=os.name != "nt"), f"{INSTRUCTION}\n\n"
    claude = shutil.which("claude")
    if claude is None:
        sys.exit("claude is not on the PATH")
    flags = ["-p", "--model", MODEL, "--safe-mode", "--tools", "", "--no-session-persistence"]
    return [claude, *flags, "--system-prompt", INSTRUCTION], ""


def ask(current: str, session: Json) -> str | None:
    command, preface = model_command()
    hs.STATE.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(
        command,
        input=preface + question(current, session),
        cwd=hs.STATE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=90,
        creationflags=hs.NO_WINDOW,
        check=False,
    )
    if done.returncode:
        sys.exit(f"the naming model failed: {(done.stderr or done.stdout).strip()[:200]}")
    return tidy(done.stdout)


def load_state() -> Json:
    try:
        found = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fmt: skip
        return {}
    return found if isinstance(found, dict) else {}


def save_state(state: Json) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state), encoding="utf-8")


def look(tab: Json, kept: Json, now: float, *, force: bool) -> tuple[Json | None, Json, str | None]:
    """A tab's session, what to remember it by, and why it is left as it is (None: name it)."""
    if tab["app"] != CLAUDE:
        if not os.environ.get("HERDR_NAMER_COMMAND"):
            return None, {}, f"{tab['app']}: set HERDR_NAMER_COMMAND to name it"
        if not (force or screen_due(tab["turn"], kept, now)):
            return None, {}, "nothing new enough"
        return {"turns": [], "screen": sources.screen_text(tab["terminal"])}, {"turn": tab["turn"]}, None
    transcript = sources.claude_transcript(tab["session"])
    if transcript is None:
        return None, {}, "no transcript"
    mtime = transcript.stat().st_mtime
    if kept and kept.get("mtime") == mtime and not force:
        return None, {}, "unchanged"
    session = sources.claude_session(transcript)
    if session["renamed"]:
        return None, {}, "renamed with /rename"
    if not session["turns"]:
        return None, {}, "no requests yet"
    if not (force or due(session, kept, now)):
        return None, {}, "nothing new enough"
    return session, {"seen": session["turns"][-1]["at"], "mtime": mtime}, None


def name_tabs(tabs: list[Json], state: Json, *, force: bool, dry_run: bool, now: float) -> list[str]:
    """Name the tabs that are due, and say what happened to each."""
    said: list[str] = []
    asked = 0
    for tab in tabs:
        kept = state.get(tab["session"]) or {}
        shown = tab["name"] or "(unnamed)"
        if not replaceable(tab["name"], tab["title"], kept):
            said.append(f"{shown}: left, its name was typed")
            continue
        session, mark, reason = look(tab, kept, now, force=force)
        if reason:
            said.append(f"{shown}: left, {reason}")
            continue
        assert session is not None
        if dry_run or (asked >= PER_RUN and not force):
            said.append(f"{shown}: {'would be named' if dry_run else 'next run'}")
            continue
        asked += 1
        name = ask(tab["name"], session)
        if name and name != tab["name"]:
            hs.app_do("tab.rename", {"id": tab["tab"], "name": name})
            said.append(f"{shown} -> {name}")
        else:
            said.append(f"{shown}: kept")
        state[tab["session"]] = {"name": name or tab["name"], "checked": now, **mark}
        save_state(state)
    return said


def main() -> None:
    parser = argparse.ArgumentParser(description="Name Herdr tabs after their sessions' latest work.")
    parser.add_argument("--force", action="store_true", help="name every session now")
    parser.add_argument("--dry-run", action="store_true", help="change nothing and call no model")
    args = parser.parse_args()
    doc, listing = hs.hc_call(("doc.get", {"name": "herdr-app"}), ("terminal.list", {}))
    tabs = candidates(doc, listing["terminals"], hs.running_claude_sessions(), hs.parent_pids())
    for line in name_tabs(tabs, load_state(), force=args.force, dry_run=args.dry_run, now=time.time()):
        print(line)


if __name__ == "__main__":
    main()
