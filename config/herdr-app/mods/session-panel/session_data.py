"""What a Claude Code session did, prompt by prompt, for the session panel to draw.

The panel mod only draws. This reads Claude Code's own files and prints compact JSON:

  session   the prompt timeline of one session: for each prompt its time, how long the work took,
            the tokens it used, the files it changed with lines added and removed, the commands it
            ran, the subagents it started and the start of the final reply. Newest prompt first.
            Tokens are what the API reported for each model call, counted once per message: input
            that was not cached, cache writes, cache reads and output. A subagent's own transcript
            is counted into the prompt that started it. Calls Claude Code does not record, such as
            the one that writes a compaction summary, are not in the numbers.
  history   the sessions Claude Code has kept for one folder, newest first, with title, first
            and last prompt, and whether one is running now.
  plans     the open plans of the repo a folder is in, from the repo and the plans store: what is
            in progress, planned or blocked first, then the most recently updated ideas, each with
            its title, status, the date it was created (from its file name) and last updated.
            Asked of plan-conveyor's plans.py, so that skill has to be installed.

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
  python session_data.py history --cwd <folder> [--limit N]
  python session_data.py plans --cwd <folder> [--limit N]
"""

import sys

if sys.version_info < (3, 11):  # noqa: UP036 -- runs on whatever python3 it meets, so it checks
    sys.exit("session_data.py needs Python 3.11 or newer")

import argparse
import difflib
import importlib.util
import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

Json = dict[str, Any]

HOME = Path.home()
CACHE = Path(os.environ.get("XDG_CACHE_HOME") or HOME / ".cache") / "herdr-session-panel"
CLAUDE_PROJECTS = HOME / ".claude" / "projects"
PLAN_CONVEYOR = HOME / ".agents" / "skills" / "plan-conveyor" / "scripts" / "plans.py"
# Run from the Herdr mod, a child console program would otherwise flash a window on Windows.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CACHE_VERSION = 3
# Our name for each token count, and Claude Code's.
TOKENS = {
    "in": "input_tokens",
    "write": "cache_creation_input_tokens",
    "read": "cache_read_input_tokens",
    "out": "output_tokens",
}
PROMPT_CHARS = 200
COMMAND_CHARS = 200
REPLY_CHARS = 400
# Lines compared exactly when counting an edit's changed lines; a larger edit is counted by size.
DIFF_LINES = 2000
# Bytes read from each end of a transcript to describe it in `history`.
SAMPLE_BYTES = 64 * 1024

EDIT_TOOLS = {"Edit", "MultiEdit", "Write", "NotebookEdit"}
SHELL_TOOLS = {"Bash", "PowerShell"}
SUBAGENT_TOOLS = {"Agent", "Task"}
# Text Claude Code puts in a user record that the user did not type.
NOT_A_PROMPT = ("<local-command", "<system-reminder", "<task-notification", "<bash-", "Caveat:", "[Request interrupted")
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
    return dict.fromkeys(TOKENS, 0)


def add_tokens(into: Json, more: Json) -> Json:
    for name in TOKENS:
        into[name] += more[name]
    return into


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


def new_turn(text: str, stamp: float | None, key: Any) -> Json:
    return {
        "id": key,
        "start": stamp,
        "end": stamp,
        "prompt": first_line(text, PROMPT_CHARS),
        "files": [],
        "commands": [],
        "subagents": [],
        "reply": "",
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
            turns.append(new_turn(start[0], start[1], record.get("promptId") or record.get("uuid")))
        elif turns and record.get("isSidechain"):
            count_usage(state["counted"], turns[-1]["agent_tokens"], record)
        elif turns:
            stamp, kind = epoch(record.get("timestamp")), record.get("type")
            if stamp is not None and kind in ("assistant", "user"):
                turns[-1]["end"] = stamp
            if kind == "assistant":
                count_usage(state["counted"], turns[-1]["tokens"], record)
                add_assistant(state, turns[-1], record)
            elif kind == "user":
                mark_failures(state, record)


def add_assistant(state: Json, turn: Json, record: Json) -> None:
    content = (record.get("message") or {}).get("content")
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        if block.get("type") == "text" and str(block.get("text", "")).strip():
            turn["reply"] = first_line(str(block["text"]), REPLY_CHARS)
        if block.get("type") != "tool_use":
            continue
        tool, args = str(block.get("name")), block.get("input") or {}
        if tool in EDIT_TOOLS and (change := file_change(tool, args)):
            path, added, removed = change
            turn["files"].append({"path": path, "tool": tool, "added": added, "removed": removed, "failed": False})
            state["tool_index"][str(block.get("id"))] = [len(state["turns"]) - 1, len(turn["files"]) - 1]
        elif tool in SHELL_TOOLS and args.get("command"):
            turn["commands"].append({"tool": tool, "text": first_line(str(args["command"]), COMMAND_CHARS)})
        elif tool in SUBAGENT_TOOLS:
            turn["subagents"].append(first_line(str(args.get("description") or args.get("subagent_type") or tool), 80))
            state["agent_calls"][str(block.get("id"))] = len(state["turns"]) - 1


def mark_failures(state: Json, record: Json) -> None:
    """A tool result that is an error means the edit it answers did not happen."""
    content = (record.get("message") or {}).get("content")
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get("type") == "tool_result" and block.get("is_error"):
            where = state["tool_index"].pop(str(block.get("tool_use_id")), None)
            if where:
                state["turns"][where[0]]["files"][where[1]]["failed"] = True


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


def agent_call(transcript: Path) -> str | None:
    """The tool use that started a subagent, from the file Claude Code writes beside its transcript."""
    try:
        meta = json.loads(transcript.with_suffix(".meta.json").read_text(encoding="utf-8"))
        return str(meta["toolUseId"])
    except (OSError, ValueError, KeyError, TypeError):  # fmt: skip
        return None


def read_agents(state: Json, transcript: Path) -> bool:
    """Count what the session's subagents have used since the last run. True when one had more."""
    folder = transcript.with_suffix("") / "subagents"
    grew = False
    for path in folder.rglob("*.jsonl"):
        name = path.relative_to(folder).as_posix()
        seen = state["agents"].setdefault(name, {"offset": 0, "tokens": no_tokens(), "start": None, "call": None})
        seen["call"] = seen["call"] or agent_call(path)
        lines, offset = read_appended(path, seen["offset"])
        grew = grew or offset != seen["offset"]
        seen["offset"] = offset
        for record in filter(None, map(parse, lines)):
            if seen["start"] is None:
                seen["start"] = epoch(record.get("timestamp"))
            if record.get("type") == "assistant":
                count_usage(state["counted"], seen["tokens"], record)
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
    """The path relative to the session's folder when it is inside it, with forward slashes."""
    try:
        return Path(path).relative_to(str(folder)).as_posix()
    except ValueError:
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


def present(state: Json, limit: int) -> Json:
    """The turns newest first, each file listed once with its lines summed."""
    turns: list[Json] = []
    tokens, total = token_counts(state)
    shown = list(zip(state["turns"], tokens, strict=True))
    for turn, (used, by_agents) in reversed(shown[-limit:] if limit else shown):
        merged: dict[str, Json] = {}
        for change in turn["files"]:
            if change["failed"]:
                continue
            entry = merged.setdefault(change["path"], {"added": 0, "removed": 0})
            entry["added"] += change["added"]
            entry["removed"] += change["removed"]
        start, end = turn["start"], turn["end"]
        turns.append(
            {
                "id": turn["id"],
                "start": start,
                "seconds": round(end - start, 1) if start is not None and end is not None else None,
                "prompt": turn["prompt"],
                "files": [{"path": shorten(p, state["cwd"]), **counts} for p, counts in merged.items()],
                "commands": turn["commands"],
                "subagents": turn["subagents"],
                "reply": turn["reply"],
                "tokens": used,
                "agent_tokens": by_agents,
            }
        )
    return {
        "cwd": state["cwd"],
        "title": best_title(state["titles"]),
        "prompts": len(state["turns"]),
        "tokens": total,
        "turns": turns,
    }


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


def plan_title(path: str) -> str:
    """The plan's first heading, or its file name without the date when it has none."""
    try:
        with Path(path).open("rb") as f:
            head = f.read(4096).decode("utf-8", "replace")
    except OSError:
        head = ""
    for line in head.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return PLAN_DATE.sub("", Path(path).stem).replace("-", " ")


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
    counts: dict[str, int] = {}
    for row in mine:
        group = plan_group(row["status"])
        counts[group] = counts.get(group, 0) + 1
    by_recent = sorted(mine, key=lambda r: str(r.get("updated") or ""), reverse=True)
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
                "created": created.group(1) if created else None,
                "updated": row.get("updated"),
                "where": row.get("where"),
                "questions": len(questions),
                "open_questions": questions,
            }
        )
    return {"counts": counts, "plans": shown}


def list_plans(cwd: str) -> list[Json]:
    """Every open plan of the repo `cwd` is in, as plan-conveyor's plans.py lists them."""
    if not PLAN_CONVEYOR.is_file():
        raise PlansError("plan-conveyor is not installed")
    command = [sys.executable, str(PLAN_CONVEYOR), "list", "--json", "--limit", "0", "--scope", "repo", "--path", cwd]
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


# --- command line ---------------------------------------------------------------------------


def cmd_plans(args: argparse.Namespace) -> int:
    try:
        print(json.dumps({"cwd": args.cwd, **plan_rows(list_plans(args.cwd), args.limit)}))
    except PlansError as e:
        print(json.dumps({"error": str(e)}))
        return 1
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
    print(json.dumps({"session": transcript.stem, "status": status, **present(load(transcript), args.limit)}))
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
    session.set_defaults(run=cmd_session)
    past = commands.add_parser("history", help="the sessions kept for a folder")
    past.add_argument("--cwd", required=True)
    past.add_argument("--limit", type=int, default=30, help="newest sessions to show, 0 for all (default 30)")
    past.set_defaults(run=cmd_history)
    plans = commands.add_parser("plans", help="the open plans of the repo a folder is in")
    plans.add_argument("--cwd", required=True)
    plans.add_argument("--limit", type=int, default=8, help="ideas to show besides plans that are moving; 0 for all")
    plans.set_defaults(run=cmd_plans)
    args = parser.parse_args(argv)
    return args.run(args)


if __name__ == "__main__":
    sys.exit(main())
