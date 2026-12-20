"""What an agent session has been doing, one reader per harness.

The namer works on turns: what was asked, what came of it, and how many tools ran. Claude Code's
transcripts give those. For any other agent Herdr can read the terminal's screen, which is less exact
but needs to know nothing about the agent.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import herdr_sessions as hs

Json = dict[str, Any]

PROMPT_CHARS = 300
REPLY_CHARS = 160
RECAP_CHARS = 600
TAIL_BYTES = 2_000_000
ENOUGH_TURNS = 14  # fewer than this in the tail, and the whole file is read
SCREEN_LINES = 120
SCREEN_CHARS = 3000


def one_line(text: object, limit: int) -> str:
    return " ".join(str(text or "").split())[:limit]


# --- Claude Code ------------------------------------------------------------------------------


def typed(record: Json) -> str | None:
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


def answered(turn: Json, record: Json) -> None:
    """Add an assistant record to the turn it answers."""
    for block in (record.get("message") or {}).get("content") or []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "tool_use":
            turn["calls"] += 1
        elif block.get("type") == "text" and str(block.get("text", "")).strip():
            turn["reply"] = one_line(block["text"], REPLY_CHARS)


def parse_lines(lines: list[bytes]) -> tuple[list[Json], str]:
    """The turns in these transcript lines, and the latest recap."""
    turns: list[Json] = []
    recap = ""
    marks = (b'"type":"user"', b'"type":"assistant"', b'"queued_command"', b'"away_summary"')
    for line in lines:
        if not any(mark in line for mark in marks):
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict) or record.get("isSidechain"):
            continue
        if record.get("subtype") == "away_summary":
            recap = str(record.get("content") or "")
        elif said := typed(record):
            turns.append({"at": moment(record), "prompt": said[:PROMPT_CHARS], "reply": "", "calls": 0})
        elif turns and record.get("type") == "assistant":
            answered(turns[-1], record)
    return turns, recap[:RECAP_CHARS]


def claude_session(transcript: Path) -> Json:
    """A Claude Code session's turns, its latest recap, and whether its person named it."""
    with transcript.open("rb") as f:
        named = any(b'"custom-title"' in line for line in f)
        size = transcript.stat().st_size
        f.seek(max(0, size - TAIL_BYTES))
        turns, recap = parse_lines(f.read().splitlines())
        # A long turn can fill the tail with tool output and hold few turns or none.
        if len(turns) < ENOUGH_TURNS and size > TAIL_BYTES:
            f.seek(0)
            turns, recap = parse_lines(f.read().splitlines())
    return {"turns": turns, "recap": recap, "renamed": named}


def claude_transcript(session_id: str) -> Path | None:
    return next(hs.CLAUDE_PROJECTS.glob(f"*/{session_id}.jsonl"), None)


# --- any other agent --------------------------------------------------------------------------


def screen_text(terminal: str) -> str:
    """The latest text on a terminal's screen, without the lines that only draw boxes."""
    (screen,) = hs.hc_call(("terminal.read", {"address": terminal, "lines": SCREEN_LINES}))
    text = screen.get("text") or "\n".join(str(row) for row in screen.get("lines", []))
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if any(c.isalnum() for c in line))[-SCREEN_CHARS:]
