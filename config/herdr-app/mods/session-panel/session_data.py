"""What a Claude Code session did, prompt by prompt, for the session panel to draw.

The panel mod only draws. This reads Claude Code's own files and prints compact JSON. Why the two
are split this way is in power-user-linux-setup's contributing/session-panel.md.

  session   the prompt timeline of one session: for each prompt its time, how long the work took,
            the tokens it used, every tool call in order (its kind, a short label and whether it
            failed), the files it changed with lines added and removed, and the start of the final
            reply. Newest prompt first. With the `stamp` of an earlier answer in --known, a session
            that has not grown since is only said to be unchanged.
            Tokens are what the API reported for each model call, counted once per message: input
            that was not cached, cache writes, cache reads and output. A subagent's own transcript
            is counted into the prompt that started it. Calls Claude Code does not record, such as
            the one that writes a compaction summary, are not in the numbers.
  call      one or more of those tool calls in full, read from the transcript when the panel
            opens its row: the command or arguments, the output, and for an edit the changed lines.
  history   the sessions Claude Code has kept for one folder, newest first, with title, first
            and last prompt, and whether one is running now.
  plans     the open plans of the repo a folder is in, from the repo and the plans store: what is
            in progress, planned or blocked first, then the most recently updated ideas, each with
            its title, status, when it was created (its file name's date) and last updated; and the
            plans finished most recently, retired ones included. Asked of plan-conveyor's plans.py,
            so that skill has to be installed. The times of day come from git: the first and last
            commit of the plan's file, shown where they fall on the plan's own dates.

Where the data comes from: ~/.claude/projects/<folder>/<session id>.jsonl, one JSON record per
line, the subagents' transcripts under <session id>/subagents/ beside it, and
~/.claude/sessions/<pid>.json for the running ones. Both are undocumented and change
between versions, so a record or a field this does not know is skipped, never an error. A session
is found from a Herdr terminal's shell pid the same way herdr-sessions finds it: through the
process tree, with that mod's helper in the folder beside this one.

A transcript can be many megabytes and the panel refreshes while the agent works, so the parse is
incremental: what was read is kept in $XDG_CACHE_HOME/herdr-session-panel/<session id>.json
(default ~/.cache) with the byte offset it reached, and each run reads only what was appended, up
to the last complete line. Standard library only, for Windows, Linux and macOS.

It runs on Python 3.11 and up while this repo is formatted for 3.14, whose formatter drops the
parentheses in `except (A, B)`. Older Pythons require them, hence `# fmt: skip` on those lines.

Usage:
  python session_data.py session --pid <shell pid> [--limit N]
  python session_data.py session --id <session id> | --transcript <file>
  python session_data.py call --id <session id> --call <tool use id> [--call ...] [--full]
  python session_data.py history --cwd <folder> [--limit N]
  python session_data.py plans --cwd <folder> [--limit N]
"""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 -- runs on whatever python3 it meets, so it checks
    sys.exit("session_data.py needs Python 3.11 or newer")

import argparse
import difflib
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

Json = dict[str, Any]

HOME = Path.home()
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "herdr-session-panel"
CLAUDE_PROJECTS = HOME / ".claude" / "projects"
PLAN_CONVEYOR = HOME / ".agents" / "skills" / "plan-conveyor" / "scripts" / "plans.py"
# Run from the Herdr mod, a child console program would otherwise flash a window on Windows.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CACHE_VERSION = 13
# Our name for each token count, and Claude Code's.
TOKENS = {
    "in": "input_tokens",
    "write": "cache_creation_input_tokens",
    "read": "cache_read_input_tokens",
    "out": "output_tokens",
}
PROMPT_CHARS = 200
PROMPT_EXCERPT_CHARS = 1200
LABEL_CHARS = 160
REPLY_CHARS = 2000
EARLIER_REPLIES = 20  # of a turn, newest kept, each cut shorter than the last reply
EARLIER_CHARS = 1200
# How much of a call's output `call` gives: lines and characters, without and with --full.
OUTPUT_CAP = (200, 20_000)
FULL_OUTPUT_CAP = (4000, 400_000)
LINE_CHARS = 600
# Lines compared exactly when counting an edit's changed lines; a larger edit is counted by size.
DIFF_LINES = 2000
# Bytes read from each end of a transcript to describe it in `history`.
SAMPLE_BYTES = 64 * 1024

# What a tool call does, which is how the panel groups and colours it. Anything else is "other".
KINDS = {
    "shell": ("Bash", "PowerShell", "Monitor"),
    "edit": ("Edit", "MultiEdit", "Write", "NotebookEdit"),
    "read": ("Read", "NotebookRead", "LSP"),
    "search": ("Grep", "Glob"),
    "web": ("WebFetch", "WebSearch"),
    "agent": ("Agent", "Task", "Workflow"),
    "ask": ("AskUserQuestion",),
}
KIND_OF = {tool: kind for kind, tools in KINDS.items() for tool in tools}
# A toolchain shown in the header: the files that say a folder uses it, and what prints its version.
TOOLCHAINS = {
    "node": (("package.json", ".nvmrc", ".node-version"), ("node", "--version")),
    "rust": (("Cargo.toml",), ("rustc", "--version")),
    "go": (("go.mod",), ("go", "version")),
}
# The program a command line starts with, after PowerShell's call operator and a `cd` out of the way.
PROGRAM = re.compile(
    r"""^\s*(?:(?:cd|Set-Location)\s+(?:"[^"]*"|'[^']*'|\S+)\s*(?:&&|;)\s*)?"""
    r"""(?:&\s*)?["']?([A-Za-z][\w.-]*)"""
)
ANSI = re.compile(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-_])")
# Text Claude Code puts in a user record that the user did not type.
NOT_A_PROMPT = ("<local-command", "<system-reminder", "<task-notification", "<bash-", "Caveat:", "[Request interrupted")
# USD per million tokens: input, cache read, output, from the API's pricing page on 2026-12-20. A
# model is matched by the start of its id, so the longer names come first.
PRICES = {
    "claude-fable-5-2": (8, 0.2, 40),
    "claude-fable-5-1": (10, 0.25, 50),
    "claude-fable-5": (10, 1, 50),
    "claude-mythos-5-2": (8, 0.2, 40),
    "claude-mythos-5": (10, 1, 50),
    "claude-opus-5-5": (4, 0.2, 20),
    "claude-opus-5": (5, 0.5, 25),
    "claude-opus-4": (5, 0.5, 25),
    "claude-sonnet-5-5": (2, 0.1, 10),
    "claude-sonnet-5": (2, 0.2, 10),
    "claude-sonnet-4": (3, 0.3, 15),
    "claude-haiku-5-5": (0.1, 0.01, 0.5),
    "claude-haiku-4": (1, 0.1, 5),
}
HOUR = 3600
HAIKU_LONG_PROMPT = 100_000  # tokens past which Haiku 5.5 costs five times as much
HANDBACK = "SubagentHandback"  # the call by which a background subagent delivers its report
AGENT_CALLS = 200  # the newest of one subagent's calls that the timeline is given
# Slash commands that steer Claude Code itself and ask the agent for nothing.
HOUSEKEEPING = {
    "/clear",
    "/compact",
    "/config",
    "/context",
    "/cost",
    "/effort",
    "/exit",
    "/help",
    "/model",
    "/rename",
    "/resume",
    "/status",
    "/usage",
}
# Claude Code wraps pasted text in these; the words inside are what the prompt says.
PASTE_TAG = re.compile(r"</?pasted_content\b[^>]*>")
COMMAND_NAME = re.compile(r"<command-name>\s*(.*?)\s*</command-name>", re.DOTALL)
COMMAND_ARGS = re.compile(r"<command-args>\s*(.*?)\s*</command-args>", re.DOTALL)


# --- reading records ------------------------------------------------------------------------


def first_line(text: str, limit: int) -> str:
    line = next((ln.strip() for ln in text.splitlines() if ln.strip()), "")
    return line if len(line) <= limit else line[: limit - 1] + "…"


def excerpt(text: str, limit: int) -> str:
    """The text with its line breaks, cut at `limit` characters."""
    text = text.strip()
    return text if len(text) <= limit else text[: limit - 1] + "…"


def epoch(stamp: Any) -> float | None:
    """A record's ISO timestamp as Unix seconds, or None when it has none."""
    try:
        return datetime.fromisoformat(str(stamp)).timestamp()
    except ValueError:
        return None


def prompt_text(record: Json) -> str | None:
    """What the user typed in this record, or None when it is not a prompt of theirs.

    Tool results, the harness's own notes, a compaction summary and a subagent's conversation are
    all user records too."""
    if record.get("type") != "user":
        return None
    if any(record.get(flag) for flag in ("isSidechain", "isMeta", "isCompactSummary", "isVisibleInTranscriptOnly")):
        return None
    content = (record.get("message") or {}).get("content")
    if isinstance(content, list):
        blocks = [b for b in content if isinstance(b, dict)]
        if any(b.get("type") == "tool_result" for b in blocks):
            return None
        content = "\n".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")
    if not isinstance(content, str):
        return None
    text = content.strip()
    if name := COMMAND_NAME.search(text):  # a slash command or a skill the user invoked
        if name.group(1) in HOUSEKEEPING:
            return None
        args = COMMAND_ARGS.search(text)
        return f"{name.group(1)} {args.group(1) if args else ''}".strip()
    return None if not text or text.startswith(NOT_A_PROMPT) else PASTE_TAG.sub("", text).strip()


def queued_prompt(record: Json) -> str | None:
    """A prompt the user sent while the agent was working, which arrives as an attachment."""
    attachment = record.get("attachment")
    if record.get("type") != "attachment" or not isinstance(attachment, dict):
        return None
    if attachment.get("type") != "queued_command" or attachment.get("commandMode") != "prompt":
        return None
    origin = attachment.get("origin")
    text = attachment.get("prompt")
    if isinstance(origin, dict) and origin.get("kind") != "human":
        return None
    return text.strip() if isinstance(text, str) and text.strip() else None


def line_counts(old: str, new: str) -> tuple[int, int]:
    """Lines added and removed by replacing `old` with `new`."""
    a, b = old.splitlines(), new.splitlines()
    if len(a) + len(b) > DIFF_LINES:
        return len(b), len(a)
    added = removed = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            removed += i2 - i1
        if tag in ("replace", "insert"):
            added += j2 - j1
    return added, removed


def file_change(tool: str, args: Json) -> tuple[str, int, int] | None:
    """The file a tool call changes with the lines it adds and removes, or None."""
    path = args.get("file_path") or args.get("notebook_path")
    if not isinstance(path, str):
        return None
    if tool == "Edit":
        return (path, *line_counts(str(args.get("old_string", "")), str(args.get("new_string", ""))))
    if tool == "MultiEdit":
        edits = args.get("edits") or []
        pairs = [line_counts(str(e.get("old_string", "")), str(e.get("new_string", ""))) for e in edits]
        return path, sum(p[0] for p in pairs), sum(p[1] for p in pairs)
    if tool == "Write":
        return path, len(str(args.get("content", "")).splitlines()), 0
    return path, len(str(args.get("new_source", "")).splitlines()), 0  # NotebookEdit


TITLE_RECORDS = {"custom-title": "customTitle", "agent-name": "agentName", "ai-title": "aiTitle"}


def note_title(titles: Json, record: Json) -> None:
    """Remember a record that names the session. `/rename` writes custom-title and wins."""
    field = TITLE_RECORDS.get(str(record.get("type")))
    if field and isinstance(record.get(field), str):
        titles[record["type"]] = record[field]


def best_title(titles: Json) -> str | None:
    return titles.get("custom-title") or titles.get("agent-name") or titles.get("ai-title")


def no_tokens() -> Json:
    return dict.fromkeys(TOKENS, 0) | {"usd": 0.0}


def add_tokens(into: Json, more: Json) -> Json:
    for name in (*TOKENS, "usd"):
        into[name] += more[name]
    return into


def counts(tokens: Json) -> Json:
    """The token counts alone, without the cost worked out from them."""
    return {name: tokens[name] for name in TOKENS}


def list_price(model: str, usage: Json) -> float:
    """What a model call costs at the API's list prices, in USD. A subscription is not billed this
    way; it is the best single measure of how much a call used, since output, cache writes, cache
    reads and the model all weigh differently."""
    name = next((known for known in PRICES if model.startswith(known)), None)
    if name is None:
        family = next((f for f in ("fable", "mythos", "opus", "haiku") if f in model), "sonnet")
        name = next(known for known in PRICES if family in known)
    uncached, cached, out = PRICES[name]
    fresh, wrote, read = (usage.get(TOKENS[key]) or 0 for key in ("in", "write", "read"))
    if name == "claude-haiku-5-5" and fresh + wrote + read > HAIKU_LONG_PROMPT:
        uncached, cached, out = uncached * 5, cached * 5, out * 5
    hour = (usage.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0
    # A cache write costs 1.25 times the input price when it lasts 5 minutes and twice when an hour.
    written = (wrote - hour) * 1.25 + hour * 2
    return ((fresh + written) * uncached + read * cached + (usage.get(TOKENS["out"]) or 0) * out) / 1_000_000


def count_usage(counted: Json, into: Json, record: Json) -> None:
    """Add an assistant record's tokens to `into`. One model call writes a record per block of its
    answer, each repeating the same usage, so `counted` keeps the messages already added."""
    message = record.get("message") or {}
    usage, key = message.get("usage"), message.get("id")
    if not isinstance(usage, dict) or not key or key in counted:
        return
    counted[key] = 1
    for name, field in TOKENS.items():
        if isinstance(usage.get(field), int):
            into[name] += usage[field]
    into["usd"] += list_price(str(message.get("model") or ""), usage)


def new_turn(text: str, stamp: float | None, key: Any) -> Json:
    return {
        "id": key,
        "start": stamp,
        "end": stamp,
        "prompt": first_line(text, PROMPT_CHARS),
        "full": excerpt(text, PROMPT_EXCERPT_CHARS),
        "calls": [],
        "reply": "",
        "replied": None,  # when
        "earlier": [],  # the replies before it, oldest first
        "tokens": no_tokens(),
        "agent_tokens": no_tokens(),  # from a transcript that keeps its subagents' records inline
    }


def parse(line: str) -> Json | None:
    """One transcript line as a record, or None for a line that is not one."""
    try:
        record = json.loads(line)
    except ValueError:
        return None
    return record if isinstance(record, dict) else None


def turn_start(record: Json) -> tuple[str, float | None] | None:
    """The prompt this record is and when it was sent, or None when it is not one."""
    text = prompt_text(record)
    if text is not None:
        return text, epoch(record.get("timestamp"))
    queued = queued_prompt(record)
    if queued is None:
        return None
    return queued, epoch((record.get("attachment") or {}).get("timestamp")) or epoch(record.get("timestamp"))


def feed(state: Json, lines: list[str]) -> None:
    """Add the transcript records in `lines` to `state`, which holds the turns found so far."""
    turns: list[Json] = state["turns"]
    for record in filter(None, map(parse, lines)):
        if record.get("cwd"):
            state["cwd"] = record["cwd"]
        note_title(state["titles"], record)
        if start := turn_start(record):
            # The panel keys what is open by this, so no two turns may share one.
            key = record.get("uuid") or record.get("promptId") or len(turns)
            turns.append(new_turn(start[0], start[1], key))
        elif turns and record.get("isSidechain"):
            count_usage(state["counted"], turns[-1]["agent_tokens"], record)
        elif turns:
            stamp, kind = epoch(record.get("timestamp")), record.get("type")
            if stamp is not None and kind in ("assistant", "user"):
                turns[-1]["end"] = stamp
            if kind == "assistant":
                count_usage(state["counted"], turns[-1]["tokens"], record)
                note_call(state, record)
                add_assistant(state, turns[-1], record)
            elif kind == "user":
                mark_results(state, record)


def note_call(state: Json, record: Json) -> None:
    """Keep what the newest model call says about the session: what it ran on and what it held."""
    message = record.get("message") or {}
    usage = message.get("usage")
    if not isinstance(usage, dict):
        return
    before = state["last"] or {}
    written = usage.get("cache_creation") or {}
    # A call that wrote nothing keeps the lifetime of what was written before it.
    hour = bool(written.get("ephemeral_1h_input_tokens"))
    if not hour and not written.get("ephemeral_5m_input_tokens"):
        hour = before.get("cache_seconds") == HOUR
    state["last"] = {
        "at": epoch(record.get("timestamp")),
        "model": str(message.get("model") or before.get("model") or ""),
        "effort": str(record.get("effort") or before.get("effort") or ""),
        "context": sum(usage.get(TOKENS[name]) or 0 for name in ("in", "write", "read")),
        "cache_seconds": HOUR if hour else 300,
    }


def command_label(command: str) -> str:
    """A command's first line that does something: not blank and not only a comment."""
    lines = [ln.strip() for ln in command.splitlines()]
    telling = next((ln for ln in lines if ln and not ln.startswith("#")), "")
    return first_line(telling or command, LABEL_CHARS)


def call_label(tool: str, args: Json) -> str:
    """The one line that says what a tool call was about."""
    kind = KIND_OF.get(tool, "other")
    if kind == "shell":
        return command_label(str(args.get("command", "")))
    if kind in ("edit", "read"):
        return str(args.get("file_path") or args.get("notebook_path") or args.get("filePath") or tool)
    if kind == "search":
        where = f"  in {args['path']}" if args.get("path") else ""
        return first_line(str(args.get("pattern", "")), LABEL_CHARS) + where
    if kind == "web":
        return first_line(str(args.get("url") or args.get("query") or tool), LABEL_CHARS)
    if kind == "agent":
        return first_line(str(args.get("description") or args.get("subagent_type") or tool), LABEL_CHARS)
    if kind == "ask":
        asked = [str(q.get("question", "")) for q in args.get("questions") or [] if isinstance(q, dict)]
        return first_line(" · ".join(asked), LABEL_CHARS) or tool
    name = tool.removeprefix("mcp__").replace("__", " · ")
    detail = args.get("skill") or args.get("description") or args.get("query") or ""
    return first_line(f"{name}  {detail}".strip(), LABEL_CHARS)


def beside(name: str) -> Any:
    """A module next to this file: a mod's helper is run as a script, or loaded by path."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent / f"{name}.py")
        if spec is None or spec.loader is None:
            sys.exit(f"cannot load {name}.py")
        sys.modules[name] = module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return sys.modules[name]


def command_layout(tool: str, command: str) -> list[Json]:
    return beside("shell_layout").layout(command, tool != "Bash")


def new_call(tool: str, call_id: str, args: Json) -> Json:
    kind = KIND_OF.get(tool, "other")
    call: Json = {"id": call_id, "tool": tool, "kind": kind, "label": call_label(tool, args)}
    call |= {"failed": False, "done": False}
    if kind == "shell":
        command = str(args.get("command", ""))
        call["desc"] = first_line(str(args.get("description") or ""), LABEL_CHARS)
        call["program"] = found.group(1) if (found := PROGRAM.match(command_label(command))) else ""
        call["runs"] = beside("shell_layout").runs(command_layout(tool, command))
    elif kind == "search":
        pattern = first_line(str(args.get("pattern", "")), LABEL_CHARS)
        call["spans"] = beside("shell_layout").pattern_spans(pattern, glob=tool == "Glob")
    elif kind == "edit" and (change := file_change(tool, args)):
        _, call["added"], call["removed"] = change
    return call


def add_assistant(state: Json, turn: Json, record: Json) -> None:
    content = (record.get("message") or {}).get("content")
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text" and str(block.get("text", "")).strip():
            if turn["reply"]:
                before = {"at": turn["replied"], "text": excerpt(turn["reply"], EARLIER_CHARS)}
                turn["earlier"] = [*turn["earlier"], before][-EARLIER_REPLIES:]
            turn["reply"] = excerpt(str(block["text"]), REPLY_CHARS)
            turn["replied"] = epoch(record.get("timestamp"))
        if block.get("type") != "tool_use":
            continue
        tool, args, call_id = str(block.get("name")), block.get("input") or {}, str(block.get("id"))
        state["tool_index"][call_id] = [len(state["turns"]) - 1, len(turn["calls"])]
        turn["calls"].append(new_call(tool, call_id, args))
        if KIND_OF.get(tool) == "agent":
            state["agent_calls"][call_id] = len(state["turns"]) - 1


def mark_results(state: Json, record: Json) -> None:
    """A tool result ends its call. One that is an error means the call, an edit say, failed."""
    content = (record.get("message") or {}).get("content")
    for block in content if isinstance(content, list) else []:
        if not (isinstance(block, dict) and block.get("type") == "tool_result"):
            continue
        if where := state["tool_index"].pop(str(block.get("tool_use_id")), None):
            call = state["turns"][where[0]]["calls"][where[1]]
            call["done"] = True
            call["failed"] = bool(block.get("is_error"))


# --- the incremental read -------------------------------------------------------------------


def empty_state() -> Json:
    return {
        "version": CACHE_VERSION,
        "offset": 0,
        "turns": [],
        "tool_index": {},
        "titles": {},
        "cwd": None,
        "counted": {},  # message ids whose tokens are in
        "last": None,  # the session's newest model call of its own: model, effort, context, cache
        "agent_calls": {},  # tool use id of a subagent call -> the turn that made it
        "agents": {},  # subagent transcript -> how far it was read and what it used
    }


def read_appended(path: Path, offset: int) -> tuple[list[str], int]:
    """The complete lines written after `offset`, and where they end."""
    with path.open("rb") as f:
        f.seek(offset)
        chunk = f.read()
    complete = chunk.rfind(b"\n") + 1  # the last line may still be being written
    if not complete:
        return [], offset
    # Not splitlines(): that also splits on characters that can sit inside a JSON string.
    return chunk[:complete].decode("utf-8", "replace").split("\n"), offset + complete


def agent_meta(transcript: Path) -> Json:
    """What Claude Code writes beside a subagent's transcript: the tool use that started it, its type,
    and for one that runs in the background whether it has finished."""
    try:
        meta = json.loads(transcript.with_suffix(".meta.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):  # fmt: skip
        return {}
    return meta if isinstance(meta, dict) else {}


def subagent_files(transcript: Path) -> list[Path]:
    return sorted((transcript.with_suffix("") / "subagents").rglob("*.jsonl"))


def add_agent_record(state: Json, seen: Json, record: Json) -> None:
    """One record of a subagent's own transcript: its tokens, its calls and whether it has ended."""
    if record.get("type") == "user":
        # The same result marking as for a turn: the subagent is one turn of its own.
        mark_results({"tool_index": seen["tool_index"], "turns": [seen]}, record)
    if record.get("type") != "assistant":
        return
    count_usage(state["counted"], seen["tokens"], record)
    seen["end"] = epoch(record.get("timestamp")) or seen["end"]
    message = record.get("message") or {}
    seen["model"] = str(message.get("model") or seen["model"])
    seen["ended"] = message.get("stop_reason") == "end_turn"
    content = message.get("content")
    for block in content if isinstance(content, list) else []:
        if not (isinstance(block, dict) and block.get("type") == "tool_use"):
            continue
        tool, args, call_id = str(block.get("name")), block.get("input") or {}, str(block.get("id"))
        if tool == HANDBACK:  # its report, not a piece of its work
            seen["ended"] = True
            continue
        seen["tool_index"][call_id] = [0, len(seen["calls"])]
        seen["calls"].append(new_call(tool, call_id, args))


def new_agent() -> Json:
    used = {"offset": 0, "tokens": no_tokens(), "start": None, "end": None}
    known = {"call": None, "type": "", "model": ""}
    return used | known | {"ended": False, "running": False, "calls": [], "tool_index": {}}


def read_agents(state: Json, transcript: Path) -> bool:
    """Count what the session's subagents have used since the last run. True when one had more."""
    folder = transcript.with_suffix("") / "subagents"
    grew = False
    for path in subagent_files(transcript):
        name = path.relative_to(folder).as_posix()
        seen = state["agents"].setdefault(name, new_agent())
        meta = agent_meta(path)
        seen["call"] = seen["call"] or meta.get("toolUseId")
        seen["type"] = str(meta.get("agentType") or "")
        lines, offset = read_appended(path, seen["offset"])
        grew = grew or offset != seen["offset"]
        seen["offset"] = offset
        for record in filter(None, map(parse, lines)):
            # Not the first record: the transcript opens with attachments copied from the session,
            # which keep the times they had there.
            if seen["start"] is None and record.get("type") in ("user", "assistant"):
                seen["start"] = epoch(record.get("timestamp"))
            add_agent_record(state, seen, record)
        # A background subagent's call gets its result at launch, so only this says it still runs.
        running = meta.get("requestShape") == "background" and not meta.get("finished") and not seen["ended"]
        grew = grew or running != seen["running"]
        seen["running"] = running
    return grew


def load(transcript: Path) -> Json:
    """The parsed transcript, reading only what was appended since the last run."""
    cache = CACHE / f"{transcript.stem}.json"
    try:
        state = json.loads(cache.read_text(encoding="utf-8"))
        if state["version"] != CACHE_VERSION or state["offset"] > transcript.stat().st_size:
            state = empty_state()  # a new format, or a transcript rewritten shorter
    except (OSError, ValueError, KeyError):  # fmt: skip
        state = empty_state()
    lines, offset = read_appended(transcript, state["offset"])
    feed(state, lines)
    grew = read_agents(state, transcript) or offset != state["offset"]
    state["offset"] = offset
    if grew:
        try:
            CACHE.mkdir(parents=True, exist_ok=True)
            temporary = cache.with_suffix(".tmp")
            temporary.write_text(json.dumps(state), encoding="utf-8")
            temporary.replace(cache)
        except OSError:
            pass  # a cache that cannot be written only costs the next run a longer read
    return state


def shorten(path: str, folder: Any) -> str:
    """The path relative to the session's folder when it is inside it, else to the home folder as
    `~/…`, with forward slashes."""
    for base, prefix in ((str(folder), ""), (str(HOME), "~/")):
        try:
            return prefix + Path(path).relative_to(base).as_posix()
        except ValueError:
            continue
    return path.replace("\\", "/")


def turn_of(state: Json, agent: Json) -> int | None:
    """The turn a subagent belongs to: the one whose call started it, else (a subagent's own
    subagent) the one under way when it began."""
    if (turn := state["agent_calls"].get(agent["call"])) is not None:
        return turn
    began = agent["start"]
    if began is None:
        return None
    before = [i for i, t in enumerate(state["turns"]) if t["start"] is not None and t["start"] <= began]
    return before[-1] if before else None


def token_counts(state: Json) -> tuple[list[tuple[Json, Json]], Json]:
    """For each turn its tokens with its subagents' and the subagents' alone; and the session's."""
    from_agents = [add_tokens(no_tokens(), t["agent_tokens"]) for t in state["turns"]]
    unplaced = no_tokens()
    for agent in state["agents"].values():
        where = turn_of(state, agent)
        add_tokens(unplaced if where is None else from_agents[where], agent["tokens"])
    each = [(add_tokens(dict(t["tokens"]), a), a) for t, a in zip(state["turns"], from_agents, strict=True)]
    total = unplaced
    for all_of_turn, _agents in each:
        add_tokens(total, all_of_turn)
    return each, total


def changed_files(calls: list[Json], folder: Any) -> list[Json]:
    """Each file the calls changed, once, with its lines summed and the calls that changed it."""
    files: dict[str, Json] = {}
    for call in calls:
        if call["kind"] != "edit" or call["failed"] or "added" not in call:
            continue
        entry = files.setdefault(call["label"], {"added": 0, "removed": 0, "calls": []})
        entry["added"] += call["added"]
        entry["removed"] += call["removed"]
        entry["calls"].append(call["id"])
    return [{"path": shorten(p, folder), **entry} for p, entry in files.items()]


def shown_call(call: Json, folder: Any) -> Json:
    label = shorten(call["label"], folder) if call["kind"] in ("edit", "read") else call["label"]
    pattern, mark, where = label.partition("  in ")
    if call["kind"] == "search" and mark:
        label = f"{pattern}{mark}{shorten(where, folder)}"
    return {key: value for key, value in call.items() if key not in ("added", "removed")} | {"label": label}


def with_agent(call: Json, agents: Json, folder: Any) -> Json:
    """A subagent's call with what that subagent did: its own calls, how long, with which model."""
    shown = shown_call(call, folder)
    if (agent := agents.get(call["id"])) is None:
        return shown
    start, end, calls = agent["start"], agent["end"], agent["calls"]
    shown["done"] = call["done"] and not agent["running"]
    shown["agent"] = {
        "type": agent["type"],
        "model": re.sub(r"^claude-|-\d{8}$", "", agent["model"]),
        "seconds": round(end - start, 1) if start is not None and end is not None else None,
        "tokens": counts(agent["tokens"]),
        "calls": [shown_call(c, folder) for c in calls[-AGENT_CALLS:]],
        "earlier": max(0, len(calls) - AGENT_CALLS),
    }
    return shown


def present(state: Json, limit: int) -> Json:
    """The turns newest first."""
    turns: list[Json] = []
    tokens, total = token_counts(state)
    agents = {a["call"]: a for a in state["agents"].values() if a["call"]}
    shown = list(zip(state["turns"], tokens, strict=True))
    for turn, (used, by_agents) in reversed(shown[-limit:] if limit else shown):
        start, end = turn["start"], turn["end"]
        turns.append(
            {
                "id": turn["id"],
                "start": start,
                "seconds": round(end - start, 1) if start is not None and end is not None else None,
                "prompt": turn["prompt"],
                "full": turn["full"],
                "calls": [with_agent(c, agents, state["cwd"]) for c in turn["calls"]],
                "files": changed_files(turn["calls"], state["cwd"]),
                "reply": turn["reply"],
                "earlier": turn["earlier"][::-1],
                "tokens": counts(used),
                "agent_tokens": counts(by_agents),
                "usd": round(used["usd"], 4),
            }
        )
    calls = [c for t in state["turns"] for c in t["calls"]]
    return {
        "cwd": state["cwd"],
        "title": best_title(state["titles"]),
        "prompts": len(state["turns"]),
        "tokens": counts(total),
        "usd": round(total["usd"], 4),
        "totals": {
            "commands": sum(c["kind"] == "shell" for c in calls),
            "subagents": sum(c["kind"] == "agent" for c in calls),
            "files": len({c["label"] for c in calls if c["kind"] == "edit" and not c["failed"]}),
            "calls": len(calls),
        },
        "turns": turns,
    }


def stamp_of(state: Json, session: str, limit: int) -> str:
    """Changes whenever `present` would answer differently."""
    agents = sum(a["offset"] for a in state["agents"].values())
    running = sum(a["running"] for a in state["agents"].values())
    return f"{CACHE_VERSION}:{session}:{limit}:{state['offset']}:{agents}:{running}"


# --- what a status line shows ---------------------------------------------------------------


def snapshots() -> Path:
    """Where a status line script saves what Claude Code gave it, one file a session."""
    return CACHE.parent / "claude-status"


def read_snapshot(path: Path) -> Json:
    try:
        found = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):  # fmt: skip
        return {}
    return found if isinstance(found, dict) else {}


def limits(mine: Json) -> Json:
    """The 5 hour and weekly limits. They are the account's, so where this session has saved none, the
    newest any session saved serves. A window that has since reset says nothing."""
    found = mine.get("rate_limits")
    if not found:
        try:
            newest = max(snapshots().glob("*.json"), key=lambda p: p.stat().st_mtime, default=None)
        except OSError:
            newest = None
        found = read_snapshot(newest).get("rate_limits") if newest else None
    windows = {}
    for name in ("five_hour", "seven_day"):
        window = (found or {}).get(name) or {}
        used, resets = window.get("used_percentage"), window.get("resets_at")
        if isinstance(used, int | float) and isinstance(resets, int | float) and resets > time.time():
            windows[name] = {"used": round(used), "resets": resets}
    return windows


def git_facts(folder: str) -> Json:
    status = git(Path(folder), "status", "--porcelain=v2", "--branch")
    if not status:
        return {}
    lines = status.splitlines()
    head = next((ln.split(" ", 2)[2] for ln in lines if ln.startswith("# branch.head ")), "")
    ahead = behind = 0
    if ab := next((ln for ln in lines if ln.startswith("# branch.ab ")), ""):
        ahead, behind = (abs(int(n)) for n in ab.split()[2:4])
    dirty = sum(not ln.startswith("#") for ln in lines)
    stat = git(Path(folder), "diff", "--shortstat", "HEAD") if dirty else ""
    changed = {word: re.search(rf"(\d+) {word}", stat) for word in ("insertion", "deletion")}
    added, removed = (int(found.group(1)) if found else 0 for found in changed.values())
    return {"branch": head, "ahead": ahead, "behind": behind, "dirty": dirty, "added": added, "removed": removed}


def runtimes(folder: str) -> Json:
    """The versions a folder's own files call for: its virtual environment's Python, and each
    toolchain it has a project file for."""
    found: Json = {}
    try:
        settings = (Path(folder) / ".venv" / "pyvenv.cfg").read_text(encoding="utf-8")
        if version := re.search(r"^\s*version(?:_info)?\s*=\s*(\d+\.\d+)", settings, re.MULTILINE):
            found["python"] = version.group(1)
    except OSError:
        pass
    for name, (markers, command) in TOOLCHAINS.items():
        if not any((Path(folder) / marker).is_file() for marker in markers):
            continue
        try:
            done = subprocess.run(
                command, cwd=folder, capture_output=True, text=True, timeout=5, creationflags=NO_WINDOW, check=False
            )
        except (OSError, subprocess.TimeoutExpired):  # fmt: skip
            continue
        if version := re.search(r"\d+\.\d+(?:\.\d+)?", done.stdout):
            found[name] = version.group(0)
    return found


def facts(state: Json, transcript: Path) -> Json:
    """What the status line shows of a session, less its folder, which the sidebar names. What a
    saved status line input holds wins over what the transcript suggests."""
    said = read_snapshot(snapshots() / f"{transcript.stem}.json")
    last = state["last"] or {}
    spent = said.get("cost") or {}
    window = said.get("context_window") or {}
    starts = [t["start"] for t in state["turns"] if t["start"] is not None]
    ends = [t["end"] for t in state["turns"] if t["end"] is not None]
    cost = spent.get("total_cost_usd")
    found: Json = {
        "model": re.sub(r"^claude-|-\d{8}$", "", str(last.get("model") or "")),
        "effort": (said.get("effort") or {}).get("level") or last.get("effort") or "",
        "context": window.get("total_input_tokens") or last.get("context") or 0,
        "context_used": window.get("used_percentage"),
        "cache_seconds": last.get("cache_seconds"),
        "cache_expires": last["at"] + last["cache_seconds"] if last.get("at") else None,
        "usd": cost if cost is not None else round(token_counts(state)[1]["usd"], 2),
        "usd_estimated": cost is None,
        "seconds": ends[-1] - starts[0] if starts and ends else None,
        "api_seconds": spent["total_api_duration_ms"] / 1000 if spent.get("total_api_duration_ms") else None,
        "fast": bool(said.get("fast_mode")),
        "limits": limits(said),
    }
    if spent.get("total_duration_ms"):
        found["seconds"] = spent["total_duration_ms"] / 1000
    if folder := state["cwd"]:
        found |= git_facts(folder) | runtimes(folder)
    return found


# --- one call in full -----------------------------------------------------------------------


def plain(text: str) -> str:
    """Terminal output as it reads: no colour codes, and only what was written last on a line that
    was redrawn."""
    text = ANSI.sub("", text.replace("\r\n", "\n"))
    return "\n".join(line.rstrip("\r").rsplit("\r", 1)[-1] for line in text.split("\n"))


def capped(text: str, lines: int, chars: int) -> Json:
    """The start and the end of a long output, with what was left out said in between."""
    every = [ln if len(ln) <= LINE_CHARS else ln[: LINE_CHARS - 1] + "…" for ln in text.rstrip().split("\n")]
    total = len(every) if text.strip() else 0
    head = lines * 3 // 4
    if len(every) > lines:
        every = [*every[:head], f"… {len(every) - lines} lines cut …", *every[-(lines - head) :]]
    joined = "\n".join(every)
    if len(joined) > chars:
        joined = joined[: chars * 3 // 4] + "\n… cut …\n" + joined[-chars // 4 :]
    return {"text": joined if total else "", "lines": total}


def diff_lines(tool: str, args: Json) -> list[list[str]]:
    """An edit as `[sign, line]` rows: `+`, `-`, a space for context and `@` between hunks."""
    if tool == "Write":
        return [["+", ln] for ln in str(args.get("content", "")).splitlines()]
    if tool == "NotebookEdit":
        return [["+", ln] for ln in str(args.get("new_source", "")).splitlines()]
    rows: list[list[str]] = []
    for edit in args.get("edits") or [args]:
        old, new = str(edit.get("old_string", "")).splitlines(), str(edit.get("new_string", "")).splitlines()
        if len(old) + len(new) > DIFF_LINES:
            rows += [["-", ln] for ln in old] + [["+", ln] for ln in new]
            continue
        hunk = list(difflib.unified_diff(old, new, n=2, lineterm=""))[2:]
        rows += [["@", ""] if ln.startswith("@@") else [ln[:1], ln[1:]] for ln in hunk]
    return rows


def input_text(tool: str, args: Json) -> str:
    kind = KIND_OF.get(tool, "other")
    if kind == "shell":
        return str(args.get("command", ""))
    if kind == "edit":
        return ""
    if kind == "agent" and args.get("prompt"):
        return str(args["prompt"])
    return "\n".join(
        f"{key}: {value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)}"
        for key, value in args.items()
    )


def result_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    blocks = [b for b in content if isinstance(b, dict)] if isinstance(content, list) else []
    return "\n".join(str(b.get("text", "")) if b.get("type") == "text" else f"[{b.get('type')}]" for b in blocks)


def call_details(transcript: Path, wanted: list[str], full: bool) -> list[Json]:
    """The calls named in `wanted`, each with its arguments and output, in the order asked."""
    found: dict[str, Json] = {}
    for path in [transcript, *subagent_files(transcript)]:
        if all(call_id in found for call_id in wanted):
            break
        read_calls(path, wanted, full, found)
    add_reports(transcript, found, full)
    return [found[call_id] for call_id in wanted if call_id in found]


def report_of(path: Path) -> str:
    """What a subagent reported: what it handed back, else the last thing it wrote."""
    report = ""
    with path.open(encoding="utf-8", errors="replace", newline="\n") as f:
        for record in filter(None, map(parse, f)):
            content = (record.get("message") or {}).get("content")
            if record.get("type") != "assistant" or not isinstance(content, list):
                continue
            for block in content:
                if block.get("type") == "tool_use" and block.get("name") == HANDBACK:
                    return str((block.get("input") or {}).get("message", ""))
                if block.get("type") == "text" and str(block.get("text", "")).strip():
                    report = str(block["text"])
    return report


def add_reports(transcript: Path, found: dict[str, Json], full: bool) -> None:
    """A background subagent's result in the main transcript only says that it was launched."""
    asked = {call_id for call_id, entry in found.items() if entry["kind"] == "agent"}
    if not asked:
        return
    lines, chars = FULL_OUTPUT_CAP if full else OUTPUT_CAP
    for path in subagent_files(transcript):
        meta = agent_meta(path)
        if (call_id := str(meta.get("toolUseId"))) not in asked:
            continue
        output = capped(report_of(path), lines, chars)
        found[call_id] |= {"output": output["text"], "lines": output["lines"], "report": True}
        running = meta.get("requestShape") == "background" and not meta.get("finished")
        found[call_id]["done"] = bool(output["text"]) or not running


def read_calls(transcript: Path, wanted: list[str], full: bool, found: dict[str, Json]) -> None:
    """Add to `found` each wanted call this transcript holds."""
    lines, chars = FULL_OUTPUT_CAP if full else OUTPUT_CAP
    with transcript.open(encoding="utf-8", errors="replace", newline="\n") as f:
        for line in f:
            if not any(call_id in line for call_id in wanted):
                continue
            record = parse(line)
            content = ((record or {}).get("message") or {}).get("content")
            for block in content if isinstance(content, list) else []:
                if not isinstance(block, dict):
                    continue
                if block.get("type") == "tool_use" and (call_id := str(block.get("id"))) in wanted:
                    tool, args = str(block.get("name")), block.get("input") or {}
                    entry: Json = {"id": call_id, "tool": tool, "kind": KIND_OF.get(tool, "other")}
                    entry["input"] = capped(input_text(tool, args), *FULL_OUTPUT_CAP)["text"]
                    entry |= {"output": "", "lines": 0, "failed": False, "done": False}
                    if entry["kind"] == "shell":
                        entry["script"] = command_layout(tool, str(args.get("command", "")))
                    if entry["kind"] == "edit":
                        entry["diff"] = diff_lines(tool, args)[:lines]
                    found[call_id] = entry
                elif block.get("type") == "tool_result" and (call_id := str(block.get("tool_use_id"))) in found:
                    output = capped(plain(result_text(block.get("content"))), lines, chars)
                    found[call_id] |= {"output": output["text"], "lines": output["lines"], "done": True}
                    found[call_id]["failed"] = bool(block.get("is_error"))


# --- finding the session --------------------------------------------------------------------


def herdr_sessions() -> Any:
    """The herdr-sessions mod's helper, which knows the process tree and Claude's live records."""
    path = Path(__file__).resolve().parent.parent / "herdr-sessions" / "herdr_sessions.py"
    spec = importlib.util.spec_from_file_location("herdr_sessions", path)
    if spec is None or spec.loader is None:
        sys.exit(f"cannot load {path}: the herdr-sessions mod is installed beside this one")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def session_for_pid(pid: int, records: list[Json], parents: dict[int, int], descends: Any) -> Json | None:
    """The most recently updated running session whose process runs under `pid`."""
    under = [r for r in records if descends(int(r["pid"]), pid, parents)]
    return max(under, key=lambda r: r.get("updatedAt") or 0, default=None)


def transcript_of(session_id: str) -> Path | None:
    return next(iter(CLAUDE_PROJECTS.glob(f"*/{session_id}.jsonl")), None)


# --- history --------------------------------------------------------------------------------


def project_folder(cwd: str) -> Path:
    """Claude Code names a project's folder after its path with every other character a dash."""
    return CLAUDE_PROJECTS / re.sub(r"[^A-Za-z0-9]", "-", cwd)


def sample(transcript: Path) -> Json:
    """Describe one transcript from its two ends, without reading the middle."""
    size = transcript.stat().st_size
    with transcript.open("rb") as f:
        head = f.read(SAMPLE_BYTES)
        f.seek(max(0, size - SAMPLE_BYTES))
        tail = f.read()
    first = ""
    for line in head.decode("utf-8", "replace").split("\n"):
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict) and (text := prompt_text(record)):
            first = first_line(text, PROMPT_CHARS)
            break
    titles: Json = {}
    last = ""
    for line in tail.decode("utf-8", "replace").split("\n")[1:]:  # the first may be cut in half
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        note_title(titles, record)
        if record.get("type") == "last-prompt":
            last = first_line(str(record.get("lastPrompt", "")), PROMPT_CHARS)
    return {"title": best_title(titles), "first": first, "last": last or first}


def history(cwd: str, limit: int, running: set[str]) -> list[Json]:
    folder = project_folder(cwd)
    files = sorted(folder.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True) if folder.is_dir() else []
    return [
        {"id": f.stem, "updated": f.stat().st_mtime, "running": f.stem in running, **sample(f)}
        for f in files[: limit or None]
    ]


# --- plans ----------------------------------------------------------------------------------

PLAN_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})-")
OPEN_QUESTION = "NEEDS CLARIFICATION"
QUESTION_RE = re.compile(rf"\s*(?:>\s*)*(?:(?:[-*+]|\d+[.)])\s*(?:\[[ xX]\]\s+)?)?(\[){OPEN_QUESTION}:")
FENCE_RE = re.compile(r"\s*(```|~~~)")
PLAN_BYTES = 512 * 1024  # a plan is read for its questions up to this size


class PlansError(Exception):
    """plans.py could not say which plans a folder has."""


def plan_group(status: str) -> str:
    """The group a plan's status belongs to: a status that starts `blocked on ...` is one group."""
    return "blocked" if status.startswith("blocked") else status


GROUP_ORDER = {"in-progress": 0, "planned": 1, "blocked": 2, "idea": 3}
DONE = ("landed", "abandoned", "superseded")
FINISHED_SHOWN = 8
RETIRED_SECONDS = 60  # how long the retired plans are kept: reading them out of history takes a second


def heading(text: str, path: str) -> str:
    """A plan's first heading, or its file name without the date when it has none."""
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return PLAN_DATE.sub("", Path(path).stem).replace("-", " ")


def plan_title(path: str) -> str:
    try:
        with Path(path).open("rb") as f:
            head = f.read(4096).decode("utf-8", "replace")
    except OSError:
        head = ""
    return heading(head, path)


# --- what git knows about plan files --------------------------------------------------------


def git(folder: Path, *args: str) -> str:
    """Git's answer about `folder`, or nothing when it is in no repo or git is missing."""
    command = ["git", "-c", "core.quotepath=false", "-C", str(folder), *args]
    try:
        done = subprocess.run(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
            creationflags=NO_WINDOW,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):  # fmt: skip
        return ""
    return done.stdout if done.returncode == 0 else ""


def commit_times(log: str) -> dict[str, tuple[float, float]]:
    """From `git log --name-status --format=%x01%at`, newest first: when each file was first and
    last committed, under the name it has now."""
    names: dict[str, str] = {}
    times: dict[str, tuple[float, float]] = {}
    stamp = 0.0
    for line in log.split("\n"):
        if line.startswith("\x01"):
            stamp = float(line[1:])
            continue
        kind, *paths = line.split("\t")
        if not paths:
            continue
        now = names.get(paths[-1], paths[-1])
        if kind.startswith("R"):
            names[paths[0]] = now
        times[now] = (stamp, times.get(now, (stamp, stamp))[1])
    return times


def folder_times(folder: Path) -> dict[str, tuple[float, float]]:
    return commit_times(git(folder, "log", "-M", "--relative", "--name-status", "--format=%x01%at", "--", "."))


def clock_time(stamp: float) -> str:
    return datetime.fromtimestamp(stamp, tz=UTC).astimezone().strftime("%Y-%m-%d %H:%M")  # this machine's time


def created_at(day: str | None, times: tuple[float, float] | None) -> str | None:
    """`day` with the time of day, when the first commit was made that day. A plan committed here
    later than it was written keeps its date alone."""
    if not times:
        return day
    first = clock_time(times[0])
    return first if day is None or first.startswith(day) else day


def updated_at(day: str | None, times: tuple[float, float] | None) -> str | None:
    """The last commit, unless the plan says it was updated after that: an edit not committed yet."""
    if not times:
        return day
    last = clock_time(times[1])
    return last if day is None or last[:10] >= day else day


def times_of(path: str, known: dict[Path, dict[str, tuple[float, float]]]) -> tuple[float, float] | None:
    """One file's commit times, asking git once for each folder."""
    folder = Path(path).parent
    if folder not in known:
        known[folder] = folder_times(folder)
    return known[folder].get(Path(path).name)


def question_starts(text: str) -> list[int]:
    """Where each open question's `[` is, by plan-conveyor's rule (`TAG_RE` in its plans.py): the tag
    opens its own line, after an optional quote, list marker or task box, outside a code fence.
    Anywhere else it is a mention of the syntax."""
    starts: list[int] = []
    fence: str | None = None
    offset = 0
    for line in text.splitlines(keepends=True):
        if opened := FENCE_RE.match(line):
            mark = opened.group(1)
            fence = None if fence == mark else (fence or mark)
        elif fence is None and (match := QUESTION_RE.match(line)):
            starts.append(offset + match.start(1))
        offset += len(line)
    return starts


def open_questions(text: str) -> list[str]:
    """The `[NEEDS CLARIFICATION: ...]` blocks of a plan, each on one line.

    A block can span lines and hold brackets of its own, such as a link or a code span, so its end
    is found by counting brackets, not by the first `]`. One that never closes is ignored."""
    marker = f"[{OPEN_QUESTION}:"
    found: list[str] = []
    for begin in question_starts(text):
        depth = 0
        for end in range(begin, len(text)):
            depth += (text[end] == "[") - (text[end] == "]")
            if depth == 0:
                found.append(" ".join(text[begin + len(marker) : end].split()))
                break
    return found


def plan_questions(path: str) -> list[str]:
    try:
        with Path(path).open("rb") as f:
            return open_questions(f.read(PLAN_BYTES).decode("utf-8", "replace"))
    except OSError:
        return []


def plan_rows(rows: list[Json], limit: int) -> Json:
    """The plans worth showing from plans.py's listing: everything that is moving, then `limit` ideas.

    Unscoped plans belong to no repo, so they are left out. Within a group the most recently
    updated comes first."""
    mine = [r for r in rows if r.get("where") != "unscoped" and r.get("status")]
    mine = [r for r in mine if not r["status"].startswith(DONE)]
    counts: dict[str, int] = {}
    for row in mine:
        group = plan_group(row["status"])
        counts[group] = counts.get(group, 0) + 1
    known: dict[Path, dict[str, tuple[float, float]]] = {}
    updated = {r["path"]: updated_at(r.get("updated") or None, times_of(r["path"], known)) for r in mine}
    by_recent = sorted(mine, key=lambda r: str(updated[r["path"]] or ""), reverse=True)
    ordered = sorted(by_recent, key=lambda r: GROUP_ORDER.get(plan_group(r["status"]), len(GROUP_ORDER)))
    shown: list[Json] = []
    ideas = 0
    for row in ordered:
        if plan_group(row["status"]) == "idea":
            ideas += 1
            if limit and ideas > limit:
                continue
        name = Path(row["path"]).name
        created = PLAN_DATE.match(name)
        questions = plan_questions(row["path"])
        shown.append(
            {
                "path": row["path"],
                "file": name,
                "title": row.get("title") or plan_title(row["path"]),
                "status": row["status"],
                "created": created_at(created.group(1) if created else None, times_of(row["path"], known)),
                "updated": updated[row["path"]],
                "where": row.get("where"),
                "questions": len(questions),
                "open_questions": questions,
            }
        )
    return {"counts": counts, "plans": shown}


def ask_plans_py(*args: str) -> list[Json]:
    """A plan-conveyor listing as rows."""
    if not PLAN_CONVEYOR.is_file():
        raise PlansError("plan-conveyor is not installed")
    command = [sys.executable, str(PLAN_CONVEYOR), *args, "--json"]
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, encoding="utf-8", timeout=30, creationflags=NO_WINDOW, check=False
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise PlansError(str(e)) from e
    try:
        rows = json.loads(done.stdout)
    except ValueError:  # plans.py answers in words when the folder is no repo, or needs a decision
        raise PlansError("no plans for this folder") from None
    if not isinstance(rows, list):
        raise PlansError("no plans for this folder")
    return [r for r in rows if isinstance(r, dict)]


def list_plans(cwd: str) -> list[Json]:
    """Every plan file of the repo `cwd` is in, the finished ones still there included."""
    return ask_plans_py("list", "--all", "--limit", "0", "--scope", "repo", "--path", cwd)


def retired_plan(entry: Json, known: dict[Path, dict[str, tuple[float, float]]]) -> Json:
    """One of `plans.py archive`'s entries, with its title and when it was retired."""
    root, path = Path(entry["root"]), str(entry["path"])
    times = times_of(str(root / path), known)  # the last commit of a deleted file is its deletion
    status = str(entry.get("status") or "")
    return {
        "file": Path(path).name,
        "title": heading(git(root, "show", f"{entry['sha']}^:{path}"), path),
        # A plan can be retired with its status never moved on.
        "status": status.split(maxsplit=1)[0] if status.startswith(DONE) else "retired",
        "finished": clock_time(times[1]) if times else entry.get("deleted"),
    }


def retired_plans(cwd: str) -> list[Json]:
    """The plans this repo retired last, read out of git history and remembered for a minute."""
    cache = CACHE / f"retired-{hashlib.sha256(cwd.encode()).hexdigest()[:12]}.json"
    try:
        kept = json.loads(cache.read_text(encoding="utf-8"))
        if time.time() - kept["at"] < RETIRED_SECONDS:
            return kept["plans"]
    except (OSError, ValueError, KeyError, TypeError):  # fmt: skip
        pass
    try:
        entries = ask_plans_py("archive", "--path", cwd, "--limit", str(FINISHED_SHOWN))
    except PlansError:
        return []
    known: dict[Path, dict[str, tuple[float, float]]] = {}
    # `live` names where a file that left one folder is now: that plan moved, it did not finish.
    gone = [e for e in entries if e.get("sha") and e.get("root") and e.get("path") and not e.get("live")]
    plans = [retired_plan(e, known) for e in gone]
    try:
        CACHE.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"at": time.time(), "plans": plans}), encoding="utf-8")
    except OSError:
        pass
    return plans


def finished_plans(rows: list[Json], retired: list[Json]) -> list[Json]:
    """The plans finished last: those marked done and still there, and those already retired."""
    known: dict[Path, dict[str, tuple[float, float]]] = {}
    present = [
        {
            "file": Path(r["path"]).name,
            "title": r.get("title") or plan_title(r["path"]),
            "status": r["status"].split()[0],
            "finished": updated_at(r.get("updated") or None, times_of(r["path"], known)),
        }
        for r in rows
        if r.get("where") != "unscoped" and str(r.get("status") or "").startswith(DONE)
    ]
    newest = sorted([*present, *retired], key=lambda p: str(p["finished"] or ""), reverse=True)
    return newest[:FINISHED_SHOWN]


# --- command line ---------------------------------------------------------------------------


def cmd_plans(args: argparse.Namespace) -> int:
    try:
        rows = list_plans(args.cwd)
        finished = finished_plans(rows, retired_plans(args.cwd))
        print(json.dumps({"cwd": args.cwd, **plan_rows(rows, args.limit), "finished": finished}))
    except PlansError as e:
        print(json.dumps({"error": str(e)}))
        return 1
    return 0


def cmd_installed(_args: argparse.Namespace) -> int:
    """Which of the skills the panel draws from are on this machine."""
    print(json.dumps({"plans": PLAN_CONVEYOR.is_file()}))
    return 0


def cmd_session(args: argparse.Namespace) -> int:
    transcript: Path | None = None
    status = None
    if args.pid:
        hs = herdr_sessions()
        record = session_for_pid(args.pid, hs.running_claude_sessions(), hs.parent_pids(), hs.descends_from)
        if record is None:
            print(json.dumps({"error": "no running Claude Code session under that process"}))
            return 1
        transcript, status = transcript_of(record["sessionId"]), record.get("status")
    elif args.id:
        transcript = transcript_of(args.id)
    elif args.transcript:
        transcript = Path(args.transcript)
    if transcript is None or not transcript.is_file():
        print(json.dumps({"error": "transcript not found"}))
        return 1
    state = load(transcript)
    head = {"session": transcript.stem, "status": status, "stamp": stamp_of(state, transcript.stem, args.limit)}
    # Outside the stamp: git, the clock and the limits move while the transcript stands still.
    head["facts"] = facts(state, transcript)
    body = {"unchanged": True} if args.known == head["stamp"] else present(state, args.limit)
    print(json.dumps({**head, **body}))
    return 0


def cmd_call(args: argparse.Namespace) -> int:
    transcript = transcript_of(args.id)
    if transcript is None:
        print(json.dumps({"error": "transcript not found"}))
        return 1
    print(json.dumps({"calls": call_details(transcript, args.call, args.full)}))
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    running = {r["sessionId"] for r in herdr_sessions().running_claude_sessions()}
    print(json.dumps({"cwd": args.cwd, "sessions": history(args.cwd, args.limit, running)}))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    session = commands.add_parser("session", help="the prompt timeline of one session")
    which = session.add_mutually_exclusive_group(required=True)
    which.add_argument("--pid", type=int, help="the pid of a Herdr terminal's shell")
    which.add_argument("--id", help="a session id")
    which.add_argument("--transcript", help="a transcript file")
    session.add_argument("--limit", type=int, default=50, help="newest prompts to show, 0 for all (default 50)")
    session.add_argument("--known", help="the stamp of the answer the caller already has")
    session.set_defaults(run=cmd_session)
    one = commands.add_parser("call", help="tool calls in full")
    one.add_argument("--id", required=True, help="a session id")
    one.add_argument("--call", required=True, action="append", help="a tool use id; repeatable")
    one.add_argument("--full", action="store_true", help="much more of a long output")
    one.set_defaults(run=cmd_call)
    past = commands.add_parser("history", help="the sessions kept for a folder")
    past.add_argument("--cwd", required=True)
    past.add_argument("--limit", type=int, default=30, help="newest sessions to show, 0 for all (default 30)")
    past.set_defaults(run=cmd_history)
    commands.add_parser("installed", help="which skills the panel can draw from").set_defaults(run=cmd_installed)
    plans = commands.add_parser("plans", help="the open plans of the repo a folder is in")
    plans.add_argument("--cwd", required=True)
    plans.add_argument("--limit", type=int, default=8, help="ideas to show besides plans that are moving; 0 for all")
    plans.set_defaults(run=cmd_plans)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
