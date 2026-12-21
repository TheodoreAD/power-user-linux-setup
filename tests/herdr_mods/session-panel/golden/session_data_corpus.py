"""Invented inputs for the golden files of `session_data.py` (`generate_session_data.py`).

Everything here is made up: no prompt, path, session, plan or command comes from a real machine. A
record is shaped like Claude Code's own transcript records (one JSON object per line), so the
parser meets every shape it was written for, plus the shapes it must skip.

The timestamps all carry `Z` and at most milliseconds: the Python reads a timestamp without an
offset in this machine's zone, which no golden file can hold, and the JavaScript has no zone to
guess.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any]
# Structural: the records are JSON shaped like Claude Code's.

import json
import random
from datetime import UTC, datetime, timedelta
from typing import Any

Json = dict[str, Any]

BASE = datetime(2026, 12, 19, 10, 0, 0, tzinfo=UTC)
HOME = "/home/tester"
CWD = "/home/tester/work/app"


def stamp(seconds: float = 0.0) -> str:
    """An ISO time `seconds` after the base time, to the millisecond, in UTC."""
    moment = BASE + timedelta(milliseconds=round(seconds * 1000))
    return f"{moment:%Y-%m-%dT%H:%M:%S}.{moment.microsecond // 1000:03d}Z"


def line(record: Any) -> str:
    return json.dumps(record, ensure_ascii=False)


# --- records ---------------------------------------------------------------------------------


def prompt(text: Any, at: float, uuid: str | None = None, **more: Any) -> Json:
    record: Json = {"type": "user", "timestamp": stamp(at), "message": {"role": "user", "content": text}}
    if uuid:
        record["uuid"] = uuid
    return record | more


def text_block(text: str) -> Json:
    return {"type": "text", "text": text}


def use(name: str, call_id: str, **args: Any) -> Json:
    return {"type": "tool_use", "id": call_id, "name": name, "input": args}


def assistant(
    at: float,
    *blocks: Any,
    msg: str | None = None,
    model: str | None = "claude-sonnet-5-5",
    usage: Any = None,
    stop: str | None = None,
    **more: Any,
) -> Json:
    message: Json = {"role": "assistant", "content": list(blocks)}
    if msg:
        message["id"] = msg
    if model:
        message["model"] = model
    if usage is not None:
        message["usage"] = usage
    if stop:
        message["stop_reason"] = stop
    return {"type": "assistant", "timestamp": stamp(at), "message": message} | more


def result(at: float, *results: tuple[str, Any, bool], **more: Any) -> Json:
    blocks = [
        {"type": "tool_result", "tool_use_id": call_id, "content": content} | ({"is_error": True} if failed else {})
        for call_id, content, failed in results
    ]
    return {"type": "user", "timestamp": stamp(at), "message": {"role": "user", "content": blocks}} | more


def queued(text: Any, at: float, *, origin: Any = None, mode: str = "prompt", inner: float | None = None) -> Json:
    attachment: Json = {"type": "queued_command", "commandMode": mode, "prompt": text}
    if origin is not None:
        attachment["origin"] = origin
    if inner is not None:
        attachment["timestamp"] = stamp(inner)
    return {"type": "attachment", "timestamp": stamp(at), "attachment": attachment}


def usage(
    fresh: int = 0, write: int = 0, read: int = 0, out: int = 0, *, hour: int | None = None, five: int | None = None
) -> Json:
    found: Json = {
        "input_tokens": fresh,
        "cache_creation_input_tokens": write,
        "cache_read_input_tokens": read,
        "output_tokens": out,
    }
    if hour is not None or five is not None:
        found["cache_creation"] = {"ephemeral_1h_input_tokens": hour or 0, "ephemeral_5m_input_tokens": five or 0}
    return found


# --- transcripts ----------------------------------------------------------------------------

LONG_PROMPT = "Please look at the build. " + "It is slow and I do not know why. " * 40
LONG_REPLY = "Here is what I found. " + "The cache is cold on every run. " * 90
UNICODE_PROMPT = "Fix the caf\u00e9 menu \U0001f600 and the na\u00efve parser\u2028then run the tests"


def simple() -> list[Json]:
    return [
        {"type": "summary", "cwd": CWD, "timestamp": stamp(0)},
        prompt("Add a retry to the fetcher", 1, "u1"),
        assistant(2, text_block("Done: it retries three times."), msg="m1", usage=usage(10, 0, 500, 20)),
    ]


def tools() -> list[Json]:
    """One prompt, then every kind of tool call the parser labels, each answered."""
    return [
        prompt("Tidy the repo", 1, "u1", cwd=CWD),
        assistant(
            2,
            use("Bash", "t-bash", command="# build\nmake build\necho done", description="Build it"),
            use("PowerShell", "t-ps", command="Set-Location C:\\proj; git status", description=""),
            use("Monitor", "t-mon", command="tail -f log.txt"),
            msg="m1",
            usage=usage(5, 100, 2000, 50),
        ),
        result(3, ("t-bash", "built", False), ("t-ps", "On branch main", False), ("t-mon", "", True)),
        assistant(
            4,
            use("Edit", "t-edit", file_path=f"{CWD}/src/app.py", old_string="a\nb\nc", new_string="a\nB\nc\nd"),
            use(
                "MultiEdit",
                "t-multi",
                file_path=f"{CWD}/src/util.py",
                edits=[{"old_string": "x", "new_string": "y"}, {"old_string": "1\n2", "new_string": "1"}],
            ),
            use("Write", "t-write", file_path=f"{CWD}/NEW.md", content="# New\n\nbody\n"),
            use("NotebookEdit", "t-nb", notebook_path=f"{CWD}/n.ipynb", new_source="print(1)\nprint(2)"),
            msg="m2",
            usage=usage(1, 0, 3000, 80),
        ),
        result(5, ("t-edit", "ok", False), ("t-multi", "ok", False), ("t-write", "boom", True), ("t-nb", "ok", False)),
        assistant(
            6,
            use("Read", "t-read", file_path=f"{HOME}/notes/todo.md"),
            use("NotebookRead", "t-nbr", notebook_path=f"{CWD}/n.ipynb"),
            use("LSP", "t-lsp", filePath=f"{CWD}/src/app.py", operation="hover"),
            use("Grep", "t-grep", pattern="def \\w+_retry\\b", path=f"{CWD}/src"),
            use("Grep", "t-grep2", pattern="TODO"),
            use("Glob", "t-glob", pattern="**/*.py", path=CWD),
            use("WebFetch", "t-fetch", url="https://example.invalid/docs", prompt="summarise"),
            use("WebSearch", "t-search", query="python retry backoff"),
            msg="m3",
            usage=usage(1, 0, 3500, 90),
        ),
        result(
            7, *[(f"t-{n}", "fine", False) for n in ("read", "nbr", "lsp", "grep", "grep2", "glob", "fetch", "search")]
        ),
        assistant(
            8,
            use(
                "Agent",
                "t-agent",
                description="Find callers",
                prompt="Find every caller of fetch()",
                subagent_type="Explore",
            ),
            use("Task", "t-task", subagent_type="general-purpose"),
            use("Workflow", "t-flow", description=""),
            use("AskUserQuestion", "t-ask", questions=[{"question": "Which one?"}, {"question": "Sure?"}, "junk"]),
            use("mcp__tracker__search_issues", "t-mcp", query="flaky", description="look"),
            use("Skill", "t-skill", skill="plan-conveyor"),
            use("Mystery", "t-other"),
            msg="m4",
            usage=usage(1, 0, 4000, 100),
        ),
        result(9, ("t-agent", "launched", False), ("t-task", "x", False), ("t-ask", "answered", False)),
        assistant(10, text_block("All of it ran."), msg="m5", usage=usage(2, 0, 4200, 30), stop="end_turn"),
    ]


def queued_prompts() -> list[Json]:
    return [
        prompt("Start the refactor", 1, "u1"),
        assistant(2, use("Bash", "b1", command="ls"), msg="m1"),
        queued("Also rename the module", 3, origin={"kind": "human"}, inner=2.5),
        queued("sent by a hook", 4, origin={"kind": "hook"}),
        queued("not a prompt", 5, mode="bash"),
        queued("   ", 6),
        queued(None, 7),
        queued("and the docs", 8),
        queued(12, 9),
        {"type": "attachment", "timestamp": stamp(10), "attachment": "oops"},
        {"type": "attachment", "timestamp": stamp(11), "attachment": {"type": "other"}},
        result(12, ("b1", "a b c", False)),
        assistant(13, text_block("Renamed."), msg="m2"),
    ]


def user_shapes() -> list[Json]:
    """User records of every kind that is, or is not, a prompt."""
    return [
        prompt("first", 1, "u1"),
        prompt("<local-command-stdout>x</local-command-stdout>", 2, "u2"),
        prompt("<system-reminder>be careful</system-reminder>", 3, "u3"),
        prompt("<task-notification>done</task-notification>", 4, "u4"),
        prompt("<bash-input>ls</bash-input>", 5, "u5"),
        prompt("Caveat: messages below were generated", 6, "u6"),
        prompt("[Request interrupted by user]", 7, "u7"),
        prompt("   ", 8, "u8"),
        prompt("", 9, "u9"),
        prompt("with <pasted_content id=3>pasted words</pasted_content> inside", 10, "u10"),
        prompt("/clear", 11, "u11"),
        prompt("<command-name>/model</command-name><command-args>opus</command-args>", 12, "u12"),
        prompt("<command-name>/review</command-name>\n<command-args>  the diff  </command-args>", 13, "u13"),
        prompt("<command-name>/compact-it</command-name>", 14, "u14"),
        prompt("<command-name>  /status </command-name>", 15, "u15"),
        prompt([text_block("part one"), text_block("part two"), {"type": "image", "source": {}}], 16, "u16"),
        prompt([{"type": "tool_result", "tool_use_id": "x", "content": "y"}, text_block("hidden")], 17, "u17"),
        prompt(["not a dict", text_block("kept")], 18, "u18"),
        prompt([{"type": "text"}, {"type": "text", "text": 5}], 19, "u19"),
        prompt(42, 20, "u20"),
        prompt(None, 21, "u21"),
        prompt("sidechain words", 22, "u22", isSidechain=True),
        prompt("meta words", 23, "u23", isMeta=True),
        prompt("summary words", 24, "u24", isCompactSummary=True),
        prompt("transcript-only words", 25, "u25", isVisibleInTranscriptOnly=True),
        {"type": "user", "timestamp": stamp(26), "message": None},
        {"type": "user", "timestamp": stamp(28)},
        {"type": "user", "timestamp": "yesterday", "message": {"content": "no real time"}, "promptId": "p-28"},
        {"type": "user", "message": {"content": "no time at all"}},
        {"type": "assistant", "timestamp": stamp(30), "message": {"content": "not a list"}},
        {"type": "system", "subtype": "away_summary", "content": "recap", "timestamp": stamp(31)},
    ]


def models() -> list[Json]:
    """One call on each model the price table knows, and a few it does not."""
    names = [
        "claude-fable-5-2-20261101",
        "claude-fable-5-1",
        "claude-fable-5",
        "claude-mythos-5-2",
        "claude-mythos-5",
        "claude-opus-5-5",
        "claude-opus-5",
        "claude-opus-4-1-20250805",
        "claude-sonnet-5-5",
        "claude-sonnet-5",
        "claude-sonnet-4-5",
        "claude-haiku-5-5",
        "claude-haiku-4-5",
        "claude-weird-9",
        "claude-opus-9",
        "mythos-preview",
        "",
    ]
    records = [prompt("compare the models", 1, "u1")]
    for n, name in enumerate(names):
        records.append(
            assistant(
                2 + n,
                text_block(f"reply {n}"),
                msg=f"m{n}",
                model=name or None,
                usage=usage(1000 * (n + 1), 200 * n, 5000 * n, 100 * (n + 1)),
            )
        )
    records.append(
        assistant(30, text_block("big"), msg="mh", model="claude-haiku-5-5", usage=usage(90_000, 20_000, 0, 10))
    )
    records.append(assistant(31, text_block("hour"), msg="m1h", usage=usage(10, 1000, 0, 5, hour=600, five=400)))
    records.append(assistant(32, text_block("all hour"), msg="m1h2", usage=usage(10, 1000, 0, 5, hour=1000)))
    records.append(assistant(33, text_block("again"), msg="m1h2", usage=usage(10, 1000, 0, 5, hour=1000)))
    return records


def repeated_usage() -> list[Json]:
    """One model call written once per block: its usage is counted once."""
    shared = usage(100, 0, 1000, 40)
    return [
        prompt("go", 1, "u1"),
        assistant(2, use("Bash", "a", command="ls"), msg="m1", usage=shared),
        assistant(2.1, use("Bash", "b", command="pwd"), msg="m1", usage=shared),
        assistant(2.2, text_block("done"), msg="m1", usage=shared),
        assistant(3, text_block("again"), msg="m2", usage=usage(1, 2, 3, 4)),
        assistant(4, text_block("no id"), usage=usage(7, 7, 7, 7)),
        assistant(5, text_block("null usage"), msg="m3", usage={"input_tokens": None, "output_tokens": None}),
        assistant(6, text_block("list usage"), msg="m4", usage=[1, 2]),
        assistant(7, text_block("float usage"), msg="m5", usage={"input_tokens": 2.5, "output_tokens": True}),
        assistant(8, text_block("no model"), msg="m6", model=None, usage=usage(1, 1, 1, 1), effort="high"),
    ]


def sidechains() -> list[Json]:
    return [
        assistant(0.5, text_block("before any prompt"), msg="x0", usage=usage(1, 1, 1, 1)),
        prompt("delegate it", 1, "u1"),
        assistant(2, use("Agent", "ag1", description="Go"), msg="m1", usage=usage(10, 0, 100, 5)),
        assistant(3, text_block("inner words"), msg="s1", usage=usage(50, 0, 500, 25), isSidechain=True),
        assistant(3.1, text_block("inner again"), msg="s1", usage=usage(50, 0, 500, 25), isSidechain=True),
        prompt("a sidechain prompt", 3.5, "s-u", isSidechain=True),
        result(4, ("ag1", "done", False)),
        prompt("next", 5, "u2"),
        assistant(6, text_block("ok"), msg="m2", usage=usage(1, 1, 1, 1)),
        assistant(7, text_block("late inner"), msg="s2", usage=usage(9, 9, 9, 9), isSidechain=True),
    ]


def titles() -> list[Json]:
    return [
        {"type": "ai-title", "aiTitle": "First guess"},
        prompt("hello", 1, "u1"),
        {"type": "agent-name", "agentName": "Reviewer"},
        {"type": "custom-title", "customTitle": "My own name"},
        {"type": "ai-title", "aiTitle": "Second guess"},
        {"type": "custom-title", "customTitle": 5},
        {"type": "agent-name", "agentName": None},
        {"type": "last-prompt", "lastPrompt": "hello"},
        {"type": "unknown-record", "value": 1},
    ]


def cwd_changes() -> list[Json]:
    return [
        prompt("one", 1, "u1", cwd="/home/tester/work/a"),
        assistant(2, text_block("ok"), msg="m1", cwd="/home/tester/work/b"),
        prompt("two", 3, "u2", cwd=""),
        assistant(4, text_block("fine"), msg="m2", cwd=None),
        prompt("three", 5, "u3", cwd="C:\\Users\\tester\\proj"),
    ]


def replies() -> list[Json]:
    """Many replies in one turn, long ones, and a long prompt."""
    records: list[Json] = [prompt(LONG_PROMPT, 1, "u1"), prompt(UNICODE_PROMPT, 2, "u2")]
    records += [assistant(3 + n, text_block(f"step {n}: " + "word " * (n * 20)), msg=f"r{n}") for n in range(25)]
    records += [
        assistant(40, text_block(LONG_REPLY), msg="rl"),
        assistant(41, text_block("   "), msg="rb"),
        assistant(42, {"type": "text", "text": 7}, {"type": "thinking", "thinking": "hm"}, msg="rt"),
        assistant(43, "not a block", None, text_block("final \U0001f600 words"), msg="rf"),
    ]
    return records


def results_and_errors() -> list[Json]:
    return [
        prompt("run things", 1, "u1"),
        assistant(2, use("Bash", "ok1", command="true"), use("Bash", "bad1", command="false"), msg="m1"),
        result(3, ("ok1", "", False), ("bad1", "exit 1", True), ("unknown-id", "stray", False)),
        result(3.5, ("ok1", "again", True)),
        assistant(4, use("Edit", "e1", file_path="/w/a.py", old_string="1", new_string="2"), msg="m2"),
        assistant(4.5, use("Edit", "e2", file_path="/w/a.py", old_string="2", new_string="3\n4"), msg="m3"),
        assistant(4.6, use("Edit", "e3", file_path="/w/b.py", old_string="x", new_string="y"), msg="m4"),
        result(5, ("e1", "ok", False), ("e2", "ok", False), ("e3", "nope", True)),
        {
            "type": "user",
            "timestamp": stamp(6),
            "message": {"content": [{"type": "tool_result", "tool_use_id": 5}, "x"]},
        },
        {"type": "user", "timestamp": stamp(7), "message": {"content": [{"type": "tool_result"}]}},
        assistant(8, {"type": "tool_use", "name": "Bash", "id": "ok1", "input": None}, msg="m5"),
        assistant(9, {"type": "tool_use", "id": 7, "input": {"command": "pwd"}}, msg="m6"),
        assistant(10, use("Bash", "dup", command="a"), use("Bash", "dup", command="b"), msg="m7"),
        result(11, ("dup", "once", False)),
        result(12, ("dup", "twice", False)),
    ]


def compaction() -> list[Json]:
    return [
        prompt("work a lot", 1, "u1"),
        assistant(2, text_block("working"), msg="m1", usage=usage(1, 1, 1, 1)),
        {"type": "system", "subtype": "compact_boundary", "timestamp": stamp(3), "content": "Conversation compacted"},
        prompt("This session is being continued from a previous conversation...", 4, "u2", isCompactSummary=True),
        {"type": "system", "subtype": "away_summary", "content": "You were away", "timestamp": stamp(5)},
        prompt("keep going", 6, "u3"),
        assistant(7, text_block("continuing"), msg="m2", usage=usage(2, 2, 2, 2)),
        prompt("[Request interrupted by user for tool use]", 8, "u4"),
        assistant(9, text_block("sorry"), msg="m3"),
    ]


def promptid_keys() -> list[Json]:
    """Turn keys: the uuid, else the promptId, else the index."""
    return [
        prompt("a", 1, "u-a"),
        prompt("b", 2, None, promptId="p-b"),
        prompt("c", 3),
        prompt("d", 4, "u-d", promptId="p-d"),
        prompt("e", 5, ""),
    ]


def before_prompt() -> list[Json]:
    return [
        assistant(1, use("Bash", "pre", command="ls"), msg="m0", usage=usage(1, 1, 1, 1)),
        result(2, ("pre", "x", False)),
        {"type": "ai-title", "aiTitle": "Early"},
        {"type": "user", "cwd": CWD, "message": {"content": "<system-reminder>x</system-reminder>"}},
        prompt("finally", 3, "u1"),
    ]


def times() -> list[Json]:
    return [
        prompt("t", 1, "u1"),
        assistant(5, text_block("five"), msg="m1"),
        {"type": "assistant", "timestamp": "garbage", "message": {"content": [text_block("bad time")], "id": "m2"}},
        {"type": "progress", "timestamp": stamp(9)},
        {"type": "user", "timestamp": stamp(7), "message": {"content": [{"type": "text", "text": "x"}]}},
        {"type": "assistant", "message": {"content": [text_block("no time")], "id": "m3"}},
        assistant(20, text_block("late"), msg="m4"),
    ]


TRANSCRIPTS: dict[str, list[Json]] = {
    "simple": simple(),
    "tools": tools(),
    "queued": queued_prompts(),
    "user-shapes": user_shapes(),
    "models": models(),
    "repeated-usage": repeated_usage(),
    "sidechains": sidechains(),
    "titles": titles(),
    "cwd-changes": cwd_changes(),
    "replies": replies(),
    "results": results_and_errors(),
    "compaction": compaction(),
    "promptid-keys": promptid_keys(),
    "before-prompt": before_prompt(),
    "times": times(),
}

GARBAGE = [
    "",
    "   ",
    "not json at all",
    "{",
    '{"type": "user", "mess',
    "[1, 2, 3]",
    '"just a string"',
    "42",
    "null",
    "true",
    '{"type": "user", "timestamp": "2026-12-19T10:00:00.000Z", "message": {"content": "after the damage"}}',
    "\ufeff",
]


def damaged() -> list[str]:
    """A transcript with damaged lines between good ones."""
    good = [line(r) for r in simple()]
    return [good[0], GARBAGE[2], good[1], GARBAGE[0], GARBAGE[5], GARBAGE[6], good[2], GARBAGE[3], GARBAGE[10]]


def lines_of(name: str) -> list[str]:
    return [line(record) for record in TRANSCRIPTS[name]]


# --- random transcripts ----------------------------------------------------------------------

MODEL_POOL = ["claude-sonnet-5-5", "claude-opus-5", "claude-haiku-5-5", "claude-fable-5", "claude-x-1"]
TOOL_POOL = [
    ("Bash", {"command": "echo hi"}),
    ("Bash", {"command": "# note\nls -la | head"}),
    ("PowerShell", {"command": "Get-ChildItem | Select-Object -First 3"}),
    ("Edit", {"file_path": "/home/tester/work/app/a.py", "old_string": "a\nb", "new_string": "a\nc\nd"}),
    ("Edit", {"file_path": "/elsewhere/b.py", "old_string": "x", "new_string": "x\ny"}),
    ("Write", {"file_path": "/home/tester/work/app/n.txt", "content": "1\n2\n3"}),
    ("Read", {"file_path": "/home/tester/work/app/a.py"}),
    ("Grep", {"pattern": "foo|bar", "path": "/home/tester/work/app"}),
    ("Glob", {"pattern": "*.md"}),
    ("WebFetch", {"url": "https://example.invalid/a"}),
    ("Agent", {"description": "sub work", "prompt": "do it"}),
    ("mcp__x__y", {"query": "q"}),
]


class Run:
    """Where a random transcript has got to."""

    def __init__(self, rng: random.Random) -> None:
        self.rng = rng
        self.clock = 1.0
        self.calls = 0
        self.open: list[str] = []
        self.out: list[str] = []

    def tick(self, most: float) -> None:
        self.clock += self.rng.random() * most

    def blocks(self) -> list[Json]:
        blocks: list[Json] = []
        if self.rng.random() < 0.7:
            for _ in range(self.rng.randrange(1, 4)):
                name, args = self.rng.choice(TOOL_POOL)
                self.calls += 1
                self.open.append(f"c{self.calls}")
                blocks.append(use(name, f"c{self.calls}", **args))
        if self.rng.random() < 0.6:
            blocks.append(text_block(self.rng.choice(["ok", "done " * 5, "Looking.", "final answer"])))
        return blocks

    def answer(self) -> None:
        if self.open and self.rng.random() < 0.8:
            self.clock += 0.5
            answered = [(c, "out", self.rng.random() < 0.2) for c in self.open[: self.rng.randrange(1, 4)]]
            self.open = [c for c in self.open if c not in {a[0] for a in answered}]
            self.out.append(line(result(self.clock, *answered)))

    def noise(self) -> None:
        if self.rng.random() < 0.08:
            kind = self.rng.choice(["ai-title", "custom-title", "agent-name"])
            self.out.append(line({"type": kind, "aiTitle": "T", "customTitle": "C", "agentName": "A"}))
        if self.rng.random() < 0.05:
            self.out.append(self.rng.choice(GARBAGE))

    def step(self, t: int) -> None:
        rng = self.rng
        self.tick(4)
        record = assistant(
            self.clock,
            *self.blocks(),
            msg=f"m{self.calls}-{t}-{rng.randrange(4)}",
            model=rng.choice(MODEL_POOL),
            usage=usage(rng.randrange(500), rng.randrange(300), rng.randrange(4000), rng.randrange(200)),
            stop=rng.choice([None, "end_turn", "tool_use"]),
        )
        if rng.random() < 0.15:
            record["isSidechain"] = True
        self.out.append(line(record))
        self.answer()
        self.noise()

    def turn(self, t: int) -> None:
        rng = self.rng
        self.tick(3)
        if rng.random() < 0.1:
            self.out.append(rng.choice(GARBAGE))
        self.out.append(
            line(prompt(rng.choice(["do it", "why?", UNICODE_PROMPT, "x " * 50]), self.clock, f"u{t}", cwd=CWD))
        )
        for _ in range(rng.randrange(1, 6)):
            self.step(t)
        if rng.random() < 0.15:
            self.clock += 1
            origin = rng.choice([None, {"kind": "human"}, {"kind": "hook"}])
            self.out.append(line(queued(rng.choice(["follow up", "also this"]), self.clock, origin=origin)))


def random_transcript(rng: random.Random, turns: int) -> list[str]:
    """A seeded jumble of what Claude Code writes: prompts, tool calls with and without answers,
    sidechain records, titles and damaged lines."""
    run = Run(rng)
    for t in range(turns):
        run.turn(t)
    return run.out


# --- subagent files ---------------------------------------------------------------------------


def subagent_lines() -> dict[str, list[str]]:
    """Subagent transcripts by their name under `subagents/`."""
    explorer = [
        {"type": "attachment", "timestamp": stamp(0.1), "attachment": {"type": "other"}},
        prompt("Find every caller of fetch()", 11, "su1", isSidechain=True),
        assistant(
            12,
            use("Grep", "g1", pattern="fetch\\(", path=f"{CWD}/src"),
            msg="sm1",
            model="claude-haiku-5-5",
            usage=usage(20, 0, 100, 10),
        ),
        result(13, ("g1", "src/a.py:3", False)),
        assistant(14, use("Read", "g2", file_path=f"{CWD}/src/a.py"), msg="sm2", usage=usage(30, 0, 150, 15)),
        result(15, ("g2", "contents", False)),
        assistant(
            16,
            use("SubagentHandback", "h1", message="Two callers: a.py and b.py."),
            msg="sm3",
            usage=usage(5, 0, 50, 5),
        ),
    ]
    runner = [
        prompt("Run the whole suite", 20, "ru1", isSidechain=True),
        assistant(
            21, use("Bash", "r1", command="pytest -q"), msg="rm1", model="claude-opus-5", usage=usage(40, 10, 300, 20)
        ),
        result(22, ("r1", "5 passed", False)),
        assistant(
            23,
            text_block("All five pass."),
            msg="rm2",
            model="claude-opus-5",
            usage=usage(8, 0, 80, 8),
            stop="end_turn",
        ),
    ]
    background = [
        prompt("Watch the logs", 30, "bu1", isSidechain=True),
        assistant(31, use("Monitor", "w1", command="tail -f app.log"), msg="bm1", usage=usage(3, 0, 30, 3)),
        assistant(32, text_block("still watching"), msg="bm2", usage=usage(3, 0, 30, 3)),
    ]
    nested = [
        prompt("Dig deeper", 40, "nu1", isSidechain=True),
        assistant(41, use("Agent", "n1", description="Inner"), msg="nm1", usage=usage(1, 1, 1, 1)),
        assistant(42, text_block("inner done"), msg="nm2", usage=usage(1, 1, 1, 1), stop="end_turn"),
    ]
    many = [prompt("Many calls", 50, "mu1", isSidechain=True)]
    for n in range(7):
        many.append(
            assistant(51 + n, use("Read", f"mr{n}", file_path=f"/w/f{n}.py"), msg=f"mm{n}", usage=usage(1, 0, 1, 1))
        )
        many.append(result(51.5 + n, (f"mr{n}", "x", n == 3)))
    return {
        "agent-explore.jsonl": [line(r) for r in explorer],
        "agent-run.jsonl": [line(r) for r in runner] + [GARBAGE[2]],
        "agent-watch.jsonl": [line(r) for r in background],
        "workflows/w1/agent-nested.jsonl": [line(r) for r in nested],
        "agent-many.jsonl": [line(r) for r in many],
    }


def subagent_meta() -> dict[str, Json | str]:
    """The `.meta.json` beside each subagent transcript (a string is written as it is)."""
    return {
        "agent-explore.jsonl": {"toolUseId": "t-agent", "agentType": "Explore"},
        "agent-run.jsonl": {"toolUseId": "t-task", "agentType": "general-purpose", "requestShape": "foreground"},
        "agent-watch.jsonl": {"toolUseId": "t-flow", "agentType": "watcher", "requestShape": "background"},
        "workflows/w1/agent-nested.jsonl": {"agentType": "inner"},
        "agent-many.jsonl": "{ not json",
    }


# --- text samples -----------------------------------------------------------------------------

TEXTS = [
    "",
    " ",
    "\n\n",
    "one line",
    "  padded  ",
    "first\nsecond",
    "\n\n  third after blanks\nfourth",
    "tabs\tinside\tthe line",
    "windows\r\nline breaks\r\nhere",
    "old mac\rbreaks\rhere",
    "form\x0cfeed\x0band vertical",
    "separators\u2028and\u2029more\x85next",
    "x" * 199,
    "x" * 200,
    "x" * 201,
    "y" * 1199 + "\n" + "z" * 5,
    "\U0001f600" * 199,
    "\U0001f600" * 200,
    "\U0001f600" * 201,
    "caf\u00e9 \u00e9\u00e9\u00e9" * 30,
    "a" * 159 + "\nb",
    "\u3000ideographic space\u3000",
    "\ufeffbom first",
    "\x1c\x1d\x1ejoined controls",
]
LIMITS = [1, 2, 3, 10, 160, 200, 1200, 2000]

# --- command labels ---------------------------------------------------------------------------

COMMANDS = [
    "",
    "ls",
    "# only a comment",
    "# comment\n  # another\nmake all",
    "\n\n  git status  \n",
    "cd /home/tester/work/app && pytest -q",
    'cd "/home/tester/my work" ; ls',
    "cd 'C:\\Users\\tester\\proj' && npm test",
    "Set-Location C:\\proj; dotnet build",
    "& 'C:\\Program Files\\tool\\tool.exe' --version",
    '"quoted-program" arg',
    "'single' arg",
    "node --version",
    "python3 -c 'print(1)'",
    "echo a\necho b",
    "git commit -m 'x'\ngit push",
    "./run.sh --flag",
    "1abc",
    "-bad",
    "_x",
    "a" * 400,
    "make\n" + "b" * 400,
    "\U0001f600 emoji first",
    "caf\u00e9 build",
    "ls | grep foo > out.txt",
    "cd  ",
]
