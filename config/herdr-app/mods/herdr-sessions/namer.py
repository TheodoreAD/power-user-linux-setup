"""Rename Herdr tabs after what their Claude Code session has been doing lately.

Claude Code titles a session once, from its first prompt, so a long session keeps that name. This
asks a small model for a name from the latest requests, and renames the tab.

A session is looked at when it has new requests since last time: three of them, or one and twenty
minutes. Only a name nobody typed is replaced: an unnamed tab, one still showing the terminal's
title or the agent's name, or the one set here before. A session renamed with `/rename` is left
alone, and renaming a tab to nothing hands it back.

The model is Claude Code's small one, run as `claude -p` with no tools, no settings and no saved
session, on the same account as the sessions. It is sent the current name, the last few requests
and the last recap. A call is about 1,100 tokens in.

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
import re
import shutil
import subprocess
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import herdr_sessions as hs

Json = dict[str, Any]

STATE_FILE = hs.STATE / "names.json"
MODEL = "haiku"
NEW_PROMPTS = 3  # this many new requests are looked at straight away
QUIET_SECONDS = 20 * 60  # fewer wait this long after the last look
FIRST_PROMPTS = 2  # a session with fewer is still about what it opened with
PER_RUN = 3
SHOWN_PROMPTS = 6
PROMPT_CHARS = 300
TAIL_BYTES = 2_000_000
MAX_NAME = 48
AGENT_NAMES = {"claude", "claude code"}
INSTRUCTION = (
    "You name a coding session for a narrow sidebar. Reply with the name only: at most five words, "
    "no quotes, no full stop. Say what the recent requests are about, the latest counting most. If the "
    "current name still says that, reply with it unchanged."
)


def clean_title(title: str) -> str:
    """A terminal title without the status glyph in front of it."""
    return re.sub(r"^[^\w(\[~/]+", "", title or "").strip()


def text_of(record: Json) -> str | None:
    """What the person typed in a transcript record, or None."""
    if record.get("type") == "attachment":
        attached = record.get("attachment") or {}
        if attached.get("type") != "queued_command" or attached.get("commandMode") != "prompt":
            return None
        content = attached.get("prompt")
    elif record.get("type") == "user":
        if any(record.get(flag) for flag in ("isSidechain", "isMeta", "isCompactSummary", "isVisibleInTranscriptOnly")):
            return None
        content = (record.get("message") or {}).get("content")
    else:
        return None
    if isinstance(content, list):
        blocks = [b for b in content if isinstance(b, dict)]
        if any(b.get("type") == "tool_result" for b in blocks):
            return None
        content = " ".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")
    text = " ".join(str(content or "").split())
    return None if not text or text.startswith(("<", "[Request interrupted")) else text


def moment(record: Json) -> float:
    try:
        return datetime.fromisoformat(str(record.get("timestamp"))).timestamp()
    except ValueError:
        return 0.0


def parse_lines(lines: list[bytes]) -> tuple[list[tuple[float, str]], str]:
    """The requests in these transcript lines, and the latest recap."""
    prompts: list[tuple[float, str]] = []
    recap = ""
    for line in lines:
        # Most lines are answers and tool output: only these can matter.
        if not any(mark in line for mark in (b'"type":"user"', b'"queued_command"', b'"away_summary"')):
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        if record.get("subtype") == "away_summary":
            recap = str(record.get("content") or "")
        elif said := text_of(record):
            prompts.append((moment(record), said[:PROMPT_CHARS]))
    return prompts, recap[:600]


def read_session(transcript: Path) -> Json:
    """The latest requests of a session, its latest recap, and whether its person named it."""
    with transcript.open("rb") as f:
        named = any(b'"custom-title"' in line for line in f)
        size = transcript.stat().st_size
        f.seek(max(0, size - TAIL_BYTES))
        prompts, recap = parse_lines(f.read().splitlines())
        # A long turn can fill the tail with tool output and hold no requests at all.
        if len(prompts) < SHOWN_PROMPTS and size > TAIL_BYTES:
            f.seek(0)
            prompts, recap = parse_lines(f.read().splitlines())
    return {"prompts": prompts, "recap": recap, "renamed": named}


def due(session: Json, kept: Json, now: float) -> bool:
    """Whether the session has said enough since it was last looked at."""
    if not kept:
        return len(session["prompts"]) >= FIRST_PROMPTS
    new = sum(at > kept.get("seen", 0) for at, _ in session["prompts"])
    return new >= NEW_PROMPTS or (new > 0 and now - kept.get("checked", 0) >= QUIET_SECONDS)


def replaceable(name: str, title: str, kept: Json) -> bool:
    """Whether a tab's name was set by a program: nobody's typed name is replaced."""
    return name in {"", clean_title(title), kept.get("name")} or name.lower() in AGENT_NAMES


def candidates(doc: Json, terminals: list[Json], claude: list[Json], parents: dict[int, int]) -> list[Json]:
    """Each tab with a Claude session in it, with the session that was active last."""
    found: list[Json] = []
    live = {t["address"]: t for t in terminals if t.get("state") == "live"}
    for space in (doc.get("value") or {}).get("spaces", []):
        for tab in space.get("tabs", []):
            panes = [live.get(p["content"].get("terminal")) for p in hs.pane_entries(tab.get("root", {}))]
            mine = [
                (session, terminal)
                for terminal in panes
                if terminal and terminal.get("pid")
                for session in claude
                if hs.descends_from(int(session["pid"]), int(terminal["pid"]), parents)
            ]
            if not mine:
                continue
            session, terminal = max(mine, key=lambda pair: pair[0].get("updatedAt") or 0)
            found.append(
                {
                    "tab": tab.get("id"),
                    "name": tab.get("name") or "",
                    "title": terminal.get("title") or "",
                    "session": session["sessionId"],
                }
            )
    return found


def question(current: str, session: Json) -> str:
    lines = [f"Current name: {current or '(none)'}", "Recent requests, oldest first:"]
    lines += [f"- {said}" for _, said in session["prompts"][-SHOWN_PROMPTS:]]
    if session["recap"]:
        lines.append(f"Latest recap: {session['recap']}")
    return "\n".join(lines)


def tidy(reply: str) -> str | None:
    """The model's reply as a tab name, or None when it isn't one."""
    name = " ".join(reply.split()).strip("\"'`*. ")
    return name if name and len(name) <= MAX_NAME and len(name.split()) <= 8 else None


def ask(current: str, session: Json) -> str | None:
    claude = shutil.which("claude")
    if claude is None:
        sys.exit("claude is not on the PATH")
    hs.STATE.mkdir(parents=True, exist_ok=True)
    command = [claude, "-p", "--model", MODEL, "--safe-mode", "--tools", "", "--no-session-persistence"]
    done = subprocess.run(
        [*command, "--system-prompt", INSTRUCTION],
        input=question(current, session),
        cwd=hs.STATE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=90,
        creationflags=hs.NO_WINDOW,
        check=False,
    )
    if done.returncode:
        sys.exit(f"claude -p failed: {(done.stderr or done.stdout).strip()[:200]}")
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


def why_not(tab: Json, session: Json | None, kept: Json, now: float, force: bool) -> str | None:
    """Why a tab is left as it is, or None when it is to be named."""
    if session is None:
        return "no transcript"
    if session["renamed"]:
        return "renamed with /rename"
    if not replaceable(tab["name"], tab["title"], kept):
        return "its name was typed"
    if not session["prompts"]:
        return "no requests yet"
    if not force and not due(session, kept, now):
        return "nothing new enough"
    return None


def name_tabs(tabs: list[Json], state: Json, *, force: bool, dry_run: bool, now: float) -> list[str]:
    """Name the tabs that are due, and say what happened to each."""
    said: list[str] = []
    asked = 0
    for tab in tabs:
        kept = state.get(tab["session"]) or {}
        transcript = next(hs.CLAUDE_PROJECTS.glob(f"*/{tab['session']}.jsonl"), None)
        shown = tab["name"] or "(unnamed)"
        grown = transcript.stat().st_mtime if transcript else 0.0
        if kept and kept.get("mtime") == grown and not force:
            said.append(f"{shown}: left, unchanged")
            continue
        session = read_session(transcript) if transcript else None
        if reason := why_not(tab, session, kept, now, force):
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
        seen = session["prompts"][-1][0]
        state[tab["session"]] = {"name": name or tab["name"], "seen": seen, "checked": now, "mtime": grown}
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
