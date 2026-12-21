"""Writes the golden files of the session panel's data layer, from `session_data.py`.

    python tests/herdr_mods/session-panel/golden/generate_session_data.py          # write the files here
    python tests/herdr_mods/session-panel/golden/generate_session_data.py --check  # fail if a file would change

`session_data.py` is the oracle: each case is a call of one of its functions, or of a few together,
on an input from `session_data_corpus.py`, with what it returned. A file is
`{"module": "core/<name>.js", "cases": [{"name", "fn", "args", "expect"}, ...]}` with one case per
line, the same shape as the other golden files here; `fn` is the name the JavaScript port gives the
function, and `args` are plain JSON. Where the Python function changes its argument, the case's
`expect` is the changed argument (the JavaScript table adapts the function to do the same).

What the Python reads from the machine is put in `args` instead, so a case is a plain function call:
the clock (`now`, a fixed UTC offset for `clock_time`), the home folder (fixed to `/home/tester`),
git's answers and plan-conveyor's rows. The flow files (`*-flow.json`) run the Python's own `load`,
`read_agents`, `call_details`, `history` and `cmd_session` over a folder of invented files and record
what they return, and the JavaScript runs its flows over an in-memory host holding the same files.

Left out on purpose, because the answer depends on the machine and so no golden file can hold it:
a timestamp with no offset (the Python reads it in this machine's zone), and a Windows-style path
(`Path` follows the OS the generator runs on). `shell-layout.test.js` style tests state those by hand.
A timestamp finer than a millisecond is also left out: Claude Code writes milliseconds.

Regenerate on purpose, review the diff, commit it with the change that caused it.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any]
# Structural: the helper's records are JSON.
# ruff: noqa: E501 -- the inputs are long literal lines of git, plans and transcripts, and are not reflowed.

import contextlib
import copy
import importlib.util
import io
import json
import os
import random
import subprocess
import sys
import tempfile
from collections.abc import Callable, Generator
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any
from unittest import mock

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[3] / "config" / "herdr-app" / "mods" / "session-panel"


def load(name: str, path: Path) -> ModuleType:
    """A module by its file, so the helper is the one under `config/` and nothing is put on `sys.path`."""
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


corpus = load("session_data_corpus", HERE / "session_data_corpus.py")
sd: Any = load("session_data", MOD / "session_data.py")

Case = dict[str, Any]
Json = dict[str, Any]
SEED = 20261221
VHOME = "/home/tester"  # the home folder of every case, real or virtual
sd.HOME = Path(VHOME)


def jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=True))


def label(*parts: Any) -> str:
    text = " ".join(str(part) for part in parts)
    text = text.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    shown = "".join(c if c.isprintable() and ord(c) < 128 else "?" for c in text)
    return shown if len(shown) <= 60 else shown[:57] + "..."


class Golden:
    """The cases of one file."""

    def __init__(self, module: str) -> None:
        self.module = module
        self.cases: list[Case] = []

    def add(self, py: Callable[..., Any], js: str, args: list[Any], *tags: Any) -> Any:
        given = copy.deepcopy(args)
        result = py(*given)
        self.cases.append(
            {
                "name": f"{js} {label(*tags)}".rstrip(),
                "fn": js,
                "args": jsonable(args),
                "expect": jsonable(result),
            }
        )
        return result

    def text(self) -> str:
        lines = [json.dumps(case, ensure_ascii=True, separators=(",", ":")) for case in self.cases]
        return '{"module":' + json.dumps(self.module) + ',"cases":[\n' + ",\n".join(lines) + "\n]}\n"


def returning(function: Callable[..., Any], position: int = 0) -> Callable[..., Any]:
    """`function` as a call that returns its `position`th argument as the call left it."""

    def call(*args: Any) -> Any:
        function(*args)
        return args[position]

    return call


@contextlib.contextmanager
def patched(**names: Any) -> Generator[None]:
    """`sd` with some of its names replaced for the length of a block."""
    kept = {name: getattr(sd, name) for name in names}
    for name, value in names.items():
        setattr(sd, name, value)
    try:
        yield
    finally:
        for name, value in kept.items():
            setattr(sd, name, value)


def fixed_zone(minutes: int) -> Callable[[float], str]:
    zone = timezone(timedelta(minutes=minutes))
    return lambda stamp: datetime.fromtimestamp(stamp, tz=UTC).astimezone(zone).strftime("%Y-%m-%d %H:%M")


def fresh_state() -> Json:
    return sd.empty_state()


def fed(lines: list[str], state: Json | None = None) -> Json:
    state = state or fresh_state()
    sd.feed(state, lines)
    return state


# --- records.json -----------------------------------------------------------------------------

STAMPS: list[Any] = [
    "2026-12-19T10:00:00Z",
    "2026-12-19T10:00:00.250Z",
    "2026-12-19T10:00:00.123+00:00",
    "2026-12-19T12:30:15.5+02:30",
    "2026-12-19T01:00:00-05:00",
    "2026-12-19 10:00:00+00:00",
    "2026-12-19T23:59:59.999Z",
    "2026-02-28T23:59:59Z",
    "2024-02-29T12:00:00Z",
    "1970-01-01T00:00:00Z",
    "2100-12-31T23:59:59.001Z",
    "2026-12-19T10:00:00+0100",
    "2026-12-19T10:00:00+01",
    "2026-13-19T10:00:00Z",
    "2026-02-30T10:00:00Z",
    "2026-12-19T25:00:00Z",
    "2026-12-19T10:61:00Z",
    "2026-12-19T10:00:61Z",
    "not a time",
    "",
    "   ",
    "yesterday",
    None,
    0,
    1766138400,
    1766138400.5,
    True,
    [],
    {},
    ["2026-12-19T10:00:00Z"],
]


def text_cases(g: Golden) -> None:
    for text in corpus.TEXTS:
        for limit in corpus.LIMITS:
            g.add(sd.first_line, "firstLine", [text, limit], text, limit)
    for text in corpus.TEXTS:
        for limit in (1, 5, 200, 1200):
            g.add(sd.excerpt, "excerpt", [text, limit], text, limit)
    for value in STAMPS:
        g.add(sd.epoch, "epochSeconds", [value], value)


def prompt_cases(g: Golden) -> None:
    for record in corpus.user_shapes():
        g.add(sd.prompt_text, "promptText", [record], record.get("message"))
    for transcript in ("simple", "tools", "queued", "sidechains", "results"):
        for record in corpus.TRANSCRIPTS[transcript]:
            g.add(sd.prompt_text, "promptText", [record], transcript, record.get("type"))
            g.add(sd.queued_prompt, "queuedPrompt", [record], transcript, record.get("type"))
            g.add(sd.turn_start, "turnStart", [record], transcript, record.get("type"))
    for text in ("<command-name>/x</command-name>", "<command-name>/x</command-name><command-args></command-args>"):
        record = corpus.prompt(text, 1)
        g.add(sd.prompt_text, "promptText", [record], text)
    for record in (
        {"type": "user", "message": {"content": "no stamp"}},
        {"type": "user", "timestamp": corpus.stamp(2), "message": {"content": "stamped"}},
        {
            "type": "attachment",
            "timestamp": corpus.stamp(3),
            "attachment": {"type": "queued_command", "commandMode": "prompt", "prompt": "q", "timestamp": "bad"},
        },
        {
            "type": "attachment",
            "timestamp": corpus.stamp(3),
            "attachment": {
                "type": "queued_command",
                "commandMode": "prompt",
                "prompt": "q",
                "timestamp": corpus.stamp(2),
            },
        },
        {"type": "attachment", "attachment": {"type": "queued_command", "commandMode": "prompt", "prompt": "q"}},
    ):
        g.add(sd.turn_start, "turnStart", [record], "stamps")


def parse_and_title_cases(g: Golden) -> None:
    for text in [
        *corpus.GARBAGE,
        *corpus.lines_of("simple"),
        '{"a": 1, "a": 2}',
        '{"type": "user"}',
        '  {"type": "x"}  ',
    ]:
        g.add(sd.parse, "parseRecord", [text], text)
    titles_a: Json = {}
    for record in corpus.TRANSCRIPTS["titles"]:
        g.add(returning(sd.note_title), "noteTitle", [copy.deepcopy(titles_a), record], record.get("type"))
        sd.note_title(titles_a, record)
        g.add(sd.best_title, "bestTitle", [copy.deepcopy(titles_a)], sorted(titles_a))
    for titles in (
        {},
        {"ai-title": "a"},
        {"agent-name": "b", "ai-title": "a"},
        {"custom-title": "", "agent-name": "b"},
        {"custom-title": "c", "agent-name": "b", "ai-title": "a"},
        {"ai-title": ""},
    ):
        g.add(sd.best_title, "bestTitle", [titles], sorted(titles))


def records_cases() -> Golden:
    g = Golden("core/records.js")
    text_cases(g)
    prompt_cases(g)
    parse_and_title_cases(g)
    return g


# --- line-diff.json ---------------------------------------------------------------------------

DIFF_PAIRS: list[tuple[str, list[str], list[str]]] = [
    ("both empty", [], []),
    ("insert into empty", [], ["a", "b"]),
    ("delete all", ["a", "b"], []),
    ("same", ["a", "b", "c"], ["a", "b", "c"]),
    ("one replaced", ["a", "b", "c"], ["a", "X", "c"]),
    ("insert middle", ["a", "c"], ["a", "b", "c"]),
    ("delete middle", ["a", "b", "c"], ["a", "c"]),
    ("append", ["a"], ["a", "b", "c"]),
    ("prepend", ["c"], ["a", "b", "c"]),
    ("swap", ["a", "b"], ["b", "a"]),
    ("repeat tie", ["x", "y", "x", "y"], ["y", "x", "y", "x"]),
    ("all equal lines", ["a"] * 5, ["a"] * 3),
    ("all equal lines grow", ["a"] * 3, ["a"] * 5),
    ("two blocks", ["a", "b", "x", "c", "d"], ["a", "b", "y", "y", "c", "d"]),
    ("moved block", ["a", "b", "c", "d", "e"], ["d", "e", "a", "b", "c"]),
    ("blank lines", ["", "a", "", "b", ""], ["", "b", "", "a", ""]),
    ("long common run", [f"line {n}" for n in range(30)], [f"line {n}" for n in range(30) if n % 7]),
    ("hunks far apart", [f"l{n}" for n in range(40)], [f"l{n}" if n not in (3, 35) else f"L{n}" for n in range(40)]),
    ("hunks close", [f"l{n}" for n in range(12)], [f"l{n}" if n not in (3, 6) else f"L{n}" for n in range(12)]),
    ("context overlap", [f"l{n}" for n in range(10)], [f"l{n}" if n not in (2, 7) else f"L{n}" for n in range(10)]),
    ("first line", [f"l{n}" for n in range(8)], ["F", *[f"l{n}" for n in range(1, 8)]]),
    ("last line", [f"l{n}" for n in range(8)], [*[f"l{n}" for n in range(7)], "Z"]),
    ("unicode", ["caf\u00e9", "\U0001f600", "x"], ["caf\u00e9", "y", "\U0001f600"]),
]


def random_lines(rng: random.Random, alphabet: int, longest: int) -> list[str]:
    return [f"line {rng.randrange(alphabet)}" for _ in range(rng.randrange(longest + 1))]


def mutated(rng: random.Random, base: list[str], rate: float) -> list[str]:
    out: list[str] = []
    for text in base:
        roll = rng.random()
        if roll < rate / 3:
            continue
        out.append(f"{text}!" if roll < 2 * rate / 3 else text)
        if rng.random() < rate / 3:
            out.append(f"new {rng.randrange(6)}")
    return out


def line_diff_cases() -> Golden:
    g = Golden("core/line-diff.js")
    pairs = list(DIFF_PAIRS)
    rng = random.Random(SEED)
    for alphabet, longest, count in ((2, 8, 120), (4, 14, 120), (8, 24, 100), (30, 40, 60)):
        pairs += [
            (f"random {alphabet} letters", random_lines(rng, alphabet, longest), random_lines(rng, alphabet, longest))
            for _ in range(count)
        ]
    for rate, count in ((0.1, 60), (0.3, 60), (0.6, 30)):
        for _ in range(count):
            base = random_lines(rng, 12, 40)
            pairs.append((f"edited at {rate}", base, mutated(rng, base, rate)))
    for tag, a, b in pairs:
        g.add(
            lambda x, y: [list(op) for op in sd.difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes()],
            "opcodes",
            [a, b],
            tag,
        )
    for tag, a, b in pairs[: len(DIFF_PAIRS) + 160]:
        g.add(sd.line_counts, "lineCounts", ["\n".join(a), "\n".join(b)], tag)
    for tag, a, b in pairs[: len(DIFF_PAIRS) + 160]:
        g.add(lambda x, y, n: list(sd.difflib.unified_diff(x, y, n=n, lineterm="")), "unifiedDiff", [a, b, 2], tag)
    for tag, a, b in DIFF_PAIRS:
        for context in (0, 1, 5):
            g.add(
                lambda x, y, n: list(sd.difflib.unified_diff(x, y, n=n, lineterm="")),
                "unifiedDiff",
                [a, b, context],
                tag,
                context,
            )
    for old, new in (
        ("a\nb\nc", "a\nB\nc\nd"),
        ("", "x"),
        ("x", ""),
        ("", ""),
        ("one\r\ntwo\r\n", "one\r\nthree\r\n"),
        ("a\u2028b", "a\nb"),
        ("trailing\n", "trailing"),
        ("a\n\nb", "a\nb"),
        ("same", "same"),
        ("x\n" * 1200, "y\n" * 1200),
        ("x\n" * 1000, "y\n" * 1001),
        ("x\n" * 1000, "y\n" * 1000),
    ):
        g.add(sd.line_counts, "lineCounts", [old, new], "text", len(old), len(new))
    return g


# --- usage.json -------------------------------------------------------------------------------


def usage_cases() -> Golden:
    g = Golden("core/usage.js")
    g.add(sd.no_tokens, "noTokens", [])
    g.add(
        sd.add_tokens,
        "addTokens",
        [sd.no_tokens(), {"in": 1, "write": 2, "read": 3, "out": 4, "usd": 0.5}],
        "into zero",
    )
    g.add(
        sd.add_tokens,
        "addTokens",
        [
            {"in": 5, "write": 5, "read": 5, "out": 5, "usd": 1.25},
            {"in": 1, "write": 2, "read": 3, "out": 4, "usd": 0.5},
        ],
        "into some",
    )
    g.add(sd.counts, "counts", [{"in": 1, "write": 2, "read": 3, "out": 4, "usd": 0.5}])
    models = [
        "claude-fable-5-2-20261101",
        "claude-fable-5-1",
        "claude-fable-5",
        "claude-mythos-5-2",
        "claude-mythos-5",
        "claude-opus-5-5",
        "claude-opus-5",
        "claude-opus-4-1",
        "claude-sonnet-5-5",
        "claude-sonnet-5",
        "claude-sonnet-4-5",
        "claude-haiku-5-5",
        "claude-haiku-4-5",
        "claude-weird-9",
        "claude-opus-9",
        "claude-fable-9",
        "claude-mythos-9",
        "claude-haiku-9",
        "something-else",
        "",
        "CLAUDE-OPUS-5",
        "my-opus-model",
    ]
    usages = [
        corpus.usage(),
        corpus.usage(1000, 0, 0, 0),
        corpus.usage(0, 1000, 0, 0),
        corpus.usage(0, 0, 1000, 0),
        corpus.usage(0, 0, 0, 1000),
        corpus.usage(123, 456, 7890, 12),
        corpus.usage(50_000, 30_000, 20_000, 700),
        corpus.usage(60_000, 30_000, 20_000, 700),
        corpus.usage(100_000, 0, 0, 5),
        corpus.usage(99_999, 1, 0, 5),
        corpus.usage(10, 1000, 0, 5, hour=1000),
        corpus.usage(10, 1000, 0, 5, hour=400, five=600),
        corpus.usage(10, 1000, 0, 5, hour=0, five=1000),
        corpus.usage(10, 100, 0, 5, hour=300),
        {},
        {"input_tokens": None, "cache_read_input_tokens": 0, "output_tokens": 9},
        {"cache_creation": None, "cache_creation_input_tokens": 10},
        {"cache_creation": {"ephemeral_1h_input_tokens": None}, "cache_creation_input_tokens": 10},
    ]
    for model in models:
        for used in usages:
            g.add(sd.list_price, "listPrice", [model, used], model, sorted(k for k in used if used[k]))
    base = {"counted": {}, "into": sd.no_tokens()}
    for record in corpus.TRANSCRIPTS["repeated-usage"] + corpus.TRANSCRIPTS["models"][:6]:
        g.add(
            lambda counted, into, rec: (sd.count_usage(counted, into, rec), [counted, into])[1],
            "countUsage",
            [copy.deepcopy(base["counted"]), copy.deepcopy(base["into"]), record],
            record.get("message", {}).get("id") if isinstance(record.get("message"), dict) else None,
        )
    both = {"counted": {"m1": 1}, "into": {"in": 5, "write": 0, "read": 0, "out": 1, "usd": 0.1}}
    g.add(
        lambda c, i, r: (sd.count_usage(c, i, r), [c, i])[1],
        "countUsage",
        [both["counted"], both["into"], corpus.assistant(1, msg="m1", usage=corpus.usage(1, 1, 1, 1))],
        "already counted",
    )
    g.add(
        lambda c, i, r: (sd.count_usage(c, i, r), [c, i])[1],
        "countUsage",
        [both["counted"], both["into"], corpus.assistant(1, msg="m2", usage=corpus.usage(1, 1, 1, 1))],
        "new id",
    )
    g.add(
        lambda c, i, r: (sd.count_usage(c, i, r), [c, i])[1],
        "countUsage",
        [{}, sd.no_tokens(), {"type": "assistant"}],
        "no message",
    )
    g.add(
        lambda c, i, r: (sd.count_usage(c, i, r), [c, i])[1],
        "countUsage",
        [{}, sd.no_tokens(), {"type": "assistant", "message": None}],
        "null message",
    )
    g.add(
        lambda c, i, r: (sd.count_usage(c, i, r), [c, i])[1],
        "countUsage",
        [{}, sd.no_tokens(), {"type": "assistant", "message": {"id": "", "usage": corpus.usage(1, 1, 1, 1)}}],
        "empty id",
    )
    return g


# --- tool-calls.json --------------------------------------------------------------------------


def tool_inputs() -> list[tuple[str, Json]]:
    """Every tool call of the invented transcripts, and some odd arguments."""
    found: list[tuple[str, Json]] = []
    for records in corpus.TRANSCRIPTS.values():
        for record in records:
            message = record.get("message")
            blocks = message.get("content") if isinstance(message, dict) else None
            found += [
                (str(block.get("name")), block["input"])
                for block in (blocks if isinstance(blocks, list) else [])
                if isinstance(block, dict) and block.get("type") == "tool_use" and isinstance(block.get("input"), dict)
            ]
    found += list(corpus.TOOL_POOL)
    found += [
        ("Bash", {}),
        ("Bash", {"command": None}),
        ("Bash", {"command": 5}),
        ("Bash", {"command": "ls", "description": "  Lists   things\nmore  "}),
        ("Bash", {"command": "ls", "description": 7}),
        ("Edit", {}),
        ("Edit", {"file_path": 5}),
        ("Edit", {"file_path": "/w/a", "old_string": None, "new_string": 5}),
        ("Edit", {"file_path": "/w/a", "old_string": "a\nb", "new_string": "a\nb\nc"}),
        ("Edit", {"notebook_path": "/w/n.ipynb", "old_string": "a", "new_string": "b"}),
        ("MultiEdit", {"file_path": "/w/a", "edits": []}),
        ("MultiEdit", {"file_path": "/w/a", "edits": None}),
        ("MultiEdit", {"file_path": "/w/a", "edits": [{"old_string": "a"}, {"new_string": "b\nc"}]}),
        ("Write", {"file_path": "/w/a"}),
        ("Write", {"file_path": "/w/a", "content": None}),
        ("Write", {"file_path": "/w/a", "content": "x\n\ny"}),
        ("NotebookEdit", {"notebook_path": "/w/n", "new_source": "a\nb"}),
        ("NotebookEdit", {"notebook_path": "/w/n"}),
        ("Read", {}),
        ("Read", {"file_path": "", "filePath": "/w/b"}),
        ("Read", {"notebook_path": "/w/c"}),
        ("Grep", {}),
        ("Grep", {"pattern": "a\nb", "path": ""}),
        ("Grep", {"pattern": "x" * 300, "path": "/w"}),
        ("Glob", {"pattern": "*.{js,ts}"}),
        ("WebFetch", {}),
        ("WebFetch", {"url": "", "query": "q"}),
        ("WebSearch", {"query": "line1\nline2"}),
        ("Agent", {}),
        ("Agent", {"subagent_type": "Explore"}),
        ("Agent", {"description": "multi\nline", "prompt": "p"}),
        ("AskUserQuestion", {}),
        ("AskUserQuestion", {"questions": []}),
        ("AskUserQuestion", {"questions": [{"question": "A?"}, {"x": 1}]}),
        ("AskUserQuestion", {"questions": "oops"}),
        ("mcp__a__b__c", {}),
        ("mcp__a__b", {"skill": "s", "description": "d", "query": "q"}),
        ("mcp__a__b", {"description": "d", "query": "q"}),
        ("mcp__", {}),
        ("Skill", {"skill": "x" * 400}),
        ("", {}),
        ("Unknown", {"description": "something"}),
    ]
    return found


def tool_call_cases() -> Golden:
    g = Golden("core/tool-calls.js")
    for command in corpus.COMMANDS:
        g.add(sd.command_label, "commandLabel", [command], command)
        g.add(
            lambda c: found.group(1) if (found := sd.PROGRAM.match(sd.command_label(c))) else "",
            "commandProgram",
            [command],
            command,
        )
    for tool in [name for names in sd.KINDS.values() for name in names] + ["Other", "", "bash", "mcp__x__y"]:
        g.add(lambda t: sd.KIND_OF.get(t, "other"), "kindOf", [tool], tool)
    for n, (tool, args) in enumerate(tool_inputs()):
        g.add(sd.call_label, "callLabel", [tool, args], tool, sorted(args))
        g.add(sd.file_change, "fileChange", [tool, args], tool, sorted(args))
        g.add(sd.new_call, "newCall", [tool, f"id-{n % 3}", args], tool, sorted(args))
    for args in ({"command": "make", "description": "Build"}, {"command": "python3 -c 'print(1)'"}):
        for tool in ("Bash", "PowerShell"):
            g.add(sd.new_call, "newCall", [tool, "x", args], tool, "shell")
    for tool in ("Grep", "Glob"):
        for pattern in ("a|b", "**/*.py", "[ab]+", "", "x\ny"):
            g.add(sd.new_call, "newCall", [tool, "p", {"pattern": pattern}], tool, pattern)
    return g


# --- the transcript state ---------------------------------------------------------------------


def split_at(lines: list[str], fraction: float) -> tuple[list[str], list[str]]:
    cut = round(len(lines) * fraction)
    return lines[:cut], lines[cut:]


def every_transcript() -> list[tuple[str, list[str]]]:
    """Each invented transcript as lines, the damaged one and the seeded random ones."""
    found = [(name, corpus.lines_of(name)) for name in corpus.TRANSCRIPTS]
    found.append(("damaged", corpus.damaged()))
    rng = random.Random(SEED + 1)
    found += [(f"random {n}", corpus.random_transcript(rng, rng.randrange(1, 9))) for n in range(30)]
    return found


def turns_cases() -> Golden:
    g = Golden("core/turns.js")
    g.add(sd.empty_state, "emptyState", [])
    for name, lines in every_transcript():
        g.add(fed, "feed", [lines], name, "whole")  # `fed(lines)` starts from the empty state
    for name, lines in every_transcript():
        for fraction in (0.3, 0.7):
            first, second = split_at(lines, fraction)
            before = fed(first)
            g.add(
                lambda state, rest: (sd.feed(state, rest), state)[1],
                "feedMore",
                [before, second],
                name,
                f"after {fraction}",
            )
    one = fed(corpus.lines_of("tools"))
    for record in corpus.TRANSCRIPTS["tools"]:
        if record.get("type") == "user":
            g.add(
                lambda state, rec: (sd.mark_results(state, rec), state)[1],
                "markResults",
                [copy.deepcopy(one), record],
                "tools",
                "results",
            )
    return g


def agent_cases() -> Golden:
    g = Golden("core/subagents.js")
    g.add(sd.new_agent, "newAgent", [])
    for name, lines in corpus.subagent_lines().items():
        state = fresh_state()
        seen = sd.new_agent()
        for text in lines:
            record = sd.parse(text)
            if record is None:
                continue
            g.add(
                lambda state_, seen_, rec: (sd.add_agent_record(state_, seen_, rec), [state_["counted"], seen_])[1],
                "addAgentRecord",
                [copy.deepcopy(state), copy.deepcopy(seen), record],
                name,
                record.get("type"),
            )
            sd.add_agent_record(state, seen, record)
    return g


# --- present.json -----------------------------------------------------------------------------

PATHS = [
    ("/home/tester/work/app/src/a.py", "/home/tester/work/app"),
    ("/home/tester/work/app", "/home/tester/work/app"),
    ("/home/tester/work/app/", "/home/tester/work/app"),
    ("/home/tester/work/app/src/a.py", "/home/tester/work/app/"),
    ("/home/tester/work/other/b.py", "/home/tester/work/app"),
    ("/home/tester/notes/todo.md", "/home/tester/work/app"),
    ("/home/tester/notes/todo.md", None),
    ("/home/tester", "/home/tester/work/app"),
    ("/home/tester/", "/elsewhere"),
    ("/home/tester/work/app/./src//a.py", "/home/tester/work/app"),
    ("/home/tester/work/app/../x.py", "/home/tester/work/app"),
    ("/home/tester/work/app/sub/../x.py", "/home/tester/work/app"),
    ("/home/testerx/a.py", "/home/tester"),
    ("/home/tester/work/appx/a.py", "/home/tester/work/app"),
    ("/etc/hosts", "/home/tester/work/app"),
    ("relative/a.py", "/home/tester/work/app"),
    ("relative/a.py", "relative"),
    ("a.py", None),
    ("a.py", ""),
    ("", "/home/tester"),
    ("None/a.py", None),
    ("/", "/"),
    ("/a", "/"),
    ("/home/tester/work/app/caf\u00e9/\U0001f600.py", "/home/tester/work/app"),
    ("/home/tester/work/app/x", "/home/tester/work/app/x/y"),
]


def present_states() -> list[tuple[str, Json]]:
    named = [(name, fed(lines)) for name, lines in every_transcript() if not name.startswith("random")]
    random_ = [(name, fed(lines)) for name, lines in every_transcript() if name.startswith("random")]
    return named + random_[:8]


def present_cases() -> Golden:
    g = Golden("core/present.js")
    for path, folder in PATHS:
        g.add(lambda path_, folder_, _home: sd.shorten(path_, folder_), "shorten", [path, folder, VHOME], path, folder)
    states = present_states()
    for name, state in states:
        for limit in (0, 1, 3, 50):
            g.add(
                lambda state_, limit_, _home: sd.present(state_, limit_), "present", [state, limit, VHOME], name, limit
            )
        g.add(sd.token_counts, "tokenCounts", [state], name)
        g.add(sd.stamp_of, "stampOf", [state, "sess-1", 15], name)
    for name, state in states:
        calls = [c for t in state["turns"] for c in t["calls"]]
        g.add(
            lambda calls_, folder, _home: sd.changed_files(calls_, folder),
            "changedFiles",
            [calls, state["cwd"], VHOME],
            name,
        )
        for call in calls[:6]:
            g.add(
                lambda call_, folder, _home: sd.shown_call(call_, folder),
                "shownCall",
                [call, state["cwd"], VHOME],
                name,
                call["kind"],
            )
    for stamp_state in (0, 10, 12345):
        base = fed(corpus.lines_of("simple"))
        base["offset"] = stamp_state
        base["agents"] = {
            "a.jsonl": {**sd.new_agent(), "offset": 7, "running": True},
            "b.jsonl": {**sd.new_agent(), "offset": 5},
        }
        g.add(sd.stamp_of, "stampOf", [base, "s", 5], "agents", stamp_state)
    return g


# --- facts.json -------------------------------------------------------------------------------

STATUSES = [
    "# branch.oid abc123\n# branch.head main\n# branch.upstream origin/main\n# branch.ab +2 -1\n",
    "# branch.oid abc123\n# branch.head main\n# branch.upstream origin/main\n# branch.ab +0 -0\n1 .M N... 100644 100644 100644 a b src/a.py\n? new.txt\n",
    "# branch.oid abc123\n# branch.head feature/x\n1 M. N... 100644 100644 100644 a b src/a.py\n2 R. N... 100644 100644 100644 a b R100 new.py\told.py\nu UU N... 1 2 3 4 a b c f\n",
    "# branch.oid (initial)\n# branch.head (detached)\n",
    "# branch.head my branch with spaces\n# branch.ab +10 -20\n? a\n? b\n? c\n",
    "# branch.oid abc\n# branch.head main\n# branch.ab -3 +4\n",
    "? only untracked\n",
    "",
    "\n",
    "# branch.head main\r\n? a\r\n",
    "# branch.head x\x0c\n? y\n",
    "# branch.head \u00e9\u00e8\n",
]
SHORTSTATS = [
    "",
    " 3 files changed, 10 insertions(+), 2 deletions(-)\n",
    " 1 file changed, 1 insertion(+)\n",
    " 1 file changed, 4 deletions(-)\n",
    " 12 files changed, 1200 insertions(+), 3 deletions(-)\n",
    "garbage",
]
PYVENV = [
    "home = /usr/bin\nversion = 3.14.0\nuv = 0.5.1\n",
    "home = /usr/bin\nversion_info = 3.12.1.final.0\n",
    "version=3.11",
    "  version = 3.10.4  \n",
    "include-system-site-packages = false\n",
    "implementation = CPython\nxversion = 3.1\n",
    "version = three\n",
    "",
    "\n\nversion = 3.9\r\n",
    "version = 3.14\nversion_info = 3.99\n",
]
TOOL_OUTPUTS = [
    "v22.3.1\n",
    "rustc 1.84.0 (9fc6b4312 2025-01-07)\n",
    "go version go1.23.4 linux/amd64\n",
    "go version go1.23 linux/amd64\n",
    "nothing numeric\n",
    "",
    "1.2.3.4\n",
    "v7\n",
]


def vcs_cases(g: Golden) -> None:
    for status in STATUSES:
        for stat in SHORTSTATS[:5]:
            g.add(git_facts_with, "gitFacts", [status, stat], status[:30], stat[:20])
        g.add(git_facts_with, "gitFacts", [status, SHORTSTATS[5]], status[:30], "garbage stat")
    for cfg in [None, *PYVENV]:
        g.add(runtimes_with, "runtimeVersions", [cfg, [], {}], "venv only")
    names = ["node", "rust", "go"]
    for n, output in enumerate(TOOL_OUTPUTS):
        for name in names:
            args = [PYVENV[n % len(PYVENV)], [name], {name: output}]
            g.add(runtimes_with, "runtimeVersions", args, name, output[:20])
    failing = {"node": "v20.1.0", "rust": "ERR", "go": "TIMEOUT"}
    g.add(runtimes_with, "runtimeVersions", [None, names, failing], "failures")
    working = {"node": "v20.1.0", "rust": "rustc 1.80.0", "go": "go1.22.1"}
    g.add(runtimes_with, "runtimeVersions", [PYVENV[0], names, working], "all")
    g.add(runtimes_with, "runtimeVersions", [None, ["node"], {}], "marker without output")


SNAPSHOTS = [
    '{"rate_limits": {"five_hour": {"used_percentage": 38, "resets_at": 4000000000}}}',
    '\ufeff{"cost": {"total_cost_usd": 1.5}}',
    "[1, 2]",
    '"text"',
    "garbage",
    "",
    "{}",
    "null",
    '{"a": 1}  ',
]


NOW = 1_766_138_400
WINDOW = {"used_percentage": 38.4, "resets_at": NOW + 100}
LIMIT_INPUTS: list[tuple[Json, Json | None]] = [
    ({}, None),
    ({"rate_limits": {"five_hour": WINDOW}}, None),
    (
        {"rate_limits": {"five_hour": WINDOW, "seven_day": {"used_percentage": 61.5, "resets_at": NOW + 5}}},
        {"rate_limits": {"five_hour": {"used_percentage": 1, "resets_at": NOW + 9}}},
    ),
    ({}, {"rate_limits": {"five_hour": WINDOW, "seven_day": {"used_percentage": 2.5, "resets_at": NOW + 5}}}),
    ({"rate_limits": {}}, {"rate_limits": {"five_hour": WINDOW}}),
    ({"rate_limits": None}, {"rate_limits": {"five_hour": WINDOW}}),
    ({"rate_limits": {"five_hour": {"used_percentage": 50, "resets_at": NOW - 1}}}, None),
    ({"rate_limits": {"five_hour": {"used_percentage": 50, "resets_at": NOW}}}, None),
    ({"rate_limits": {"five_hour": {"used_percentage": "50", "resets_at": NOW + 1}}}, None),
    (
        {
            "rate_limits": {
                "five_hour": {"used_percentage": 0.5, "resets_at": NOW + 1},
                "seven_day": {"used_percentage": 1.5, "resets_at": NOW + 1},
                "month": {"used_percentage": 9, "resets_at": NOW + 1},
            }
        },
        None,
    ),
    (
        {
            "rate_limits": {
                "five_hour": {"used_percentage": 2.5, "resets_at": NOW + 1},
                "seven_day": {"used_percentage": 3.5, "resets_at": NOW + 1.5},
            }
        },
        None,
    ),
    ({"rate_limits": {"five_hour": {"used_percentage": True, "resets_at": NOW + 1}}}, None),
    ({"rate_limits": {"five_hour": {"used_percentage": 5, "resets_at": True}}}, None),
    ({"rate_limits": {"five_hour": None, "seven_day": {}}}, None),
    ({}, {"cost": {}}),
    ({}, {}),
]


def limits_cases(g: Golden) -> None:
    for text in SNAPSHOTS:
        g.add(read_snapshot_of, "parseSnapshot", [text], text[:30])
    for mine, newest in LIMIT_INPUTS:
        g.add(limits_with, "limitsOf", [mine, newest, NOW], sorted(mine), "newest" if newest else "none")


def facts_cases() -> Golden:
    g = Golden("core/facts.js")
    vcs_cases(g)
    limits_cases(g)
    for n, (name, state) in enumerate(present_states()):
        for said, windows_, vcs, rt in facts_inputs(n):
            g.add(facts_with, "buildFacts", [state, said, windows_, vcs, rt], name, sorted(said))
    return g


def git_facts_with(status: str, stat: str) -> Json:
    answers = {"status": status, "diff": stat}
    with patched(git=lambda _folder, *args: answers["status" if args[0] == "status" else "diff"]):
        return sd.git_facts("/home/tester/work/app")


def runtimes_with(cfg: str | None, markers: list[str], outputs: dict[str, str]) -> Json:
    def fake(command: tuple[str, ...], **_kw: Any) -> Any:
        name = {"node": "node", "rustc": "rust", "go": "go"}[command[0]]
        answer = outputs.get(name, "")
        if answer == "ERR":
            raise FileNotFoundError(command[0])
        if answer == "TIMEOUT":
            raise subprocess.TimeoutExpired(command, 5)
        return SimpleNamespace(stdout=answer)

    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if cfg is not None:
            (folder / ".venv").mkdir()
            (folder / ".venv" / "pyvenv.cfg").write_bytes(cfg.encode())
        for name in markers:
            (folder / sd.TOOLCHAINS[name][0][0]).write_text("", encoding="utf-8")
        with mock.patch.object(subprocess, "run", fake):
            return sd.runtimes(str(folder))


def read_snapshot_of(text: str) -> Json:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "s.json"
        path.write_bytes(text.encode("utf-8"))
        return sd.read_snapshot(path)


def limits_with(mine: Json, newest: Json | None, now: float) -> Json:
    with tempfile.TemporaryDirectory() as tmp:
        cache = Path(tmp) / "cache" / "herdr-session-panel"
        status = Path(tmp) / "cache" / "claude-status"
        status.mkdir(parents=True)
        if newest is not None:
            (status / "other.json").write_text(json.dumps(newest), encoding="utf-8")
        with patched(CACHE=cache, time=SimpleNamespace(time=lambda: now)):
            return sd.limits(mine)


def facts_inputs(n: int) -> list[tuple[Json, Json, Json, Json]]:
    """What a saved status line input, the windows, git and the toolchains might say for one state."""
    window = {"five_hour": {"used": 38, "resets": 4_000_000_000}}
    full = {
        "cost": {"total_cost_usd": 4.2, "total_api_duration_ms": 61_500, "total_duration_ms": 125_000},
        "context_window": {"used_percentage": 31, "total_input_tokens": 312_000},
        "effort": {"level": "high"},
        "fast_mode": True,
    }
    git = {"branch": "main", "ahead": 1, "behind": 0, "dirty": 3, "added": 10, "removed": 2}
    rt = {"python": "3.14", "node": "22.3.1"}
    options: list[tuple[Json, Json, Json, Json]] = [({}, {}, {}, {}), (full, window, git, rt)]
    if n % 3 == 0:
        options.append(({"cost": {"total_cost_usd": 0}, "context_window": {}, "effort": {}}, {}, git, {}))
        options.append(
            (
                {"cost": {"total_duration_ms": 0, "total_api_duration_ms": 0}, "fast_mode": 0, "effort": {"level": ""}},
                window,
                {},
                rt,
            )
        )
    return options


def facts_with(state: Json, said: Json, windows: Json, vcs: Json, rt: Json) -> Json:
    with patched(
        read_snapshot=lambda _path: said, limits=lambda _mine: windows, git_facts=lambda _f: vcs, runtimes=lambda _f: rt
    ):
        return sd.facts(state, Path("x") / "sess-1.jsonl")


# --- call-details.json ------------------------------------------------------------------------

OUTPUTS = [
    "",
    "one line",
    "a\nb\nc\n",
    "\n\n",
    "x" * 700,
    "line\n" * 300,
    "head\n" + "mid\n" * 500 + "tail\n",
    "y" * 25_000,
    "\x1b[31mred\x1b[0m and \x1b[1;32mgreen\x1b[m",
    "\x1b]0;title\x07after title\x1b]8;;http://x\x1b\\link\x1b]8;;\x1b\\",
    "progress 10%\rprogress 50%\rprogress 100%\nnext line\r\n",
    "crlf\r\nlines\r\nhere\r\n",
    "ends with cr\r",
    "\x1b[2K\rcleared line",
    "caf\u00e9 \U0001f600 " * 100,
]
CAPS = [(200, 20_000), (4000, 400_000), (3, 40), (8, 100), (1, 10), (4, 25)]


def call_details_cases() -> Golden:
    g = Golden("core/call-details.js")
    for text in OUTPUTS:
        g.add(sd.plain, "plain", [text], text[:25])
        for lines, chars in CAPS:
            g.add(sd.capped, "capped", [text, lines, chars], text[:25], lines, chars)
    for tool, args in tool_inputs():
        g.add(sd.diff_lines, "diffLines", [tool, args], tool, sorted(args))
        g.add(sd.input_text, "inputText", [tool, args], tool, sorted(args))
    g.add(sd.diff_lines, "diffLines", ["Edit", {"old_string": "x\n" * 1500, "new_string": "y\n" * 600}], "too big")
    g.add(
        sd.diff_lines,
        "diffLines",
        [
            "MultiEdit",
            {"edits": [{"old_string": "a", "new_string": "b"}, {"old_string": "c\nd", "new_string": "c\ne"}]},
        ],
        "two edits",
    )
    g.add(sd.diff_lines, "diffLines", ["MultiEdit", {"edits": []}], "no edits (falls back to the arguments)")
    g.add(
        sd.diff_lines,
        "diffLines",
        ["Edit", {"old_string": "a\nb\nc\nd\ne\nf\ng\nh\ni\nj", "new_string": "a\nb\nc\nd\nE\nf\ng\nh\ni\nJ"}],
        "two hunks",
    )
    for content in (
        "text",
        "",
        None,
        5,
        [],
        [{"type": "text", "text": "a"}, {"type": "text", "text": "b"}],
        [{"type": "image", "source": {}}, {"type": "text", "text": "after"}],
        [{"type": "text"}, "junk", None, {"type": None}],
        [{"type": "tool_reference", "tool_name": "x"}],
        {"type": "text", "text": "dict"},
    ):
        g.add(sd.result_text, "resultText", [content], str(content)[:30])
    tools_lines = corpus.lines_of("tools")
    for wanted in (
        ["t-bash"],
        ["t-edit", "t-multi", "t-write", "t-nb"],
        ["t-grep", "t-glob", "nope"],
        ["t-agent"],
        ["t-ps", "t-mon"],
        [],
    ):
        for full in (False, True):
            g.add(read_calls_of, "readCalls", [tools_lines, wanted, full], wanted, full)
    big = [
        corpus.line(corpus.assistant(1, corpus.use("Bash", "big", command="make"))),
        corpus.line(corpus.result(2, ("big", "line\n" * 5000, True))),
    ]
    for full in (False, True):
        g.add(read_calls_of, "readCalls", [big, ["big"], full], "big output", full)
    g.add(
        read_calls_of,
        "readCalls",
        [[*tools_lines, "{", "[]", *tools_lines[:2]], ["t-bash", "t-edit"], False],
        "damaged and repeated",
    )
    for name, lines in corpus.subagent_lines().items():
        g.add(report_of_lines, "reportOf", [lines], name)
    g.add(
        report_of_lines,
        "reportOf",
        [
            [
                corpus.line(corpus.assistant(1, corpus.text_block("one"))),
                corpus.line(corpus.assistant(2, corpus.text_block("two"), corpus.text_block("  "))),
            ]
        ],
        "last text",
    )
    handback = [
        corpus.line(corpus.assistant(1, corpus.use("SubagentHandback", "h", message="first"))),
        corpus.line(corpus.assistant(2, corpus.text_block("after"))),
    ]
    g.add(report_of_lines, "reportOf", [handback], "handback wins")
    g.add(report_of_lines, "reportOf", [[]], "empty")
    g.add(
        report_of_lines,
        "reportOf",
        [[corpus.line(corpus.assistant(1, corpus.use("SubagentHandback", "h")))]],
        "handback without message",
    )
    return g


def read_calls_of(lines: list[str], wanted: list[str], full: bool) -> Json:
    found: Json = {}
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "t.jsonl"
        path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
        sd.read_calls(path, wanted, full, found)
    return found


def report_of_lines(lines: list[str]) -> str:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "t.jsonl"
        path.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))
        return sd.report_of(path)


# --- history.json -----------------------------------------------------------------------------


def history_cases() -> Golden:
    g = Golden("core/history.js")
    for cwd in (
        "/home/tester/work/app",
        "C:\\Users\\tester\\proj",
        "/home/tester/my project (2)/x.y",
        "/",
        "",
        "caf\u00e9/\U0001f600",
        "already-dashed--name",
        "/home/tester/.hidden/_under_",
    ):
        g.add(lambda c: sd.project_folder(c).name, "projectName", [cwd], cwd)
    size = 400
    transcripts = {
        "small": [
            *corpus.lines_of("simple"),
            corpus.line({"type": "last-prompt", "lastPrompt": "Add a retry to the fetcher"}),
        ],
        "titled": [corpus.line(r) for r in corpus.TRANSCRIPTS["titles"]],
        "long": [corpus.line(corpus.prompt(f"prompt number {n} " + "x" * 60, n, f"u{n}")) for n in range(30)]
        + [
            corpus.line({"type": "custom-title", "customTitle": "Late name"}),
            corpus.line({"type": "last-prompt", "lastPrompt": "the last thing\nsecond line"}),
        ],
        "commands": [
            corpus.line(corpus.prompt("<command-name>/clear</command-name>", 1)),
            corpus.line(corpus.prompt("<command-name>/review</command-name><command-args>x</command-args>", 2)),
        ],
        "accents": [
            corpus.line(corpus.prompt("caf\u00e9 " * 120, 1, "u1")),
            corpus.line({"type": "last-prompt", "lastPrompt": "\U0001f600" * 50}),
        ],
        "damaged": corpus.damaged(),
        "empty": [],
        "no prompt": [corpus.line({"type": "summary"})],
    }
    with patched(SAMPLE_BYTES=size):
        for name, lines in transcripts.items():
            raw = ("\n".join(lines) + ("\n" if lines else "")).encode("utf-8")
            head = raw[:size].decode("utf-8", "replace")
            tail = raw[max(0, len(raw) - size) :].decode("utf-8", "replace")
            g.add(lambda _h, _t, raw_=raw: sample_of(raw_), "describeTranscript", [head, tail], name, len(raw))
    return g


def sample_of(raw: bytes) -> Json:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "t.jsonl"
        path.write_bytes(raw)
        return sd.sample(path)


# --- plans.json -------------------------------------------------------------------------------

HEADINGS = [
    ("# Title\n\nbody", "plans/2026-12-01-add-retry.md"),
    ("no heading here\n", "plans/2026-12-01-add-retry.md"),
    ("no heading here\n", "plans/2026-12-01-add-retry"),
    ("no heading here\n", "plans/no-date-here.md"),
    ("## sub\n# Later title  \n", "plans/x.md"),
    ("#NoSpace\n# Real one\n", "plans/x.md"),
    ("\n\n#  spaced  \n", "plans/x.md"),
    ("# \n# second", "plans/x.md"),
    ("", "plans/2026-12-01-a-b-c.md"),
    ("", "plans/2026-12-01-.md"),
    ("", "plans/.md"),
    ("", "plans/a.b.c.md"),
    ("", "x/2026-1-1-short-date.md"),
    ("", "2026-12-01-bare.md"),
    ("# caf\u00e9 \U0001f600\r\nbody", "plans/x.md"),
    ("body\u2028# After separator", "plans/x.md"),
]
QUESTION_TEXTS = [
    "",
    "no questions\n",
    "[NEEDS CLARIFICATION: Which database?]\n",
    "  [NEEDS CLARIFICATION: indented]\n",
    "> [NEEDS CLARIFICATION: quoted]\n",
    "> > [NEEDS CLARIFICATION: twice quoted]\n",
    "- [NEEDS CLARIFICATION: bullet]\n",
    "* [NEEDS CLARIFICATION: star]\n",
    "+ [NEEDS CLARIFICATION: plus]\n",
    "1. [NEEDS CLARIFICATION: numbered]\n",
    "2) [NEEDS CLARIFICATION: paren]\n",
    "- [ ] [NEEDS CLARIFICATION: task box]\n",
    "- [x] [NEEDS CLARIFICATION: ticked box]\n",
    "-[NEEDS CLARIFICATION: no space]\n",
    "text before [NEEDS CLARIFICATION: mid line]\n",
    "`[NEEDS CLARIFICATION: in a code span]`\n",
    "```\n[NEEDS CLARIFICATION: fenced]\n```\n[NEEDS CLARIFICATION: after the fence]\n",
    "~~~\n[NEEDS CLARIFICATION: tilde fenced]\n~~~\n",
    "```\n~~~\n[NEEDS CLARIFICATION: inside mixed fences]\n~~~\n```\n",
    "```\nnever closed\n[NEEDS CLARIFICATION: still fenced]\n",
    "[NEEDS CLARIFICATION: spans\nseveral   lines\n  of text]\n",
    "[NEEDS CLARIFICATION: has [a link](x) and [more [nested]] brackets]\n",
    "[NEEDS CLARIFICATION: never closes\nand more text\n",
    "[NEEDS CLARIFICATION: one] [NEEDS CLARIFICATION: two on a line]\n",
    "[NEEDS CLARIFICATION: first]\ntext\n[NEEDS CLARIFICATION: second]\n",
    "[NEEDS CLARIFICATION:]\n",
    "[NEEDS CLARIFICATION:    ]\n",
    "[needs clarification: lower case]\n",
    "[NEEDS CLARIFICATION : space before colon]\n",
    "\t[NEEDS CLARIFICATION: tab indented]\n",
    "[NEEDS CLARIFICATION: caf\u00e9 \U0001f600 \u00e9]\n",
    "\U0001f600 [NEEDS CLARIFICATION: after emoji]\n[NEEDS CLARIFICATION: real \U0001f600]\n",
    "[NEEDS CLARIFICATION: a]\r\n[NEEDS CLARIFICATION: b]\r\n",
    "[NEEDS CLARIFICATION: a]\u2028[NEEDS CLARIFICATION: b]\n",
    "   ```\n[NEEDS CLARIFICATION: indented fence]\n   ```\n",
    "[NEEDS CLARIFICATION: x]]\n",
    "[NEEDS CLARIFICATION: ] ]\n",
    "# Plan\n\n## Open questions\n\n- [NEEDS CLARIFICATION: First?]\n- [NEEDS CLARIFICATION: Second?]\n\n```md\n[NEEDS CLARIFICATION: example]\n```\n",
]
COMMIT_LOGS = [
    "",
    "\x011766138400\nA\tplans/a.md\n",
    "\x011766138400\nM\tplans/a.md\n\x011766000000\nA\tplans/a.md\n",
    "\x011766200000\nM\tplans/a.md\nM\tplans/b.md\n\x011766100000\nR100\tplans/old.md\tplans/a.md\n\x011766000000\nA\tplans/old.md\nA\tplans/b.md\n",
    "\x011766200000\nD\tplans/gone.md\n\x011766000000\nA\tplans/gone.md\n",
    "\x011766200000\nR090\tplans/b.md\tplans/c.md\n\x011766150000\nR090\tplans/a.md\tplans/b.md\n\x011766100000\nA\tplans/a.md\n",
    "\x011766200000\n\n\x011766100000\nA\tplans/a.md\n",
    "\x011766200000\nM\tplans/with space.md\n\x011766100000\nA\tplans/with space.md\n",
    "\x011766200000.5\nM\tplans/a.md\n\x011766100000\nA\tplans/a.md\n",
    "\x011766200000\nM\tplans/a.md\nM\tplans/a.md\n",
    "\x011766200000\nA\tplans/a.md",
]
ZONES = (0, 120, -300, 330, -570, 840)
DAY_CASES = [None, "2026-12-01", "2026-12-18", "2026-12-19", "2026-12-20", "2027-01-01"]
TIME_CASES: list[list[float] | None] = [
    None,
    [1_766_138_400, 1_766_138_400],
    [1_766_100_000, 1_766_200_000],
    [1_766_000_000, 1_766_020_000],
    [1_766_188_800, 1_766_188_800],
    [1_766_102_400, 1_766_102_460],
]
PLAN_FILES = "/home/tester/work/app/plans"
ROWS: list[Json] = [
    {
        "path": f"{PLAN_FILES}/2026-12-01-add-retry.md",
        "status": "in-progress",
        "title": "Add a retry",
        "updated": "2026-12-20",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-02-cache.md",
        "status": "planned",
        "title": "",
        "updated": "2026-12-18",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-03-blocked-thing.md",
        "status": "blocked on the API",
        "title": "Blocked",
        "updated": "2026-12-19",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-04-blocked-two.md",
        "status": "blocked",
        "title": "Blocked again",
        "updated": "",
        "where": "store",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-05-idea-one.md",
        "status": "idea",
        "title": "Idea one",
        "updated": "2026-12-17",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-06-idea-two.md",
        "status": "idea",
        "title": "Idea two",
        "updated": "2026-12-19",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-07-idea-three.md",
        "status": "idea",
        "title": "Idea three",
        "updated": "2026-12-18",
        "where": "repo",
    },
    {"path": f"{PLAN_FILES}/notes.md", "status": "idea", "title": "", "where": "repo"},
    {
        "path": f"{PLAN_FILES}/2026-11-01-done.md",
        "status": "landed",
        "title": "Done",
        "updated": "2026-11-05",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-11-02-gave-up.md",
        "status": "abandoned",
        "title": "Gave up",
        "updated": "2026-11-06",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-11-03-replaced.md",
        "status": "superseded by 2026-12-01-add-retry",
        "title": "",
        "updated": "2026-12-10",
        "where": "repo",
    },
    {
        "path": "/elsewhere/plans/2026-12-08-unscoped.md",
        "status": "in-progress",
        "title": "Unscoped",
        "updated": "2026-12-20",
        "where": "unscoped",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-09-no-status.md",
        "status": "",
        "title": "No status",
        "updated": "2026-12-20",
        "where": "repo",
    },
    {"path": f"{PLAN_FILES}/2026-12-10-null-status.md", "status": None, "title": "Null status", "where": "repo"},
    {
        "path": f"{PLAN_FILES}/2026-12-11-weird-status.md",
        "status": "someday",
        "title": "Weird",
        "updated": "2026-12-11",
        "where": "repo",
    },
    {
        "path": f"{PLAN_FILES}/2026-12-12-ready.md",
        "status": "in-progress",
        "title": "Ready to go",
        "updated": "2026-12-20",
    },
]
PLAN_TEXTS = {
    ROWS[0]["path"]: "# Add a retry\n\n[NEEDS CLARIFICATION: How many times?]\n",
    ROWS[1]["path"]: "# The cache plan\n\n- [NEEDS CLARIFICATION: Which cache?]\n- [NEEDS CLARIFICATION: How big?]\n",
    ROWS[4]["path"]: "# Idea one\n",
    ROWS[7]["path"]: "no heading\n[NEEDS CLARIFICATION: Why?]\n",
    ROWS[15]["path"]: "# Ready\n",
}


def info_for(rng: random.Random) -> Json:
    """Commit times, file texts and heads for the rows, with some of each left out."""
    times: Json = {}
    for row in ROWS:
        roll = rng.random()
        if roll < 0.3:
            continue
        first = 1_765_000_000 + rng.randrange(1_000_000)
        times[row["path"]] = [first, first + rng.randrange(1_000_000)]
    heads = {row["path"]: f"# Head of {Path(row['path']).stem}\n" for row in ROWS[::2]}
    return {"times": times, "texts": PLAN_TEXTS, "heads": heads}


def rows_with(info: Json, zone: int, function: Callable[[], Any]) -> Any:
    times = {path: tuple(pair) for path, pair in info["times"].items()}
    with patched(
        times_of=lambda path, _known: times.get(Path(path).as_posix()),
        plan_questions=lambda path: sd.open_questions(info["texts"][path]) if path in info["texts"] else [],
        plan_title=lambda path: sd.heading(info["heads"].get(path, ""), path),
        clock_time=fixed_zone(zone),
    ):
        return function()


EMPTY_INFO: Json = {"times": {}, "texts": {}, "heads": {}}
RETIRED = [
    {"file": "2026-10-01-a.md", "title": "A", "status": "landed", "finished": "2026-10-02 10:00"},
    {"file": "2026-10-03-b.md", "title": "B", "status": "retired", "finished": None},
    {"file": "2026-12-19-c.md", "title": "C", "status": "abandoned", "finished": "2026-12-19 08:00"},
]
APP = "/home/tester/work/app"
ENTRIES: list[Json] = [
    {"root": APP, "path": "plans/2026-12-01-x.md", "sha": "abc1234", "status": "landed", "deleted": "2026-12-10 09:00"},
    {"root": APP, "path": "plans/2026-12-02-y.md", "sha": "abc1235", "status": "idea", "deleted": "2026-12-11 09:00"},
    {
        "root": APP,
        "path": "plans/2026-12-03-z.md",
        "sha": "abc1236",
        "status": "superseded by q",
        "deleted": "2026-12-12",
    },
    {"root": APP, "path": "plans/2026-12-04-w.md", "sha": "abc1237", "status": None},
    {"root": APP, "path": "plans/2026-12-05-v.md", "sha": "abc1238"},
    {"root": APP, "path": "plans/2026-12-06-u.md", "sha": "abc1239", "status": "abandoned", "deleted": None},
]


def plan_rows_with(rows: list[Json], limit: int, info: Json, zone: int) -> Json:
    return rows_with(info, zone, lambda: sd.plan_rows(rows, limit))


def finished_with(rows: list[Json], retired: list[Json], info: Json, zone: int) -> list[Json]:
    return rows_with(info, zone, lambda: sd.finished_plans(rows, retired))


def created_with(day: str | None, pair: list[float] | None, zone: int) -> str | None:
    return with_zone(zone, lambda: sd.created_at(day, tuple(pair) if pair else None))


def updated_with(day: str | None, pair: list[float] | None, zone: int) -> str | None:
    return with_zone(zone, lambda: sd.updated_at(day, tuple(pair) if pair else None))


def commit_times_of(log: str) -> Json:
    return {key: list(value) for key, value in sd.commit_times(log).items()}


def clock_cases(g: Golden) -> None:
    for log in COMMIT_LOGS:
        g.add(commit_times_of, "commitTimes", [log], log[:40])
    for zone in ZONES:
        for stamp in (0, 1_766_138_400, 1_766_188_799, 1_766_188_800, 1_700_000_000.5):
            g.add(lambda s, z: fixed_zone(z)(s), "clockTime", [stamp, zone], stamp, zone)
    for zone in (0, 120, -300):
        for day in DAY_CASES:
            for pair in TIME_CASES:
                g.add(created_with, "createdAt", [day, pair, zone], day, pair, zone)
                g.add(updated_with, "updatedAt", [day, pair, zone], day, pair, zone)


def row_cases(g: Golden) -> None:
    rng = random.Random(SEED + 2)
    for limit in (0, 1, 2, 8):
        for zone in (0, 120):
            info = info_for(rng)
            g.add(plan_rows_with, "planRows", [ROWS, limit, info, zone], limit, zone)
            g.add(plan_rows_with, "planRows", [ROWS[:6], limit, info, zone], "few", limit)
    g.add(plan_rows_with, "planRows", [[], 8, EMPTY_INFO, 0], "none")
    for zone in (0, 120):
        info = info_for(rng)
        g.add(finished_with, "finishedPlans", [ROWS, RETIRED, info, zone], zone)
        g.add(finished_with, "finishedPlans", [ROWS, [], info, zone], "no retired", zone)
        g.add(finished_with, "finishedPlans", [[], RETIRED, info, zone], "no rows", zone)
    many = [
        {"file": f"p{n}.md", "title": f"P{n}", "status": "landed", "finished": f"2026-11-{n + 1:02d} 10:00"}
        for n in range(12)
    ]
    g.add(finished_with, "finishedPlans", [[], many, EMPTY_INFO, 0], "more than shown")


def retired_cases(g: Golden) -> None:
    for entry in ENTRIES:
        for shown in ("# Retired title\nbody", "", "no heading"):
            for pair in (None, [1_766_000_000, 1_766_150_000]):
                key = f"{entry['root']}/{entry['path']}"
                info = {"times": {key: pair} if pair else {}, "shown": shown}
                g.add(retired_with, "retiredPlan", [entry, info, 120], entry.get("status"), shown[:10], pair)


def plans_cases() -> Golden:
    g = Golden("core/plans.js")
    for text, path in HEADINGS:
        g.add(sd.heading, "heading", [text, path], text[:20], path)
    for status in ("in-progress", "planned", "blocked", "blocked on x", "blocked-ish", "idea", "landed", "", "Blocked"):
        g.add(sd.plan_group, "planGroup", [status], status)
    for text in QUESTION_TEXTS:
        g.add(sd.question_starts, "questionStarts", [text], text[:40])
        g.add(sd.open_questions, "openQuestions", [text], text[:40])
    clock_cases(g)
    row_cases(g)
    retired_cases(g)
    return g


def with_zone(zone: int, function: Callable[[], Any]) -> Any:
    with patched(clock_time=fixed_zone(zone)):
        return function()


def retired_with(entry: Json, info: Json, zone: int) -> Json:
    times = {path: tuple(pair) for path, pair in info["times"].items()}
    with patched(
        times_of=lambda path, _known: times.get(Path(path).as_posix()),
        git=lambda _folder, *_args: info["shown"],
        clock_time=fixed_zone(zone),
    ):
        return sd.retired_plan(entry, {})


# --- the flows, over a folder of invented files ----------------------------------------------

T_NOW = 1_766_138_400
PROJECT = ".claude/projects/-home-tester-work-app"


class World:
    """A folder standing for the home directory: `files` maps a path under it to text, `mtimes` a
    path to its modification time in seconds."""

    def __init__(self, root: Path, files: dict[str, str], mtimes: dict[str, float]) -> None:
        self.root = root
        for name, text in files.items():
            self.write(name, text)
        for name, seconds in mtimes.items():
            self.touch(name, seconds)

    def path(self, name: str) -> Path:
        return self.root / name

    def write(self, name: str, text: str) -> None:
        path = self.path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        _ = path.write_bytes(text.encode("utf-8"))

    def append(self, name: str, text: str) -> None:
        with self.path(name).open("ab") as f:
            _ = f.write(text.encode("utf-8"))

    def touch(self, name: str, seconds: float) -> None:
        os.utime(self.path(name), (seconds, seconds))


@contextlib.contextmanager
def world(files: dict[str, str], mtimes: dict[str, float] | None = None) -> Generator[World]:
    with tempfile.TemporaryDirectory() as tmp:
        folder = World(Path(tmp), files, mtimes or {})
        with patched(
            CACHE=Path(tmp) / ".cache" / "herdr-session-panel",
            CLAUDE_PROJECTS=Path(tmp) / ".claude" / "projects",
            PLAN_CONVEYOR=Path(tmp) / ".agents" / "skills" / "plan-conveyor" / "scripts" / "plans.py",
        ):
            yield folder


def session_files(*, subagents: bool = True, name: str = "tools", sid: str = "s1") -> dict[str, str]:
    files = {f"{PROJECT}/{sid}.jsonl": "\n".join(corpus.lines_of(name)) + "\n"}
    if subagents:
        for sub, lines in corpus.subagent_lines().items():
            files[f"{PROJECT}/{sid}/subagents/{sub}"] = "\n".join(lines) + "\n"
        for sub, meta in corpus.subagent_meta().items():
            files[f"{PROJECT}/{sid}/subagents/{sub.removesuffix('.jsonl')}.meta.json"] = (
                meta if isinstance(meta, str) else json.dumps(meta)
            )
    return files


def run_load_steps(files: dict[str, str], steps: list[Json]) -> list[Json]:
    states: list[Json] = []
    with world(files) as folder:
        for step in steps:
            if "write" in step:
                folder.write(*step["write"])
            elif "append" in step:
                folder.append(*step["append"])
            elif "load" in step:
                states.append(jsonable(sd.load(folder.path(step["load"]))))
            elif "cache" in step:
                stem, how = step["cache"]
                cache = sd.CACHE / f"{stem}.json"
                if how == "drop":
                    cache.unlink(missing_ok=True)
                elif how == "garbage":
                    cache.write_text("{ not json", encoding="utf-8")
                elif how == "old-version":
                    kept = json.loads(cache.read_text(encoding="utf-8"))
                    kept["version"] = sd.CACHE_VERSION - 1
                    cache.write_text(json.dumps(kept), encoding="utf-8")
                elif how == "no-version":
                    cache.write_text("{}", encoding="utf-8")
    return states


def load_flow_cases() -> Golden:
    g = Golden("flows/transcripts.js")
    transcript = f"{PROJECT}/s1.jsonl"
    tools = corpus.lines_of("tools")
    first, rest = split_at(tools, 0.4)
    simple = corpus.lines_of("simple")
    damaged = corpus.damaged()
    partial = '{"type": "user", "timestamp": "2026-12-19T10:00:09.000Z", "message": {"content": "half'
    scenarios: dict[str, tuple[dict[str, str], list[Json]]] = {
        "one read": (session_files(), [{"load": transcript}]),
        "no subagents": (session_files(subagents=False, name="simple"), [{"load": transcript}]),
        "grows between reads": (
            {transcript: "\n".join(first) + "\n"},
            [
                {"load": transcript},
                {"append": [transcript, "\n".join(rest) + "\n"]},
                {"load": transcript},
                {"load": transcript},
            ],
        ),
        "a line half written": (
            {transcript: "\n".join(simple[:2]) + "\n" + partial},
            [
                {"load": transcript},
                {"append": [transcript, '"}}\n']},
                {"load": transcript},
            ],
        ),
        "a file with no line break yet": ({transcript: partial}, [{"load": transcript}, {"load": transcript}]),
        "empty file": ({transcript: ""}, [{"load": transcript}]),
        "rewritten shorter": (
            {transcript: "\n".join(tools) + "\n"},
            [{"load": transcript}, {"write": [transcript, "\n".join(simple) + "\n"]}, {"load": transcript}],
        ),
        "rewritten as something else of the same length": (
            {transcript: "\n".join(simple) + "\n"},
            [
                {"load": transcript},
                {"write": [transcript, "\n".join(simple).replace("retry", "RETRY") + "\n"]},
                {"load": transcript},
            ],
        ),
        "damaged lines": ({transcript: "\n".join(damaged) + "\n"}, [{"load": transcript}]),
        "a cache that is garbage": (
            {transcript: "\n".join(simple) + "\n"},
            [{"load": transcript}, {"cache": ["s1", "garbage"]}, {"load": transcript}],
        ),
        "a cache of an older version": (
            {transcript: "\n".join(simple) + "\n"},
            [
                {"load": transcript},
                {"cache": ["s1", "old-version"]},
                {"append": [transcript, simple[1] + "\n"]},
                {"load": transcript},
            ],
        ),
        "a cache without a version": (
            {transcript: "\n".join(simple) + "\n"},
            [{"load": transcript}, {"cache": ["s1", "no-version"]}, {"load": transcript}],
        ),
        "a cache that was dropped": (
            {transcript: "\n".join(simple) + "\n"},
            [{"load": transcript}, {"cache": ["s1", "drop"]}, {"load": transcript}],
        ),
        "subagent grows": (
            session_files(),
            [
                {"load": transcript},
                {
                    "append": [
                        f"{PROJECT}/s1/subagents/agent-watch.jsonl",
                        corpus.line(corpus.assistant(33, corpus.text_block("done"), msg="bm3", stop="end_turn")) + "\n",
                    ]
                },
                {"load": transcript},
                {
                    "write": [
                        f"{PROJECT}/s1/subagents/agent-watch.meta.json",
                        json.dumps(
                            {
                                "toolUseId": "t-flow",
                                "agentType": "watcher",
                                "requestShape": "background",
                                "finished": True,
                            }
                        ),
                    ]
                },
                {"load": transcript},
            ],
        ),
        "subagent meta appears later": (
            {**{k: v for k, v in session_files().items() if not k.endswith(".meta.json")}},
            [
                {"load": transcript},
                {
                    "write": [
                        f"{PROJECT}/s1/subagents/agent-explore.meta.json",
                        json.dumps({"toolUseId": "t-agent", "agentType": "Explore"}),
                    ]
                },
                {"load": transcript},
            ],
        ),
        "a new subagent file": (
            session_files(),
            [
                {"load": transcript},
                {
                    "write": [
                        f"{PROJECT}/s1/subagents/agent-late.jsonl",
                        corpus.line(corpus.prompt("late", 70, "lu1", isSidechain=True)) + "\n",
                    ]
                },
                {"load": transcript},
            ],
        ),
        "unicode across the offset": (
            {
                transcript: "\n".join(
                    [
                        corpus.line(corpus.prompt("caf\u00e9 \U0001f600 \u00e9\u00e9", 1, "u1")),
                        corpus.line(corpus.assistant(2, corpus.text_block("na\u00efve \U0001f600"))),
                    ]
                )
                + "\n"
            },
            [
                {"load": transcript},
                {"append": [transcript, corpus.line(corpus.prompt("\u00e9\u00e8 \U0001f600 again", 3, "u2")) + "\n"]},
                {"load": transcript},
            ],
        ),
    }
    for name, (files, steps) in scenarios.items():
        expect = run_load_steps(files, steps)
        for fn in ("loadFlow", "loadFlowKept"):
            g.cases.append({"name": f"{fn} {name}", "fn": fn, "args": jsonable([files, steps]), "expect": expect})
    rng = random.Random(SEED + 3)
    for _ in range(12):
        lines = corpus.random_transcript(rng, rng.randrange(2, 9))
        cut = rng.randrange(1, len(lines))
        files = {transcript: "\n".join(lines[:cut]) + "\n"}
        steps = [{"load": transcript}, {"append": [transcript, "\n".join(lines[cut:]) + "\n"]}, {"load": transcript}]
        expect = run_load_steps(files, steps)
        for fn in ("loadFlow", "loadFlowKept"):
            g.cases.append({"name": f"{fn} random {cut}", "fn": fn, "args": jsonable([files, steps]), "expect": expect})
    return g


def capture(function: Callable[..., int], *args: Any) -> Json:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        function(*args)
    return json.loads(out.getvalue().strip().splitlines()[-1])


def call_flow_cases() -> Golden:
    g = Golden("flows/calls.js")
    files = session_files()
    ids = [
        "t-bash",
        "t-edit",
        "t-multi",
        "t-write",
        "t-nb",
        "t-grep",
        "t-agent",
        "t-task",
        "t-flow",
        "t-ps",
        "t-mon",
        "t-ask",
        "t-mcp",
        "nope",
    ]
    asks: list[tuple[str, list[str], bool]] = [
        ("shell", ["t-bash", "t-ps"], False),
        ("edits", ["t-edit", "t-multi", "t-write", "t-nb"], False),
        ("edits in full", ["t-edit", "t-multi", "t-write", "t-nb"], True),
        ("subagent calls", ["t-agent", "t-task", "t-flow"], False),
        ("subagent calls in full", ["t-agent"], True),
        ("a call that is not there", ["nope"], False),
        ("some there, some not", ["t-bash", "nope", "t-grep"], False),
        ("every call", ids, False),
        ("order asked", ["t-grep", "t-bash", "t-ask"], False),
        ("none asked", [], False),
        ("a call of a subagent", ["g1", "g2", "h1"], False),
        ("a subagent's own call among the main ones", ["g1", "t-bash", "r1"], True),
    ]
    for name, wanted, full in asks:
        for sid in ("s1", "nope"):
            with world(files) as folder:
                args = SimpleNamespace(id=sid, call=wanted, full=full)
                expect = capture(sd.cmd_call, args)
                _ = folder
            g.cases.append(
                {
                    "name": f"callFlow {name} {sid}",
                    "fn": "callFlow",
                    "args": jsonable([files, sid, wanted, full]),
                    "expect": jsonable(expect),
                }
            )
    big = {
        f"{PROJECT}/s1.jsonl": "\n".join(
            [
                corpus.line(
                    corpus.assistant(
                        1,
                        corpus.use("Bash", "big", command="make"),
                        corpus.use("Edit", "bigedit", file_path="/w/a", old_string="x\n" * 300, new_string="y\n" * 300),
                    )
                ),
                corpus.line(corpus.result(2, ("big", "line\n" * 6000, False), ("bigedit", "ok", False))),
            ]
        )
        + "\n"
    }
    for full in (False, True):
        with world(big):
            expect = capture(sd.cmd_call, SimpleNamespace(id="s1", call=["big", "bigedit"], full=full))
        g.cases.append(
            {
                "name": f"callFlow big output full={full}",
                "fn": "callFlow",
                "args": jsonable([big, "s1", ["big", "bigedit"], full]),
                "expect": jsonable(expect),
            }
        )
    return g


def run_session(files: dict[str, str], request: Json, env: Json) -> Json:
    """`cmd_session` over invented files, with git, the toolchains and the process table scripted."""
    records = list(env.get("sessions", []))
    parents = {int(pid): int(parent) for pid, parent in env.get("parents", {}).items()}
    boot = env.get("bootSeconds", 0)
    alive = [
        r
        for r in records
        if int(r["pid"]) in parents and (not r.get("startedAt") or r["startedAt"] / 1000 >= boot - 60)
    ]

    def descends(pid: int, ancestor: int, table: dict[int, int]) -> bool:
        seen: set[int] = set()
        while pid and pid not in seen:
            if pid == ancestor:
                return True
            seen.add(pid)
            pid = table.get(pid, 0)
        return False

    stub = SimpleNamespace(running_claude_sessions=lambda: alive, parent_pids=lambda: parents, descends_from=descends)

    def fake_run(command: tuple[str, ...], **_kw: Any) -> Any:
        return SimpleNamespace(stdout="")

    with world(files, env.get("mtimes")) as folder:
        args = SimpleNamespace(
            pid=request.get("pid"),
            id=request.get("id"),
            transcript=str(folder.path(request["transcript"])) if request.get("transcript") else None,
            limit=request.get("limit", 50),
            known=request.get("known"),
        )
        git_answers = env.get("git", {})
        with (
            patched(
                herdr_sessions=lambda: stub,
                git=lambda _folder, *a: git_answers.get("status" if a[0] == "status" else "diff", ""),
                time=SimpleNamespace(time=lambda: env.get("now", T_NOW)),
            ),
            mock.patch.object(subprocess, "run", fake_run),
        ):
            return capture(sd.cmd_session, args)


def session_flow_cases() -> Golden:
    g = Golden("flows/sessions.js")
    files = session_files()
    shell = {"101": 100, "102": 101, "103": 102, "300": 1}
    sessions = [
        {"pid": 103, "sessionId": "s1", "status": "busy", "updatedAt": 5, "startedAt": 1_766_100_000_000},
        {"pid": 104, "sessionId": "s2", "status": "idle", "updatedAt": 1},
        {"pid": 300, "sessionId": "s1", "status": "idle", "updatedAt": 2},
        {"pid": 999, "sessionId": "gone", "status": "busy", "updatedAt": 1},
    ]
    parents = {**shell, "104": 101, "100": 1, "1": 0}
    status_text = (
        "# branch.oid abc\n# branch.head main\n# branch.ab +1 -0\n1 .M N... 100644 100644 100644 a b src/a.py\n"
    )
    base_env: Json = {
        "sessions": sessions,
        "parents": parents,
        "bootSeconds": 1_766_000_000,
        "now": T_NOW,
        "git": {"status": status_text, "diff": " 1 file changed, 3 insertions(+), 1 deletion(-)\n"},
    }
    saved = {
        ".cache/claude-status/s1.json": json.dumps(
            {
                "cost": {"total_cost_usd": 4.2, "total_api_duration_ms": 61500, "total_duration_ms": 125000},
                "context_window": {"used_percentage": 31, "total_input_tokens": 312000},
                "rate_limits": {"five_hour": {"used_percentage": 38.4, "resets_at": T_NOW + 600}},
                "effort": {"level": "high"},
                "fast_mode": True,
            }
        ),
        ".cache/claude-status/other.json": json.dumps(
            {"rate_limits": {"seven_day": {"used_percentage": 61.5, "resets_at": T_NOW + 90000}}}
        ),
    }
    requests: list[tuple[str, dict[str, str], Json, Json]] = [
        ("by id", files, {"id": "s1"}, base_env),
        ("by id, limited", files, {"id": "s1", "limit": 1}, base_env),
        ("by id, all turns", files, {"id": "s1", "limit": 0}, base_env),
        ("by pid under the shell", files, {"pid": 101}, base_env),
        ("by pid, the newest of two", files, {"pid": 300}, base_env),
        ("by pid with no session under it", files, {"pid": 100}, base_env),
        ("by a pid that is not running", files, {"pid": 4242}, base_env),
        ("by pid whose transcript is missing", files, {"pid": 104}, base_env),
        ("by transcript path", files, {"transcript": f"{PROJECT}/s1.jsonl"}, base_env),
        ("a transcript that is not there", files, {"id": "nope"}, base_env),
        ("a transcript path that is not there", files, {"transcript": f"{PROJECT}/zz.jsonl"}, base_env),
        ("with a saved status line input and limits", {**files, **saved}, {"id": "s1"}, base_env),
        (
            "saved input of another session only",
            {**files, ".cache/claude-status/other.json": saved[".cache/claude-status/other.json"]},
            {"id": "s1"},
            base_env,
        ),
        ("an expired window", {**files, **saved}, {"id": "s1"}, {**base_env, "now": T_NOW + 100000}),
        ("a clean repo", files, {"id": "s1"}, {**base_env, "git": {"status": "# branch.head main\n", "diff": ""}}),
        ("no repo", files, {"id": "s1"}, {**base_env, "git": {}}),
        ("a simple session", session_files(subagents=False, name="simple"), {"id": "s1"}, base_env),
        ("the models session", session_files(subagents=False, name="models"), {"id": "s1"}, base_env),
        ("the queued session", session_files(subagents=False, name="queued"), {"id": "s1"}, base_env),
        ("a damaged session", {f"{PROJECT}/s1.jsonl": "\n".join(corpus.damaged()) + "\n"}, {"id": "s1"}, base_env),
        ("an empty session", {f"{PROJECT}/s1.jsonl": ""}, {"id": "s1"}, base_env),
    ]
    for name, those_files, request, env in requests:
        expect = run_session(those_files, request, env)
        g.cases.append(
            {
                "name": f"sessionFlow {name}",
                "fn": "sessionFlow",
                "args": jsonable([those_files, request, env]),
                "expect": jsonable(expect),
            }
        )
    # An unchanged session is only said to be: the stamp of the first answer asks for it.
    first = run_session(files, {"id": "s1"}, base_env)
    for name, request in (
        ("the same stamp", {"id": "s1", "known": first["stamp"]}),
        ("another stamp", {"id": "s1", "known": "12:s1:50:0:0:0"}),
    ):
        expect = run_session(files, request, base_env)
        g.cases.append(
            {
                "name": f"sessionFlow {name}",
                "fn": "sessionFlow",
                "args": jsonable([files, request, base_env]),
                "expect": jsonable(expect),
            }
        )
    return g


def history_flow_cases() -> Golden:
    g = Golden("flows/history.js")
    cwd = "/home/tester/work/app"
    files: dict[str, str] = {}
    mtimes: dict[str, float] = {}
    for n, (name, text) in enumerate(
        {
            "a1": "\n".join(corpus.lines_of("simple")) + "\n",
            "b2": "\n".join(corpus.lines_of("titles")) + "\n",
            "c3": "\n".join(corpus.damaged()) + "\n",
            "d4": "",
            "e5": "\n".join(corpus.lines_of("replies")) + "\n",
        }.items()
    ):
        files[f"{PROJECT}/{name}.jsonl"] = text
        mtimes[f"{PROJECT}/{name}.jsonl"] = 1_766_000_000 + n * 1000.5
    files[f"{PROJECT}/notes.txt"] = "not a transcript"
    files[f"{PROJECT}/a1/subagents/x.jsonl"] = "not listed"
    for limit in (0, 1, 3, 30):
        for running in ([], ["b2", "zz"], ["a1", "b2", "c3", "d4", "e5"]):
            with world(files, mtimes), patched(SAMPLE_BYTES=400):
                expect = sd.history(cwd, limit, set(running))
            g.cases.append(
                {
                    "name": f"historyFlow limit {limit} running {len(running)}",
                    "fn": "historyFlow",
                    "args": jsonable([files, mtimes, cwd, limit, running]),
                    "expect": jsonable(expect),
                }
            )
    with world({}), patched(SAMPLE_BYTES=400):
        expect = sd.history(cwd, 30, set())
    g.cases.append(
        {
            "name": "historyFlow a folder with no sessions",
            "fn": "historyFlow",
            "args": [{}, {}, cwd, 30, []],
            "expect": jsonable(expect),
        }
    )
    return g


def run_plans(files: dict[str, str], script: Json, request: Json) -> Json:
    """`cmd_plans` over invented files, with git and plan-conveyor scripted by their arguments."""

    def fake_run(command: list[str], **_kw: Any) -> Any:
        return SimpleNamespace(stdout=script.get("plans", {}).get(" ".join(command[2:]), ""), returncode=0)

    git_script = script.get("git", {})

    def remap(path: str) -> Path:
        return folder.root / path.removeprefix(f"{VHOME}/")

    def questions(path: str) -> list[str]:
        try:
            with remap(path).open("rb") as f:
                return sd.open_questions(f.read(sd.PLAN_BYTES).decode("utf-8", "replace"))
        except OSError:
            return []

    def title(path: str) -> str:
        try:
            with remap(path).open("rb") as f:
                head = f.read(4096).decode("utf-8", "replace")
        except OSError:
            head = ""
        return sd.heading(head, path)

    with world(files) as folder:
        for path, text in request.get("texts", {}).items():
            folder.write(path.removeprefix(f"{VHOME}/"), text)
        with (
            patched(
                plan_questions=questions,
                plan_title=title,
                git=lambda folder_, *a: git_script.get(f"{Path(str(folder_)).as_posix()}|{' '.join(a)}", ""),
                clock_time=fixed_zone(request.get("zone", 0)),
                time=SimpleNamespace(time=lambda: request.get("now", T_NOW)),
            ),
            mock.patch.object(subprocess, "run", fake_run),
        ):
            return capture(sd.cmd_plans, SimpleNamespace(cwd=request["cwd"], limit=request.get("limit", 8)))


def plans_flow_cases() -> Golden:
    g = Golden("flows/plans.js")
    cwd = "/home/tester/work/app"
    installed = {".agents/skills/plan-conveyor/scripts/plans.py": ""}
    listed = [
        {
            "path": f"{cwd}/plans/2026-12-01-add-retry.md",
            "status": "in-progress",
            "title": "Add a retry",
            "updated": "2026-12-20",
            "where": "repo",
        },
        {
            "path": f"{cwd}/plans/2026-12-02-cache.md",
            "status": "planned",
            "title": "",
            "updated": "2026-12-18",
            "where": "repo",
        },
        {
            "path": f"{cwd}/plans/2026-12-05-idea.md",
            "status": "idea",
            "title": "An idea",
            "updated": "2026-12-17",
            "where": "repo",
        },
        {
            "path": f"{cwd}/plans/2026-12-06-idea-two.md",
            "status": "idea",
            "title": "Another idea",
            "updated": "2026-12-19",
            "where": "repo",
        },
        {
            "path": f"{cwd}/plans/2026-11-01-done.md",
            "status": "landed",
            "title": "Done",
            "updated": "2026-11-05",
            "where": "repo",
        },
        {"path": "/other/plans/x.md", "status": "planned", "title": "Not here", "where": "unscoped"},
    ]
    texts = {
        f"{cwd}/plans/2026-12-01-add-retry.md": "# Add a retry\n\n[NEEDS CLARIFICATION: How many times?]\n",
        f"{cwd}/plans/2026-12-02-cache.md": "# The cache\n\n- [NEEDS CLARIFICATION: Which?]\n",
    }
    log = "\x011766200000\nM\t2026-12-01-add-retry.md\n\x011766100000\nA\t2026-12-01-add-retry.md\nA\t2026-12-02-cache.md\n"
    archive = [
        {
            "root": cwd,
            "path": "plans/2026-10-01-old.md",
            "sha": "aa11",
            "status": "landed",
            "deleted": "2026-10-09 12:00",
        },
        {"root": cwd, "path": "plans/2026-10-02-moved.md", "sha": "bb22", "status": "landed", "live": "elsewhere/x.md"},
        {
            "root": cwd,
            "path": "plans/2026-10-03-kept.md",
            "sha": "cc33",
            "status": "idea",
            "deleted": "2026-10-10 12:00",
        },
        {"root": cwd, "path": "plans/2026-10-04-nosha.md"},
    ]
    script: Json = {
        "plans": {
            f"list --all --limit 0 --scope repo --path {cwd} --json": json.dumps(listed),
            f"archive --path {cwd} --limit 8 --json": json.dumps(archive),
        },
        "git": {
            f"{cwd}/plans|log -M --relative --name-status --format=%x01%at -- .": log,
            f"{cwd}|show aa11^:plans/2026-10-01-old.md": "# The old plan\n",
            f"{cwd}|show cc33^:plans/2026-10-03-kept.md": "no heading",
        },
    }
    requests: list[tuple[str, dict[str, str], Json, Json]] = [
        ("everything", installed, script, {"cwd": cwd, "texts": texts}),
        ("no limit on ideas", installed, script, {"cwd": cwd, "texts": texts, "limit": 0}),
        ("one idea", installed, script, {"cwd": cwd, "texts": texts, "limit": 1}),
        ("in another zone", installed, script, {"cwd": cwd, "texts": texts, "zone": 330}),
        ("plan-conveyor is not installed", {}, script, {"cwd": cwd}),
        (
            "plans.py answers in words",
            installed,
            {**script, "plans": {"list --all --limit 0 --scope repo --path /x --json": "not a repo"}},
            {"cwd": "/x"},
        ),
        (
            "plans.py answers with an object",
            installed,
            {**script, "plans": {f"list --all --limit 0 --scope repo --path {cwd} --json": "{}"}},
            {"cwd": cwd},
        ),
        (
            "plans.py answers with a list of junk",
            installed,
            {
                **script,
                "plans": {
                    f"list --all --limit 0 --scope repo --path {cwd} --json": json.dumps([1, "x", None, listed[0]]),
                    f"archive --path {cwd} --limit 8 --json": "oops",
                },
            },
            {"cwd": cwd},
        ),
        ("git knows nothing", installed, {**script, "git": {}}, {"cwd": cwd, "texts": texts}),
        (
            "the archive fails",
            installed,
            {**script, "plans": {f"list --all --limit 0 --scope repo --path {cwd} --json": json.dumps(listed)}},
            {"cwd": cwd, "texts": texts},
        ),
        (
            "no plans at all",
            installed,
            {
                **script,
                "plans": {
                    f"list --all --limit 0 --scope repo --path {cwd} --json": "[]",
                    f"archive --path {cwd} --limit 8 --json": "[]",
                },
            },
            {"cwd": cwd},
        ),
    ]
    for name, those_files, those_script, request in requests:
        expect = run_plans(those_files, those_script, request)
        g.cases.append(
            {
                "name": f"plansFlow {name}",
                "fn": "plansFlow",
                "args": jsonable([those_files, those_script, request]),
                "expect": jsonable(expect),
            }
        )
    return g


FILES: dict[str, Callable[[], Golden]] = {
    "records.json": records_cases,
    "line-diff.json": line_diff_cases,
    "usage.json": usage_cases,
    "tool-calls.json": tool_call_cases,
    "turns.json": turns_cases,
    "subagents.json": agent_cases,
    "present.json": present_cases,
    "facts.json": facts_cases,
    "call-details.json": call_details_cases,
    "history.json": history_cases,
    "plans.json": plans_cases,
    "transcripts-flow.json": load_flow_cases,
    "calls-flow.json": call_flow_cases,
    "sessions-flow.json": session_flow_cases,
    "history-flow.json": history_flow_cases,
    "plans-flow.json": plans_flow_cases,
}


def main(argv: list[str]) -> int:
    check = "--check" in argv
    stale = 0
    for name, build in FILES.items():
        golden = build()
        text = golden.text()
        path = HERE / name
        if check:
            same = path.exists() and path.read_text(encoding="utf-8") == text
            stale += not same
            print(f"{'ok   ' if same else 'STALE'} {name}")
        else:
            _ = path.write_text(text, encoding="utf-8", newline="\n")
            print(f"{len(golden.cases):5} cases  {len(text) // 1024:6} KiB  {name}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
