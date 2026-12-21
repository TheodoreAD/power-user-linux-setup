"""Regenerates the golden files that pin the JavaScript port of the herdr-sessions mod to its Python.

The Python helper of the mod (herdr_sessions.py, namer.py and sources.py beside main.js) is run over
synthetic inputs and every answer is written down in `<module>.json` next to this file, in the shape
the JavaScript test reads:

    {"module": "<core module>", "cases": [{"name": ..., "fn": "<camelCase function>", "args": [...],
                                           "expect": ...}]}

The JavaScript has to give the same `expect` for the same `args`, as JSON. Three things differ on
purpose, and the generator converts at the edge so each case stays a plain function call:

- Instants are epoch milliseconds in JavaScript and seconds in Python. Every instant in `args` and
  `expect` is milliseconds here; the Python is called with seconds (milliseconds / 1000).
- A process table is a list of `[pid, parent]` pairs here, a dict there (JSON has no integer keys).
- What the Python reads from the machine (the platform, `$SHELL`, which transcripts exist, the clock,
  the files it writes) is put in `args` as plain values, and patched into the Python for the call.

Run it from the repository root, with the repository's Python, after any change to those three files
(the port is checked against what they did, so a regeneration that changes a golden is a behaviour
change to look at, not to accept):

    python tests/herdr_mods/herdr-sessions/golden/generate.py

Every input is invented: session titles, prompts, folders and ids belong to no real machine. Only
timestamps with an explicit offset are used, because the Python reads an offset-less one in the local
zone and the answer would then depend on the machine that generated the file.
"""

# pyright: reportAny=false, reportExplicitAny=false, reportUnknownMemberType=false
# pyright: reportUnknownVariableType=false, reportUnknownArgumentType=false, reportUnknownParameterType=false
# pyright: reportMissingParameterType=false, reportPrivateUsage=false, reportUnusedCallResult=false
# pyrefly: ignore-errors
# Structural: the helper under test is loaded by path from the mod folder (it is a script, not a
# package), so every name read from it is Any, and the inputs are JSON shaped like herdr-core's replies.

import argparse
import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
from collections.abc import Iterator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import ModuleType
from typing import Any

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[3] / "config" / "herdr-app" / "mods" / "herdr-sessions"


def _load(name: str) -> ModuleType:
    """A helper by path, registered under its own name so the others' `import herdr_sessions` finds it."""
    spec = importlib.util.spec_from_file_location(name, MOD / f"{name}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


hs = _load("herdr_sessions")
sources = _load("sources")
namer = _load("namer")

Json = dict[str, Any]
Cases = list[Json]

TAKEN = "2026-12-21T04:05:06+02:00"  # what the stand-in clock answers, offset included
STAMP = "20261221T040506"  # the same moment as the file name carries it


def ms(seconds: float) -> int:
    """Whole milliseconds of a seconds value, truncated, exactly (the float's shortest decimal)."""
    return int(Decimal(repr(seconds)) * 1000)


def secs(millis: int) -> float:
    return millis / 1000


def pairs(parents: dict[int, int]) -> list[list[int]]:
    return [[pid, parent] for pid, parent in parents.items()]


def table(pairs_: list[list[int]]) -> dict[int, int]:
    return {int(pid): int(parent) for pid, parent in pairs_}


def plain(value: object) -> Any:
    """What `json.dumps` would write, read back: tuples as lists, nothing else changed."""
    return json.loads(json.dumps(value))


def add(cases: Cases, name: str, fn: str, args: list[Any], expect: object) -> None:
    cases.append({"name": name, "fn": fn, "args": plain(args), "expect": plain(expect)})


def write(module: str, cases: Cases) -> None:
    text = json.dumps({"module": module, "cases": cases}, indent=2, ensure_ascii=False)
    with (HERE / f"{module}.json").open("w", encoding="utf-8", newline="\n") as out:  # LF on every OS
        out.write(text + "\n")
    print(f"{module}.json: {len(cases)} cases")


# --- the stand-ins for what the Python reads from the machine -------------------------------------


class _Moment:
    """A fixed `datetime.now().astimezone()`: it answers TAKEN and STAMP whatever the machine's zone."""

    def astimezone(self) -> _Moment:
        return self

    def isoformat(self, timespec: str = "auto") -> str:
        assert timespec == "seconds"
        return TAKEN

    def strftime(self, fmt: str) -> str:
        assert fmt == "%Y%m%dT%H%M%S"
        return STAMP


class _Clock:
    now = staticmethod(_Moment)
    fromisoformat = staticmethod(datetime.fromisoformat)


@contextlib.contextmanager
def machine(
    *,
    platform: str = "linux",
    shell: str | None = None,
    transcripts: list[str] | None = None,
    boot_s: float = 0.0,
) -> Iterator[None]:
    """The Python's view of the machine: platform, $SHELL, which transcripts exist, clock, boot."""
    saved_env = os.environ.get("SHELL")
    saved = (hs.sys.platform, hs.datetime, hs.transcript_exists, hs.boot_time)
    hs.sys.platform = platform
    if shell is None:
        os.environ.pop("SHELL", None)
    else:
        os.environ["SHELL"] = shell
    hs.datetime = _Clock
    known = set(transcripts or [])
    hs.transcript_exists = lambda session_id: session_id in known
    hs.boot_time = lambda: boot_s
    try:
        yield
    finally:
        hs.sys.platform, hs.datetime, hs.transcript_exists, hs.boot_time = saved
        if saved_env is None:
            os.environ.pop("SHELL", None)
        else:
            os.environ["SHELL"] = saved_env


# --- fixtures: a layout, its terminals and the sessions running in them ------------------------------


def block(pane: str, **content: Any) -> Json:
    return {"type": "block", "id": pane, "content": content}


def doc(*spaces: Json, version: int = 7) -> Json:
    return {"version": version, "value": {"spaces": list(spaces)}}


def tab(tab_id: str, name: str, root: Json) -> Json:
    return {"id": tab_id, "name": name, "root": root}


def row(*children: Json) -> Json:
    return {"type": "row", "children": list(children)}


def column(*children: Json) -> Json:
    return {"type": "column", "children": list(children)}


def space(space_id: str, name: str, folder: str | None, *tabs: Json) -> Json:
    return {"id": space_id, "name": name, "folder": folder, "tabs": list(tabs)}


def terminal(address: str, **extra: Any) -> Json:
    shell = ["pwsh.exe", "-NoExit", "-Command", "hook"]
    base: Json = {"address": address, "state": "live", "pid": 100, "argv": shell, "cwd": "/work/payments-api"}
    return {**base, **extra}


def session(pid: int, session_id: str, **extra: Any) -> Json:
    return {"pid": pid, "sessionId": session_id, "cwd": "/work/payments-api", "name": "retry", "updatedAt": 5, **extra}


def layout_doc() -> Json:
    """Three spaces: a plain tab, a tab split right then down (one pane a mod), and a lost layout."""
    return doc(
        space(
            "sp1",
            "",
            "/work/payments-api",
            tab("tb1", "plain", row(block("p1", terminal="t1"))),
            tab(
                "tb2",
                "agent",
                row(block("p2", terminal="t2"), column(block("p3", terminal="t3"), block("p4", mod="files"))),
            ),
        ),
        space("sp2", "site", "C:/work/site", tab("tb3", "", row(block("p5", terminal="t5")))),
    )


def terminals() -> list[Json]:
    return [
        terminal("t1", pid=10, title="payments-api", cwd="/work/payments-api"),
        terminal("t2", pid=20, title="✳ Add retry to uploader", foreground={"cwd": "/work/payments-api/src"}),
        terminal("t3", pid=30, state="finished"),
        terminal("t5", pid=50, argv=None, cwd="C:/work/site", title=None),
    ]


# pid 22 (claude) <- 21 (a shell started by the + menu) <- 20 (terminal t2's shell)
PARENTS = {22: 21, 21: 20, 20: 1, 10: 1, 50: 1}
CLAUDE = [session(22, "s-new", updatedAt=2)]


# --- iso-time -------------------------------------------------------------------------------------


def iso_time() -> None:
    cases: Cases = []
    ok = [
        ("a UTC timestamp as Claude Code writes it", "2026-12-20T10:01:00.123Z"),
        ("a zero offset", "2026-12-20T10:01:00+00:00"),
        ("a positive offset", "2026-12-20T10:01:00+05:30"),
        ("a negative offset", "2026-12-20T10:01:00-08:00"),
        ("an offset without a colon", "2026-12-20T10:01:00+0530"),
        ("an offset of hours only", "2026-12-20T10:01:00+05"),
        ("no seconds", "2026-12-20T10:01Z"),
        ("a lower-case separator", "2026-12-20t10:01:00Z"),
        ("a space as the separator", "2026-12-20 10:01:00+00:00"),
        ("a fraction of one digit", "2026-12-20T10:01:00.5Z"),
        ("a fraction past a millisecond is cut, not rounded", "2026-12-20T10:01:00.123999Z"),
        ("a fraction of nine digits", "2026-12-20T10:01:00.123456789Z"),
        ("a comma before the fraction", "2026-12-20T10:01:00,5Z"),
        ("the leap day of a leap year", "2024-02-29T23:59:59Z"),
        ("the day after the leap day", "2024-03-01T00:00:00Z"),
        ("the end of a century year that is no leap year", "2100-02-28T23:59:59Z"),
        ("the leap day of a year divisible by 400", "2000-02-29T12:00:00Z"),
        ("the epoch", "1970-01-01T00:00:00Z"),
        ("a time before the epoch", "1969-12-31T23:59:59Z"),
        ("an offset that moves the date back", "2026-01-01T00:30:00+02:00"),
        ("the largest offset below a day", "2026-12-20T10:01:00+23:59"),
        ("an offset with seconds", "2026-12-20T10:01:00+05:30:15"),
        ("the last second of the year", "2026-12-31T23:59:59Z"),
        ("a far year", "9999-12-31T23:59:59Z"),
    ]
    for name, text in ok:
        got = datetime.fromisoformat(text)
        assert got.tzinfo is not None, text
        add(cases, name, "parseIsoMs", [text], ms(got.timestamp()))
    refused = [
        ("empty text", ""),
        ("not a time", "yesterday"),
        ("month 13", "2026-13-01T00:00:00Z"),
        ("day 29 of February in a common year", "2026-02-29T10:01:00Z"),
        ("day 31 of a 30-day month", "2026-04-31T10:01:00Z"),
        ("second 60", "2026-12-20T10:01:60Z"),
        ("hour 25", "2026-12-20T25:01:00Z"),
        ("minute 60", "2026-12-20T10:60:00Z"),
        ("an offset of a whole day", "2026-12-20T10:01:00+24:00"),
        ("a fraction with no digits", "2026-12-20T10:01:00.Z"),
        ("the literal None a missing field is printed as", "None"),
    ]
    for name, text in refused:
        try:
            datetime.fromisoformat(text)
        except ValueError:
            add(cases, name, "parseIsoMs", [text], None)
        else:  # pragma: no cover -- a refusal this generator names must be one the Python makes
            raise AssertionError(text)
    write("iso-time", cases)


# --- namer ----------------------------------------------------------------------------------------


def turn(at_ms: int, prompt: str = "x", reply: str = "", calls: int = 0) -> Json:
    return {"at": at_ms, "prompt": prompt, "reply": reply, "calls": calls}


def py_turns(turns: list[Json]) -> list[Json]:
    return [{**t, "at": secs(t["at"])} for t in turns]


def py_kept(kept: Json) -> Json:
    return {k: (secs(v) if k in {"seen", "checked", "mtime"} else v) for k, v in kept.items()}


def kept_ms(kept: Json) -> Json:
    return {k: (ms(v) if k in {"seen", "checked", "mtime"} else v) for k, v in kept.items()}


LONG = "move the upstream pin and re-port every one of our patches onto it"  # 63 characters
FORTY = "x" * 40


def namer_decisions() -> None:
    cases: Cases = []
    for name, title in [
        ("a status glyph in front", "✳ Fix login"),
        ("an empty title", ""),
        ("no title", None),
        ("surrounding spaces", "  spaced out  "),
        ("a title that opens with a parenthesis", "(parens) kept"),
        ("a title that opens with a bracket", "[bracket] kept"),
        ("a title that opens with a tilde", "~/projects/site"),
        ("a title that opens with a slash", "/srv/app"),
        ("an emoji in front", "🙂 happy path"),
        ("several symbols in front", "·· ✳ ⠂ Run tests"),
        ("a title in another script", "日本語のタイトル"),
        ("a leading underscore is a word character", "__init__ module"),
        ("only symbols", "***"),
        ("an Arabic-Indic digit counts as a word character", "٣ files left"),
        ("a Roman numeral counts as a word character", "Ⅷ chapters"),
        ("a vulgar fraction counts as a word character", "½ done"),
        ("a combining mark does not", "\u0301abc"),
        ("an accented letter does", "éclair"),
        ("a non-breaking space in front", "\u00a0\u00a0Review"),
        ("trailing symbols stay", "Review ✳"),
    ]:
        add(cases, name, "cleanTitle", [title], namer.clean_title(title))

    for name, prompt, calls in [
        ("a prompt of 39 characters does not count", "x" * 39, 0),
        ("a prompt of 40 characters counts", FORTY, 0),
        ("a short prompt that ran two tools does not count", "yes", 2),
        ("a short prompt that ran three tools counts", "yes", 3),
        ("twenty emoji are twenty characters, not forty", "😀" * 20, 0),
        ("forty emoji are forty characters", "😀" * 40, 0),
        ("a combining sequence counts each code point", "e\u0301" * 20, 0),
        ("an empty prompt with no tools", "", 0),
    ]:
        add(cases, name, "counted", [turn(0, prompt, calls=calls)], namer.counted(turn(0, prompt, calls=calls)))

    quiet, gap = 20 * 60, 20 * 60
    due_cases: list[tuple[str, list[Json], Json, int]] = [
        ("nothing to look at", [], {}, 9999_000),
        ("one counted turn is not yet enough for a first look", [turn(1000, LONG)], {}, 0),
        ("two turns, one that counts, make a first look", [turn(1000, LONG), turn(2000, "ok")], {}, 0),
        ("two short turns make no first look", [turn(1000, "yes"), turn(2000, "go on")], {}, 0),
        (
            "two counted turns since the last look",
            [turn(1000, LONG), turn(2000, LONG), turn(3000, LONG)],
            {"seen": 1000, "checked": 5000},
            5000,
        ),
        ("one counted turn just after a look", [turn(2000, LONG)], {"seen": 1000, "checked": 5000}, 6000),
        (
            "one counted turn a while after a look",
            [turn(2000, LONG)],
            {"seen": 1000, "checked": 5000},
            5000 + gap * 1000,
        ),
        (
            "one counted turn a moment before the quiet time is up",
            [turn(2000, LONG)],
            {"seen": 1000, "checked": 5000},
            5000 + quiet * 1000 - 1,
        ),
        (
            "a turn not newer than the last look",
            [turn(1000, LONG), turn(1000, LONG)],
            {"seen": 1000, "checked": 0},
            9999_000,
        ),
        (
            "short turns since the last look",
            [turn(2000, "yes"), turn(3000, "ok")],
            {"seen": 1000, "checked": 0},
            9999_000,
        ),
        ("a kept record with a name only", [turn(2000, LONG)], {"name": "Old"}, 0),
    ]
    for name, turns, kept, now in due_cases:
        session_ = {"turns": turns}
        add(cases, name, "due", [session_, kept, now], namer.due({"turns": py_turns(turns)}, py_kept(kept), secs(now)))

    screen_cases: list[tuple[str, int, Json, int]] = [
        ("a first look needs two turns", 1, {}, 0),
        ("two turns are enough for a first look", 2, {}, 0),
        ("two turns since the last look", 5, {"turn": 3, "checked": 1000}, 1000),
        ("one turn just after a look", 4, {"turn": 3, "checked": 1000}, 2000),
        ("one turn after the quiet time", 4, {"turn": 3, "checked": 1000}, 1000 + quiet * 1000),
        ("no turn since the last look", 3, {"turn": 3, "checked": 0}, 9999_000),
        ("the count went backwards", 1, {"turn": 3, "checked": 0}, 9999_000),
    ]
    for name, turn_count, kept, now in screen_cases:
        add(cases, name, "screenDue", [turn_count, kept, now], namer.screen_due(turn_count, py_kept(kept), secs(now)))

    many = [turn(i, "yes") for i in range(30)]
    recent_cases: list[tuple[str, list[Json]]] = [
        ("no turns", []),
        ("one turn", [turn(0, LONG)]),
        ("short turns are taken back to the limit of fourteen", many),
        ("counted turns are taken back to six", [turn(i, LONG) for i in range(10)]),
        (
            "it reaches back past short turns to the ones that counted",
            [turn(0, LONG), *[turn(i, "yes") for i in range(1, 4)]],
        ),
        ("fewer turns than the limit are all shown", [turn(0, "yes"), turn(1, "yes")]),
        ("counted turns buried deep in short ones", [turn(0, LONG), *many[:13], turn(99, LONG)]),
    ]
    for name, turns in recent_cases:
        shown = [{**t, "at": ms(t["at"])} for t in namer.recent(py_turns(turns))]
        add(cases, name, "recent", [turns], shown)

    title = "✳ Old title"
    for name, tab_name, kept in [
        ("an unnamed tab", "", {}),
        ("the terminal's own title", "Old title", {}),
        ("the agent's name", "Claude Code", {}),
        ("the agent's name in capitals", "CODEX", {}),
        ("a name set here before", "Named by us", {"name": "Named by us"}),
        ("a name nobody has set before", "Named by us", {}),
        ("a name typed by the person", "my own words", {"name": "Named by us"}),
        ("a tab named after another agent", "Gemini", {}),
    ]:
        add(cases, name, "replaceable", [tab_name, title, kept], namer.replaceable(tab_name, title, kept))

    for name, reply in [
        ("a plain name", "Cut the release"),
        ("a quoted name with a full stop", '"Cut the release."\n'),
        ("backticks and asterisks around it", "**`Cut the release`**"),
        ("spaces and line breaks inside are squeezed", "Cut   the\n release"),
        ("an empty reply", ""),
        ("only whitespace", " \n\t "),
        ("only quotes", "'\"`*. "),
        ("a sentence is no name", "I cannot name this session because " * 3),
        ("exactly 48 characters", "a" * 48),
        ("49 characters", "a" * 49),
        ("exactly eight words", "one two three four five six seven eight"),
        ("nine words", "one two three four five six seven eight nine"),
        ("48 characters made of emoji", "😀" * 48),
        ("49 characters made of emoji", "😀" * 49),
        ("a name ending in a full stop and a quote", "Fix the build.'"),
        ("an inner full stop stays", "Fix v1.2 build"),
        ("a no-break space is whitespace", "Cut\u00a0the release"),
        ("a form-feed-like separator is whitespace", "Cut\x1cthe release"),
    ]:
        add(cases, name, "tidy", [reply], namer.tidy(reply))

    def sess(turns: list[Json], recap: str = "", screen: str = "") -> Json:
        return {"turns": turns, "recap": recap, **({"screen": screen} if screen else {})}

    recap_ = "Fixing the upload retry."
    question_cases: list[tuple[str, str, Json]] = [
        ("no current name", "", sess([turn(1, LONG, "Done.")])),
        ("a current name and a reply", "Old", sess([turn(1, LONG, "Done."), turn(2, "yes")])),
        ("a recap is last", "Old", sess([turn(1, LONG)], recap_)),
        ("a screen replaces the turns", "Old", sess([], recap_, "adding a parser")),
        ("a turn with no reply", "Old", sess([turn(1, "ok")])),
        ("no turns and no screen", "Old", sess([])),
    ]
    for name, current, session_ in question_cases:
        add(
            cases,
            name,
            "question",
            [current, session_],
            namer.question(current, {**session_, "turns": py_turns(session_["turns"])}),
        )

    claude_two = [session(22, "s-a", updatedAt=2), session(23, "s-b", updatedAt=9), session(24, "s-c", updatedAt=9)]
    agents = doc(
        space(
            "sp1",
            "",
            "/w",
            tab("tb1", "Old title", row(block("p1", terminal="t1"))),
            tab("tb2", "", row(block("p2", terminal="t2"), block("p3", terminal="t3"))),
            tab("tb3", "plain", row(block("p4", terminal="t4"), block("p5", mod="files"))),
            tab("tb4", "stale", row(block("p6", terminal="t6"))),
            tab("tb5", "other", row(block("p7", terminal="t7"))),
        ),
    )
    term = [
        terminal("t1", pid=10, title="Old title", status={"app": "claude-code", "state": "idle"}, status_ms=5, turn=3),
        terminal("t2", pid=20, title="x", status={"app": "claude-code"}, status_ms=1),
        terminal("t3", pid=30, title="y", status={"app": "claude-code"}, status_ms=7, turn="4"),
        terminal("t4", pid=40, title="shell"),
        terminal("t6", pid=60, state="finished", status={"app": "claude-code"}),
        terminal("t7", pid=70, title="aider", status={"app": "aider"}, status_ms=2, turn=None),
    ]
    tree = {22: 10, 23: 30, 24: 30, 30: 1, 10: 1}
    found = namer.candidates(agents, term, claude_two, tree)
    add(cases, "claude and other agents, in layout order", "candidates", [agents, term, claude_two, pairs(tree)], found)
    add(cases, "no agents", "candidates", [doc(), [], [], []], namer.candidates(doc(), [], [], {}))
    add(
        cases,
        "a claude terminal with no session of its own is left out",
        "candidates",
        [agents, term, [], []],
        namer.candidates(agents, term, [], {}),
    )
    write("namer", cases)


# --- transcript -----------------------------------------------------------------------------------


def said(text: Any, minute: int = 1, **extra: Any) -> Json:
    stamp = f"2026-12-20T10:{minute:02d}:00.000Z"
    return {"type": "user", "timestamp": stamp, "message": {"content": text}, **extra}


def answer(text: str = "", tools: int = 0, stamp: str | None = None) -> Json:
    blocks: list[Json] = [{"type": "text", "text": text}, *[{"type": "tool_use", "name": "Read"}] * tools]
    return {"type": "assistant", **({"timestamp": stamp} if stamp else {}), "message": {"content": blocks}}


def queued(prompt: Any, mode: str = "prompt") -> Json:
    return {"type": "attachment", "attachment": {"type": "queued_command", "commandMode": mode, "prompt": prompt}}


def line(record: Any) -> str:
    return json.dumps(record, separators=(",", ":"), ensure_ascii=False)


def transcript_pure() -> None:
    cases: Cases = []
    for name, text, limit in [
        ("a short text", "hello", 160),
        ("whitespace is squeezed", "  a \n\t b  ", 160),
        ("cut at the limit", "abcdefghij", 4),
        ("cut at the limit by code points, not UTF-16 units", "😀😀😀😀😀", 3),
        ("nothing", None, 10),
        ("zero", 0, 10),
        ("a number", 12, 10),
        ("a no-break space is whitespace", "a\u00a0b", 10),
        ("an NEL is whitespace", "a\u0085b", 10),
        ("a zero-width no-break space is not", "a\ufeffb", 10),
        ("a file separator is whitespace", "a\x1cb", 10),
    ]:
        add(cases, name, "oneLine", [text, limit], sources.one_line(text, limit))

    typed_cases: list[tuple[str, Json]] = [
        ("a typed prompt", said("fix the login")),
        ("a prompt in blocks", said([{"type": "text", "text": "fix"}, {"type": "text", "text": "the login"}])),
        ("blocks that are not text are skipped", said([{"type": "image"}, {"type": "text", "text": "look"}])),
        ("a tool result is not a prompt", said([{"type": "tool_result", "content": "output"}])),
        ("a tool result with text beside it", said([{"type": "text", "text": "hi"}, {"type": "tool_result"}])),
        ("a block that is not an object", said(["raw", {"type": "text", "text": "ok"}])),
        ("a command tag", said("<command-name>/clear</command-name>")),
        ("an interrupted request", said("[Request interrupted by user]")),
        ("a sidechain record", said("sub", isSidechain=True)),
        ("a meta record", said("note", isMeta=True)),
        ("a compact summary", said("summary", isCompactSummary=True)),
        ("a visible-only record", said("shown", isVisibleInTranscriptOnly=True)),
        ("a false flag", said("fine", isMeta=False)),
        ("empty text", said("")),
        ("whitespace", said("  \n ")),
        ("no message", {"type": "user"}),
        ("a null message", {"type": "user", "message": None}),
        ("a queued prompt", queued("and this")),
        ("a queued prompt in another mode", queued("and this", "bash")),
        ("a queued command of another kind", {"type": "attachment", "attachment": {"type": "file", "prompt": "x"}}),
        ("an attachment with no attachment", {"type": "attachment"}),
        ("an assistant record", answer("hi")),
        ("a record of another type", {"type": "system", "subtype": "away_summary"}),
        ("a prompt with line breaks", said("fix\nthe   login\r\nnow")),
        ("a prompt opening with a bracket that is no interruption", said("[draft] the plan")),
        (
            "a prompt of text blocks with an empty one",
            said([{"type": "text", "text": ""}, {"type": "text", "text": "x"}]),
        ),
        ("a text block with no text", said([{"type": "text"}, {"type": "text", "text": "y"}])),
    ]
    for name, record in typed_cases:
        add(cases, name, "typed", [record], sources.typed(record))

    moment_cases: list[tuple[str, Json]] = [
        ("a timestamp in Z", {"timestamp": "2026-12-20T10:01:00.123Z"}),
        ("a timestamp with an offset", {"timestamp": "2026-12-20T10:01:00+05:30"}),
        ("no timestamp", {}),
        ("a null timestamp", {"timestamp": None}),
        ("a word", {"timestamp": "soon"}),
        ("a bad month", {"timestamp": "2026-13-20T10:01:00Z"}),
        ("a fraction of microseconds", {"timestamp": "2026-12-20T10:01:00.123456+00:00"}),
    ]
    for name, record in moment_cases:
        add(cases, name, "moment", [record], ms(sources.moment(record)))

    fresh = {"at": 1000, "prompt": "p", "reply": "", "calls": 0}
    for name, base, record in [
        ("a reply is kept, shortened to 160 characters", fresh, answer("word " * 50)),
        ("tools are counted", fresh, answer("", tools=3)),
        (
            "the last text block wins",
            fresh,
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {"type": "text", "text": "first"},
                        {"type": "tool_use"},
                        {"type": "text", "text": "second"},
                    ]
                },
            },
        ),
        ("a blank text block leaves the reply", {**fresh, "reply": "kept"}, answer("   ")),
        ("tools add to those counted already", {**fresh, "calls": 2}, answer("x", tools=1)),
        ("no message", fresh, {"type": "assistant"}),
        ("a message with no content", fresh, {"type": "assistant", "message": {}}),
        (
            "a block that is not an object",
            fresh,
            {"type": "assistant", "message": {"content": ["raw", {"type": "tool_use"}]}},
        ),
        (
            "a thinking block is neither",
            fresh,
            {"type": "assistant", "message": {"content": [{"type": "thinking", "thinking": "hm"}]}},
        ),
    ]:
        turn_py = {**base, "at": secs(base["at"])}
        sources.answered(turn_py, record)
        add(cases, name, "answered", [base, record], {**turn_py, "at": base["at"]})

    def parsed(lines: list[str]) -> list[Any]:
        turns, recap = sources.parse_lines([x.encode("utf-8") for x in lines])
        return [[{**t, "at": ms(t["at"])} for t in turns], recap]

    scenarios: list[tuple[str, list[str]]] = [
        ("no lines", []),
        (
            "one prompt and its answer",
            [line(said(LONG, 1)), line(answer("Done.", tools=2, stamp="2026-12-20T10:02:00Z"))],
        ),
        (
            "the first prompt collects what comes after it",
            [
                line(said("fix the login", 1)),
                line(answer("Looking.", tools=2)),
                line(said([{"type": "tool_result", "content": "out"}], 2)),
                line(answer("Fixed it.", tools=1)),
            ],
        ),
        ("an answer before any prompt is dropped", [line(answer("orphan", tools=1)), line(said("hello there", 1))]),
        (
            "a sidechain is left out whole",
            [
                line(said("main", 1)),
                line(said("sub task", 2, isSidechain=True)),
                line({**answer("side", 3), "isSidechain": True}),
            ],
        ),
        ("a queued prompt makes a turn", [line(said("start", 1)), line(queued("and this"))]),
        (
            "a recap, the last one wins",
            [
                line({"type": "system", "subtype": "away_summary", "content": "First."}),
                line({"type": "system", "subtype": "away_summary", "content": "Second."}),
            ],
        ),
        (
            "a recap is cut at 600 characters",
            [line({"type": "system", "subtype": "away_summary", "content": "r" * 700})],
        ),
        ("a prompt is cut at 300 characters", [line(said("p" * 400, 1))]),
        ("a line that is not JSON is skipped", ['{"type":"user", broken', line(said("fine prompt", 1))]),
        ("a line with none of the marks is skipped whole", [line({"type": "summary", "text": "x"})]),
        ("a JSON value that is not an object", ['"type":"user"', "[1,2]", "7"]),
        (
            "a command tag and an interruption are no turns",
            [
                line(said("<command-name>/clear</command-name>", 1)),
                line(said("[Request interrupted by user]", 2)),
                line(said("real request", 3)),
            ],
        ),
        ("a prompt with an unreadable timestamp keeps its turn", [line({**said("hello", 1), "timestamp": "never"})]),
        (
            "text with the marks in a string is still parsed as JSON",
            [line({"type": "system", "content": '"type":"user"'})],
        ),
        ("a non-ASCII prompt", [line(said("répare le déploiement ✳ 日本語", 1))]),
        ("a recap that is not text", [line({"type": "system", "subtype": "away_summary", "content": None})]),
        (
            "an away summary that is no recap",
            [line({"type": "system", "subtype": "away_summary"}), line(said("hello there", 1))],
        ),
        ("blank lines between records", ["", line(said("hello there", 1)), "", line(answer("ok"))]),
        ("a queued command with a list prompt", [line(queued([{"type": "text", "text": "listed"}]))]),
    ]
    for name, lines in scenarios:
        add(cases, name, "parseLines", [lines], parsed(lines))
    write("transcript", cases)


def transcript_session() -> None:
    """`claude_session` on files, with a tail small enough that the tail and the whole file differ."""
    cases: Cases = []

    def read(records: list[str], tail: int) -> Json:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.jsonl"
            path.write_bytes(("\n".join(records) + "\n").encode("utf-8"))
            saved = sources.TAIL_BYTES
            sources.TAIL_BYTES = tail
            try:
                got = sources.claude_session(path)
            finally:
                sources.TAIL_BYTES = saved
        return {**got, "turns": [{**t, "at": ms(t["at"])} for t in got["turns"]]}

    def scenario(name: str, records: list[str], tail: int = 2_000_000, enough: int | None = None) -> None:
        saved = sources.ENOUGH_TURNS
        if enough is not None:
            sources.ENOUGH_TURNS = enough
        try:
            expect = read(records, tail)
        finally:
            sources.ENOUGH_TURNS = saved
        add(
            cases, name, "claudeSessionFromFile", [records, {"tailBytes": tail, "enoughTurns": enough or saved}], expect
        )

    base = [line(said("start the work", 1)), line(answer("Okay.", tools=1)), line(said(LONG, 2)), line(answer("Done."))]
    scenario("a whole small file", base)
    scenario("a session named with /rename", [line({"type": "custom-title", "customTitle": "mine"}), *base])
    scenario(
        "a custom title far from the tail still counts",
        [
            line({"type": "custom-title", "customTitle": "mine"}),
            *[line(said(f"prompt number {i} of the long session", i % 50)) for i in range(40)],
        ],
        tail=400,
    )
    many = [line(said(f"prompt number {i} of a long session", i % 50)) for i in range(40)]
    scenario("the tail has enough turns, so only the tail is read", many, tail=700, enough=3)
    scenario("the tail has too few turns, so the whole file is read", many, tail=300, enough=14)
    scenario("a tail that starts exactly at a line start keeps that line", many, tail=len(many[-1]) + 1, enough=1)
    scenario("a file of one huge line past the tail", [line(said("x" * 900, 1))], tail=100, enough=14)
    scenario("an empty file", [])
    write("transcript-session", cases)


# --- snapshot -------------------------------------------------------------------------------------


def snapshot_pure() -> None:
    cases: Cases = []
    for name, root in [
        ("a single block", block("p1", terminal="t1")),
        ("a row of one", row(block("p1", terminal="t1"))),
        (
            "a row then a column",
            row(block("p2", terminal="t2"), column(block("p3", terminal="t3"), block("p4", mod="x"))),
        ),
        (
            "a column of rows",
            column(row(block("a", terminal="t1"), block("b", terminal="t2")), block("c", terminal="t3")),
        ),
        ("an empty node", {}),
        ("a block with no content", {"type": "block", "id": "p9"}),
        ("a row with no children", {"type": "row"}),
        (
            "nested columns",
            column(column(block("a", terminal="t1"), block("b", terminal="t2")), block("c", terminal="t3")),
        ),
    ]:
        add(cases, name, "paneEntries", [root], hs.pane_entries(root))

    def snap(**kw: Any) -> Json:
        return {"doc": layout_doc(), "terminals": terminals(), "claude": CLAUDE, "parents": PARENTS, **kw}

    def build(args: Json, name: str) -> None:
        with machine():
            got = hs.build_snapshot(args["doc"], args["terminals"], args["claude"], table(pairs(args["parents"])))
        add(
            cases,
            name,
            "buildSnapshot",
            [args["doc"], args["terminals"], args["claude"], pairs(args["parents"]), TAKEN],
            got,
        )

    build(snap(), "a claude session found through the process tree")
    build(
        snap(claude=[*CLAUDE, session(23, "s-old", updatedAt=1)], parents={**PARENTS, 23: 20}),
        "the most recently updated session under one terminal",
    )
    build(
        snap(
            claude=[session(23, "s-a", updatedAt=4), session(24, "s-b", updatedAt=4)], parents={23: 20, 24: 20, 20: 1}
        ),
        "a tie keeps the first session",
    )
    build(snap(claude=[session(22, "s-x", updatedAt=None)], parents={22: 20}), "a session with no update time")
    build(
        snap(claude=[session(22, "s-x", updatedAt=0), session(23, "s-y")], parents={22: 20, 23: 20}),
        "an update time of zero ties with none",
    )
    build(snap(parents={}), "no process table")
    build(snap(claude=[]), "no claude sessions")
    build(snap(terminals=[]), "no terminals, so every pane is not live")
    build(snap(doc=doc()), "an empty layout")
    build(snap(doc={"version": 1}), "a layout with no value")
    build(snap(doc={"version": 2, "value": None}), "a layout whose value is null")
    build(
        snap(doc=doc(space("sp9", "named", None, tab("tb9", "t", {})))),
        "a tab with no panes and a space with no folder",
    )
    build(
        snap(
            doc={"value": {"spaces": [{"id": "sp1", "tabs": [{"id": "tb1", "root": row(block("p1", terminal="t1"))}]}]}}
        ),
        "a space and tab with no names",
    )
    build(
        snap(terminals=[terminal("t1", pid=None), terminal("t2", pid=20), terminal("t3"), terminal("t5", pid=50)]),
        "a terminal with no pid",
    )
    build(
        snap(terminals=[terminal("t2", pid=20, foreground={"cwd": ""}, cwd="/fallback")]),
        "an empty foreground folder falls back to the terminal's",
    )
    build(
        snap(terminals=[terminal("t2", pid=20, foreground=None, title="a"), terminal("t2", pid=21, title="b")]),
        "the later terminal of one address wins",
    )
    build(
        snap(
            doc=doc(
                space("sp1", "s", "/f", tab("tb1", "x", row(block("p1", terminal="t1"), block("p2", terminal="t1"))))
            )
        ),
        "two panes showing one terminal",
    )
    build(
        snap(claude=[session(22, "s-new", cwd=None, name=None)], parents={22: 20}), "a session with no folder or name"
    )
    build(snap(claude=[{"pid": "22", "sessionId": "s-str"}], parents={22: 20}), "a session pid written as text")

    base_doc, base_terms = layout_doc(), terminals()
    with machine():
        first = hs.build_snapshot(base_doc, base_terms, CLAUDE, PARENTS)
        retitled = [{**t, "title": "Something else"} for t in base_terms]
        second = hs.build_snapshot(base_doc, retitled, CLAUDE, PARENTS)
        moved = hs.build_snapshot(base_doc, base_terms, [], PARENTS)
        renamed = hs.build_snapshot(
            doc(space("sp1", "other", "/x", tab("tb1", "p", row(block("p1", terminal="t1"))))), base_terms, [], {}
        )
    add(cases, "a snapshot's own comparable", "comparable", [first], hs.comparable(first))
    add(
        cases,
        "a snapshot with no spaces",
        "comparable",
        [{"taken": TAKEN, "spaces": []}],
        hs.comparable({"taken": TAKEN, "spaces": []}),
    )
    add(
        cases,
        "a snapshot with a tab of no panes",
        "comparable",
        [{"spaces": [{"id": "s", "tabs": [{"id": "t", "name": "n", "panes": []}]}]}],
        hs.comparable({"spaces": [{"id": "s", "tabs": [{"id": "t", "name": "n", "panes": []}]}]}),
    )
    add(
        cases,
        "titles are left out of what is compared",
        "sameForSaving",
        [first, second],
        hs.comparable(first) == hs.comparable(second),
    )
    add(
        cases,
        "a session ending is a difference",
        "sameForSaving",
        [first, moved],
        hs.comparable(first) == hs.comparable(moved),
    )
    add(
        cases,
        "another layout is a difference",
        "sameForSaving",
        [first, renamed],
        hs.comparable(first) == hs.comparable(renamed),
    )
    add(cases, "a snapshot is the same as itself", "sameForSaving", [first, first], True)
    add(
        cases,
        "key order is not a difference",
        "sameForSaving",
        [{"spaces": [{"a": 1, "b": 2, "tabs": []}]}, {"spaces": [{"b": 2, "a": 1, "tabs": []}]}],
        True,
    )

    for name, snap_ in [
        ("a snapshot with a session", first),
        ("no spaces", {"spaces": []}),
        ("a space with no tabs", {"spaces": [{"id": "a", "tabs": []}]}),
        (
            "a pane with a claude entry of null",
            {"spaces": [{"tabs": [{"panes": [{"claude": None}, {"claude": {"session": "s"}}]}]}]},
        ),
    ]:
        add(cases, name, "summary", [snap_], hs.summary(snap_))

    write("snapshot", cases)


def snapshot_files() -> None:
    """`write_snapshot` against a folder: when it writes, under what name, what it keeps."""
    cases: Cases = []
    full = {
        "taken": TAKEN,
        "doc_version": 7,
        "spaces": [
            {
                "id": "sp1",
                "name": "n",
                "folder": "/f",
                "tabs": [
                    {
                        "id": "tb1",
                        "name": "ü",
                        "panes": [
                            {
                                "direction": "right",
                                "terminal": "t1",
                                "live": True,
                                "argv": ["sh"],
                                "cwd": "/f",
                                "title": "x",
                            }
                        ],
                    }
                ],
            }
        ],
    }
    retitled = json.loads(json.dumps(full))
    retitled["spaces"][0]["tabs"][0]["panes"][0]["title"] = "another title"
    changed = json.loads(json.dumps(full))
    changed["spaces"][0]["tabs"][0]["name"] = "renamed"

    def run(name: str, existing: dict[str, Any], snap: Json, keep: int = 500) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "snapshots"
            folder.mkdir()
            before: dict[str, str] = {}
            for file_name, content in existing.items():
                before[file_name] = content if isinstance(content, str) else json.dumps(content)
                (folder / file_name).write_text(before[file_name], encoding="utf-8")
            saved = (hs.SNAPSHOTS, hs.KEEP_SNAPSHOTS)
            hs.SNAPSHOTS, hs.KEEP_SNAPSHOTS = folder, keep
            try:
                with machine():
                    target = hs.write_snapshot(snap)
                after = {p.name: p.read_text(encoding="utf-8") for p in sorted(folder.glob("*"))}
                # A file that was there and still is, as it was, is not worth quoting back.
                files = {n: ("<untouched>" if before.get(n) == t else t) for n, t in after.items()}
            finally:
                hs.SNAPSHOTS, hs.KEEP_SNAPSHOTS = saved
        expect = {"written": target.name if target else None, "files": files}
        add(
            cases,
            name,
            "writeSnapshotFlow",
            [{"existing": existing, "snap": snap, "keep": keep, "stamp": STAMP}],
            expect,
        )

    run("the first snapshot", {}, full)
    run("a snapshot with no spaces is never written", {}, {"taken": TAKEN, "spaces": []})
    run("one that matches the newest is not written", {"20261220T100000.json": full}, full)
    run("one that differs only in titles is not written", {"20261220T100000.json": full}, retitled)
    run("one that differs is written", {"20261220T100000.json": full}, changed)
    run("only the newest by name is compared", {"20261220T100000.json": changed, "20261219T100000.json": full}, changed)
    run(
        "an older file that matches does not block a new one",
        {"20261220T100000.json": changed, "20261221T000000.json": full},
        changed,
    )
    run(
        "the oldest are removed past the limit", {f"2026121{i}T100000.json": full for i in range(1, 5)}, changed, keep=3
    )
    run(
        "a non-snapshot file is not counted or removed",
        {"20261220T100000.json": full, "notes.txt": "keep me"},
        changed,
        keep=1,
    )
    write("snapshot-files", cases)


# --- process tree and sessions ----------------------------------------------------------------------


def process_tree() -> None:
    cases: Cases = []
    tree = {5: 4, 4: 3, 3: 2, 2: 1, 9: 9, 8: 7, 7: 8, 0: 0}
    for name, pid, ancestor in [
        ("a pid is its own ancestor", 5, 5),
        ("a parent", 5, 4),
        ("a distant ancestor", 5, 1),
        ("not an ancestor", 5, 8),
        ("a pid that is not in the table", 99, 1),
        ("a pid that is not in the table, asked about itself", 99, 99),
        ("a process that is its own parent", 9, 1),
        ("a cycle that never reaches the ancestor", 8, 1),
        ("a cycle containing the ancestor", 8, 7),
        ("pid zero", 0, 0),
        ("the ancestor is zero", 5, 0),
    ]:
        add(cases, name, "descendsFrom", [pid, ancestor, pairs(tree)], hs.descends_from(pid, ancestor, tree))

    ps_text = "    1     0\n  100     1\n  101   100\n\nnot a row\n  x  2\n  7 y\n   42   7  \n"
    ps_cases = [
        ("rows of pid and parent", ps_text),
        ("nothing", ""),
        ("one row", "5 4\n"),
        ("a pid that repeats keeps the last", "5 4\n5 3\n"),
    ]
    saved_run = hs.subprocess.run

    class _Done:
        def __init__(self, stdout: str) -> None:
            self.stdout = stdout

    for name, text in ps_cases:
        hs.subprocess.run = lambda *_a, out=text, **_k: _Done(out)
        try:
            got = hs._ps_parents()
        finally:
            hs.subprocess.run = saved_run
        add(cases, name, "parseProcessTable", [text], pairs(got))

    boot_s = 1_766_000_000.0

    def live(texts: list[str], running: list[int], boot: float) -> list[Json]:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for i, text in enumerate(texts):
                (folder / f"{i:03d}.json").write_text(text, encoding="utf-8")
            saved = (hs.CLAUDE_SESSIONS, hs.boot_time, hs.parent_pids)
            hs.CLAUDE_SESSIONS = folder
            hs.boot_time = lambda: boot
            hs.parent_pids = lambda: dict.fromkeys(running, 1)
            try:
                found = hs.running_claude_sessions()
            finally:
                hs.CLAUDE_SESSIONS, hs.boot_time, hs.parent_pids = saved
        return sorted(found, key=lambda s: str(s["sessionId"]))  # the folder's order is the OS's

    start = ms(boot_s) + 10_000

    def record(**fields: Any) -> str:
        return json.dumps(fields)

    scenarios: list[tuple[str, list[str], list[int]]] = [
        ("a record of a process running now", [record(pid=22, sessionId="s1", startedAt=start)], [22]),
        ("a record whose process is gone", [record(pid=33, sessionId="s1", startedAt=start)], [22]),
        (
            "a record from before the boot, its pid reused",
            [record(pid=22, sessionId="s1", startedAt=ms(boot_s) - 500_000)],
            [22],
        ),
        (
            "a record started within the slack before the boot",
            [record(pid=22, sessionId="s1", startedAt=ms(boot_s) - 59_000)],
            [22],
        ),
        (
            "a record started exactly at the edge of the slack",
            [record(pid=22, sessionId="s1", startedAt=ms(boot_s) - 60_000)],
            [22],
        ),
        (
            "a record started a millisecond before the slack",
            [record(pid=22, sessionId="s1", startedAt=ms(boot_s) - 60_001)],
            [22],
        ),
        ("a record with no start time", [record(pid=22, sessionId="s1")], [22]),
        ("a record with a start time of zero", [record(pid=22, sessionId="s1", startedAt=0)], [22]),
        ("a record with no session id", [record(pid=22, startedAt=start)], [22]),
        ("a record with an empty session id", [record(pid=22, sessionId="", startedAt=start)], [22]),
        ("a record with no pid", [record(sessionId="s1", startedAt=start)], [22]),
        ("a record whose pid is zero", [record(pid=0, sessionId="s1")], [0]),
        ("a record that is not an object", ["[1, 2]", "7", '"x"', "null"], [22]),
        ("a record that is not JSON", ["{not json", ""], [22]),
        ("a pid written as text", [record(pid="22", sessionId="s1", startedAt=start)], [22]),
        (
            "several records",
            [
                record(pid=22, sessionId="s1", startedAt=start, cwd="/a"),
                record(pid=40, sessionId="s2", startedAt=start),
                record(pid=23, sessionId="s3", startedAt=start),
            ],
            [22, 23],
        ),
        ("no records", [], [22]),
    ]
    for name, texts, running in scenarios:
        add(cases, name, "liveSessions", [texts, running, ms(boot_s)], live(texts, running, boot_s))
    write("process-tree", cases)


# --- resume ---------------------------------------------------------------------------------------


def resume() -> None:
    cases: Cases = []
    pwsh = ["pwsh.exe", "-NoExit", "-Command", "hook"]
    for name, saved, platform, shell in [
        ("herdr's PowerShell hook is kept", pwsh, "win32", None),
        ("the hook is kept on any platform", pwsh, "linux", "/bin/zsh"),
        ("-Command in capitals", ["pwsh", "-NoExit", "-COMMAND", "hook"], "linux", None),
        ("a shell on Windows that is no PowerShell", ["cmd.exe"], "win32", None),
        ("no argv on Windows", [], "win32", None),
        ("a unix shell stays a shell after claude", ["/bin/zsh", "-l"], "linux", None),
        ("the user's shell when the pane had none", [], "linux", "/bin/fish"),
        ("sh when nothing is known", [], "linux", None),
        ("an empty first argument falls back to the user's shell", [""], "linux", "/bin/dash"),
        ("a macOS shell", ["/bin/zsh"], "darwin", None),
        ("-Command as the only argument", ["-Command"], "linux", "/bin/bash"),
        ("-Command last with nothing before it to run", ["pwsh", "-Command"], "linux", "/bin/bash"),
    ]:
        with machine(platform=platform, shell=shell):
            got = hs.resume_argv(saved, "s-abc")
        add(cases, name, "resumeArgv", [saved, "s-abc", {"platform": platform, "shell": shell}], got)

    for name, argv, cwd, platform in [
        ("PowerShell with a quote in the folder", ["C:/scoop/shims/pwsh.exe", "-NoExit"], "C:/it's here", "win32"),
        ("Windows PowerShell", ["C:/Windows/powershell.exe"], "C:/work", "win32"),
        ("a unix shell with a quote in the folder", ["/bin/bash"], "/it's", "linux"),
        ("a unix shell with a space in the folder", ["/bin/zsh", "-l"], "/my work/dir", "linux"),
        ("no folder", ["/bin/bash"], None, "linux"),
        ("an empty folder", ["/bin/bash"], "", "linux"),
        ("no argv on Windows is PowerShell", [], "C:/work", "win32"),
        ("no argv on unix is a unix shell", [], "/work", "linux"),
        ("a shell on Windows that is no PowerShell", ["C:/Program Files/Git/bin/bash.exe"], "C:/work", "win32"),
        ("pwsh in capitals", ["/usr/bin/PWSH"], "/work", "linux"),
        ("a folder of two quotes", ["/bin/sh"], "/a''b", "linux"),
        ("a PowerShell folder of two quotes", ["pwsh"], "C:/a''b", "linux"),
    ]:
        with machine(platform=platform):
            got = hs.resume_line(argv, cwd, "s-abc")
        add(cases, name, "resumeLine", [argv, cwd, "s-abc", {"platform": platform, "shell": None}], got)

    def saved_space(**extra: Any) -> Json:
        """A space as saved before a reboot: t2 ran session s-old, t1 was a plain shell."""
        return {
            "id": "sp1",
            "tabs": [
                {"panes": [{"terminal": "t1", "live": True, "cwd": "/work/payments-api"}]},
                {
                    "panes": [
                        {
                            "terminal": "t2",
                            "live": True,
                            "cwd": "/w",
                            "claude": {"session": "s-old", "cwd": "/work/payments-api"},
                            **extra,
                        }
                    ]
                },
            ],
        }

    def recovered(**t2: Any) -> list[Json]:
        shell = ["/bin/zsh", "-l"]
        return [
            {"address": "t1", "state": "live", "pid": 10, "argv": shell},
            {"address": "t2", "state": "live", "pid": 20, "argv": shell, **t2},
        ]

    def in_place(
        name: str,
        space_: Json,
        terms: list[Json],
        claude: list[Json],
        tree: dict[int, int],
        transcripts: list[str],
        platform: str = "linux",
    ) -> None:
        with machine(platform=platform, shell="/bin/zsh", transcripts=transcripts):
            got = hs.resumes_in_place(space_, terms, claude, tree)
        add(
            cases,
            name,
            "resumesInPlace",
            [space_, terms, claude, pairs(tree), transcripts, {"platform": platform, "shell": "/bin/zsh"}],
            got,
        )

    old = ["s-old"]
    in_place("the resume is typed into the recovered shell", saved_space(), recovered(), [], {}, old)
    in_place(
        "a claude running under the pane leaves it alone",
        saved_space(),
        recovered(),
        [session(22, "s-other")],
        {22: 21, 21: 20},
        old,
    )
    in_place(
        "a claude that is not under the pane does not",
        saved_space(),
        recovered(),
        [session(77, "s-other")],
        {77: 1},
        old,
    )
    in_place(
        "the session running anywhere is skipped", saved_space(), recovered(), [session(99, "s-old")], {99: 1}, old
    )
    in_place("a working pane is skipped", saved_space(), recovered(status={"state": "working"}), [], {}, old)
    in_place("a blocked pane is skipped", saved_space(), recovered(status={"state": "blocked"}), [], {}, old)
    in_place("an idle pane is not", saved_space(), recovered(status={"state": "idle"}), [], {}, old)
    in_place("a status of null is not busy", saved_space(), recovered(status=None), [], {}, old)
    in_place("a lost terminal is skipped", saved_space(), recovered(state="finished"), [], {}, old)
    in_place("no transcript means no resume", saved_space(), recovered(), [], {}, [])
    in_place(
        "a terminal with no pid is typed into",
        saved_space(),
        recovered(pid=None),
        [session(22, "s-other")],
        {22: 20},
        old,
    )
    in_place(
        "PowerShell on Windows",
        saved_space(),
        [{"address": "t2", "state": "live", "pid": 20, "argv": ["pwsh.exe", "-NoExit", "-Command", "h"]}],
        [],
        {},
        old,
        platform="win32",
    )
    in_place("the session's folder wins over the pane's", saved_space(), recovered(), [], {}, old)
    both = saved_space()
    both["tabs"][0]["panes"][0]["claude"] = {"session": "s-two", "cwd": None}
    in_place("two panes with sessions, one with no folder of its own", both, recovered(), [], {}, ["s-old", "s-two"])
    in_place(
        "a pane with a null terminal",
        {"id": "x", "tabs": [{"panes": [{"terminal": None, "claude": {"session": "s-old"}}]}]},
        recovered(),
        [],
        {},
        old,
    )
    in_place("a mod pane", {"id": "x", "tabs": [{"panes": [{"mod": {"mod": "files"}}]}]}, recovered(), [], {}, old)

    pane = {"argv": pwsh, "cwd": "/w", "claude": {"session": "s1", "cwd": "/w2"}}
    for name, pane_, running, transcripts, platform in [
        ("a session still running", pane, ["s1"], ["s1"], "win32"),
        ("a session to resume", pane, [], ["s1"], "win32"),
        ("a session with no transcript", pane, [], [], "win32"),
        ("a plain shell", {"argv": pwsh, "cwd": "/w"}, [], [], "win32"),
        ("a pane with no argv, on unix", {"cwd": "/w", "claude": {"session": "s1"}}, [], ["s1"], "linux"),
        (
            "a session with no folder falls back to the pane's",
            {"argv": ["/bin/bash"], "cwd": "/w", "claude": {"session": "s1"}},
            [],
            ["s1"],
            "linux",
        ),
        (
            "a pane with null argv",
            {"argv": None, "cwd": None, "claude": {"session": "s1", "cwd": None}},
            [],
            ["s1"],
            "win32",
        ),
        ("a pane with no folder at all", {}, [], [], "linux"),
    ]:
        with machine(platform=platform, shell="/bin/zsh", transcripts=transcripts):
            got = hs.pane_launch(pane_, set(running))
        add(cases, name, "paneLaunch", [pane_, running, transcripts, {"platform": platform, "shell": "/bin/zsh"}], got)

    survived, lost, mods_only = (
        saved_space(),
        {"id": "sp2", "tabs": [{"panes": [{"terminal": "t9", "live": True}]}]},
        {"id": "sp3", "tabs": [{"panes": [{"mod": {"mod": "files"}}]}]},
    )
    snap = {"spaces": [survived, lost, mods_only]}
    for name, existing, claude, tree in [
        ("a lost space and a resume in a surviving one", ["sp1"], [], {}),
        ("the session back already", ["sp1"], [session(22, "s-old")], {22: 20}),
        ("nothing survived", [], [], {}),
        ("everything survived", ["sp1", "sp2", "sp3"], [], {}),
    ]:
        document = {"value": {"spaces": [{"id": i} for i in existing]}}
        with machine(shell="/bin/zsh", transcripts=old):
            got = hs.pending_work(snap, document, recovered(), claude, tree)
        add(
            cases,
            name,
            "pendingWork",
            [snap, document, recovered(), claude, pairs(tree), old, {"platform": "linux", "shell": "/bin/zsh"}],
            got,
        )
    add(
        cases,
        "a layout with no value",
        "pendingWork",
        [snap, {}, recovered(), [], [], old, {"platform": "linux", "shell": "/bin/zsh"}],
        _pending(snap, {}, recovered(), old),
    )
    write("resume", cases)


def _pending(snap: Json, document: Json, terms: list[Json], transcripts: list[str]) -> int:
    with machine(shell="/bin/zsh", transcripts=transcripts):
        return hs.pending_work(snap, document, terms, [], {})


# --- the boot, the offer, the choice of snapshot -----------------------------------------------------


def boot() -> None:
    cases: Cases = []
    boot_s = 1_766_000_000.0
    for name, text in [
        ("no marker", None),
        ("the same boot", str(boot_s)),
        ("the same boot a moment later", str(boot_s + 0.4)),
        ("a minute apart is another boot", str(boot_s + 60.0)),
        ("just under a minute apart", str(boot_s + 59.9)),
        ("an earlier boot", str(boot_s - 50_000.0)),
        ("text that is no number", "soon"),
        ("an empty marker", ""),
        ("a marker with a line break", f"{boot_s}\n"),
    ]:
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "offered-boot"
            if text is not None:
                marker.write_text(text, encoding="utf-8")
            saved = hs.OFFERED
            hs.OFFERED = marker
            try:
                got = hs.offered_this_boot(boot_s)
            finally:
                hs.OFFERED = saved
        add(cases, name, "offeredThisBoot", [text, ms(boot_s)], got)

    def pick(name: str, files: dict[str, str], boot_s: float) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            for file_name, taken in files.items():
                (folder / file_name).write_text(json.dumps({"taken": taken, "spaces": []}), encoding="utf-8")
            saved = hs.SNAPSHOTS
            hs.SNAPSHOTS = folder
            try:
                with machine(boot_s=boot_s):
                    try:
                        got = hs.pick_snapshot(None).name
                    except SystemExit:
                        got = None
            finally:
                hs.SNAPSHOTS = saved
        entries = [[n, ms(datetime.fromisoformat(t).timestamp())] for n, t in sorted(files.items())]
        add(cases, name, "pickSnapshot", [entries, ms(boot_s)], got)

    boot_ = datetime.fromisoformat("2026-11-28T12:00:00+00:00").timestamp()
    pick(
        "the newest from before the boot",
        {
            "a.json": "2026-11-28T10:00:00+00:00",
            "b.json": "2026-11-28T11:00:00+00:00",
            "c.json": "2026-11-28T13:00:00+00:00",
        },
        boot_,
    )
    pick("none from before the boot", {"a.json": "2026-11-28T13:00:00+00:00"}, boot_)
    pick("no snapshots", {}, boot_)
    pick("one taken at the boot is not before it", {"a.json": "2026-11-28T12:00:00+00:00"}, boot_)
    pick(
        "the last by name, not by time",
        {"a.json": "2026-11-28T11:30:00+00:00", "b.json": "2026-11-28T10:00:00+00:00"},
        boot_,
    )
    pick("an offset in the file", {"a.json": "2026-11-28T14:30:00+03:00"}, boot_)
    write("boot", cases)


# --- flows: what the commands do and say, run end to end against stand-ins -----------------------------


class _Host:
    """Stand-ins for everything the restore and pending commands ask of Herdr and the machine."""

    def __init__(self, scenario: Json) -> None:
        self.s = scenario
        self.calls: list[list[Any]] = []
        self.made = 0
        self.attempts = 0
        self.new_terminals: list[str] = []

    def hc_call(self, *requests: tuple[str, Json]) -> list[Json]:
        if [r[0] for r in requests] == ["doc.get", "terminal.list"]:
            document = {"version": 7, "value": {"spaces": [{"id": i} for i in self.s["existing"]]}}
            return [document, {"terminals": self.s["terminals"]}]
        assert [r[0] for r in requests] == ["doc.get"]
        blocks = [block(f"pane-{t}", terminal=t) for t in self.new_terminals]
        return [doc(space("spx", "", None, tab("tbx", "", row(*blocks))))]

    def attempt(self) -> None:
        self.attempts += 1
        if self.attempts - 1 in self.s.get("fail", []):
            raise RuntimeError("it did not start")

    def app_do(self, command: str, args: Json) -> Json:
        self.calls.append(["appDo", command, args])
        self.attempt()
        self.made += 1
        terminal_ = f"n{self.made}"
        self.new_terminals.append(terminal_)
        reply: Json = {"terminal": terminal_}
        if command == "space.new":
            reply["space"] = f"spn{self.made}"
        return reply

    def hc_send(self, terminal_: str, text: str) -> None:
        self.calls.append(["hcSend", terminal_, text])
        self.attempt()


def restore_scenario() -> Json:
    """Two lost spaces (one a split with a session to resume), one that survived with a session
    to resume in place, and one that survived with nothing to do."""
    shell = ["/bin/zsh", "-l"]
    lost = space(
        "lost1",
        "payments",
        "/work/payments-api",
        tab(
            "tbA", "api", row(block("a1", terminal="t1"), column(block("a2", terminal="t2"), block("a3", mod="files")))
        ),
        tab("tbB", "", row(block("b1", terminal="t3"))),
    )
    snapshot = {
        "taken": "2026-11-20T09:30:00+00:00",
        "doc_version": 7,
        "spaces": [
            {
                "id": "lost1",
                "name": "payments",
                "folder": "/work/payments-api",
                "tabs": [
                    {
                        "id": "tbA",
                        "name": "api",
                        "panes": [
                            {
                                "direction": "right",
                                "terminal": "t1",
                                "live": True,
                                "argv": shell,
                                "cwd": "/work/payments-api",
                                "title": "x",
                                "claude": {"session": "s-one", "cwd": "/work/payments-api", "name": "n"},
                            },
                            {
                                "direction": "right",
                                "terminal": "t2",
                                "live": True,
                                "argv": shell,
                                "cwd": "/work/payments-api/src",
                                "title": "y",
                            },
                            {"direction": "down", "mod": {"mod": "files"}},
                        ],
                    },
                    {
                        "id": "tbB",
                        "name": "",
                        "panes": [
                            {
                                "direction": "right",
                                "terminal": "t3",
                                "live": True,
                                "argv": shell,
                                "cwd": "/work/payments-api",
                                "claude": {"session": "s-gone", "cwd": "/work/payments-api"},
                            },
                            {
                                "direction": "down",
                                "terminal": "t4",
                                "live": True,
                                "argv": shell,
                                "cwd": "/work/payments-api",
                                "claude": {"session": "s-running", "cwd": "/work/payments-api"},
                            },
                        ],
                    },
                ],
            },
            {
                "id": "kept1",
                "name": "",
                "folder": "/work/site",
                "tabs": [
                    {
                        "id": "tbC",
                        "name": "web",
                        "panes": [
                            {
                                "direction": "right",
                                "terminal": "t7",
                                "live": True,
                                "argv": shell,
                                "cwd": "/work/site",
                                "claude": {"session": "s-site", "cwd": "/work/site"},
                            }
                        ],
                    }
                ],
            },
            {
                "id": "kept2",
                "name": "docs",
                "folder": None,
                "tabs": [
                    {
                        "id": "tbD",
                        "name": "d",
                        "panes": [{"direction": "right", "terminal": "t8", "live": True, "argv": shell, "cwd": "/d"}],
                    }
                ],
            },
            {
                "id": "gone2",
                "name": "",
                "folder": None,
                "tabs": [{"id": "tbE", "name": "m", "panes": [{"direction": "right", "mod": {"mod": "files"}}]}],
            },
        ],
    }
    del lost
    return {
        "snapshotName": "20261120T093000.json",
        "snap": snapshot,
        "existing": ["kept1", "kept2"],
        "terminals": [
            {"address": "t7", "state": "live", "pid": 70, "argv": shell},
            {"address": "t8", "state": "live", "pid": 80, "argv": shell},
        ],
        "claude": [session(99, "s-running")],
        "parents": [[99, 1]],
        "transcripts": ["s-one", "s-site", "s-running"],
        "platform": "linux",
        "shell": "/bin/zsh",
        "dryRun": True,
        "fail": [],
        "bootMs": ms(datetime.fromisoformat("2026-11-28T12:00:00+00:00").timestamp()),
    }


def run_restore(s: Json) -> Json:
    host = _Host(s)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "snapshots"
        folder.mkdir()
        source = folder / s["snapshotName"]
        source.write_text(json.dumps(s["snap"]), encoding="utf-8")
        saved = {
            k: getattr(hs, k)
            for k in ("SNAPSHOTS", "hc_call", "running_claude_sessions", "parent_pids", "app_do", "hc_send")
        }
        hs.SNAPSHOTS = folder
        hs.hc_call = host.hc_call
        hs.running_claude_sessions = lambda: s["claude"]
        hs.parent_pids = lambda: table(s["parents"])
        hs.app_do = host.app_do
        hs.hc_send = host.hc_send
        out = io.StringIO()
        try:
            with (
                machine(
                    platform=s["platform"], shell=s["shell"], transcripts=s["transcripts"], boot_s=secs(s["bootMs"])
                ),
                contextlib.redirect_stdout(out),
            ):
                hs.cmd_restore(argparse.Namespace(snapshot=None, dry_run=s["dryRun"]))
        finally:
            for k, v in saved.items():
                setattr(hs, k, v)
    return {"stdout": out.getvalue().splitlines(), "calls": host.calls}


def restore_flow() -> None:
    cases: Cases = []
    base = restore_scenario()

    def add_run(name: str, **change: Any) -> None:
        s = {**base, **change}
        add(cases, name, "restoreFlow", [s], run_restore(s))

    add_run("a dry run says what would be made and types nothing")
    add_run("a restore makes the lost spaces and types into the survivors", dryRun=False)
    add_run("a space that fails to start is reported and the next goes on", dryRun=False, fail=[0])
    add_run("a split that fails is reported", dryRun=False, fail=[1])
    add_run("a resume that cannot be typed is reported", dryRun=False, fail=[4])
    add_run("PowerShell on Windows", dryRun=False, platform="win32", shell=None)
    add_run("nothing running, no transcripts", dryRun=True, transcripts=[], claude=[])
    only_kept = {**base["snap"], "spaces": [base["snap"]["spaces"][2]]}
    add_run("a space that survived with nothing to resume", snap=only_kept, existing=["kept2"])
    add_run(
        "every space survived and a session is still running",
        existing=["lost1", "kept1", "kept2", "gone2"],
        claude=[session(99, "s-running"), session(77, "s-site")],
        parents=[[99, 1], [77, 70]],
    )
    write("restore-flow", cases)


def run_pending(s: Json) -> Json:
    host = _Host(s)
    with tempfile.TemporaryDirectory() as tmp:
        state = Path(tmp)
        folder = state / "snapshots"
        folder.mkdir()
        for name, snap in s["snapshots"].items():
            (folder / name).write_text(json.dumps(snap), encoding="utf-8")
        marker = state / "offered-boot"
        if s["marker"] is not None:
            marker.write_text(s["marker"], encoding="utf-8")
        saved = {
            k: getattr(hs, k)
            for k in ("STATE", "SNAPSHOTS", "OFFERED", "hc_call", "running_claude_sessions", "parent_pids")
        }
        hs.STATE, hs.SNAPSHOTS, hs.OFFERED = state, folder, marker
        hs.hc_call = host.hc_call
        hs.running_claude_sessions = lambda: s["claude"]
        hs.parent_pids = lambda: table(s["parents"])
        out = io.StringIO()
        try:
            with (
                machine(
                    platform=s["platform"], shell=s["shell"], transcripts=s["transcripts"], boot_s=secs(s["bootMs"])
                ),
                contextlib.redirect_stdout(out),
            ):
                hs.cmd_pending(argparse.Namespace(once=s["once"]))
        finally:
            for k, v in saved.items():
                setattr(hs, k, v)
        wrote = marker.exists() and marker.read_text(encoding="utf-8") != s["marker"]
    return {"printed": int(out.getvalue()), "markerWritten": wrote}


def pending_flow() -> None:
    cases: Cases = []
    base = restore_scenario()
    older = {"taken": "2026-11-20T09:30:00+00:00", "spaces": base["snap"]["spaces"]}
    newer = {"taken": "2026-11-29T09:30:00+00:00", "spaces": []}
    scenario = {
        "snapshots": {"20261120T093000.json": older},
        "marker": None,
        "once": False,
        "existing": base["existing"],
        "terminals": base["terminals"],
        "claude": [],
        "parents": [],
        "transcripts": base["transcripts"],
        "platform": "linux",
        "shell": "/bin/zsh",
        "bootMs": base["bootMs"],
    }
    boot_s = secs(base["bootMs"])

    def add_run(name: str, **change: Any) -> None:
        s = {**scenario, **change}
        add(cases, name, "pendingFlow", [s], run_pending(s))

    add_run("work to do after a boot")
    add_run("the same, asked once", once=True)
    add_run("asked once, after an offer this boot", once=True, marker=str(boot_s))
    add_run("asked once, after an offer on an earlier boot", once=True, marker=str(boot_s - 90_000))
    add_run("asked once, with a marker that is no number", once=True, marker="soon")
    add_run("not asked once, after an offer this boot", marker=str(boot_s))
    add_run("no snapshot from before the boot", snapshots={"20261129T093000.json": newer})
    add_run("no snapshots at all", snapshots={})
    add_run("nothing left to restore", existing=["lost1", "kept1", "kept2", "gone2"], transcripts=[])
    write("pending-flow", cases)


# --- the namer's flow -------------------------------------------------------------------------------------


def run_name_tabs(s: Json) -> Json:
    asked: list[list[str]] = []
    renames: list[Any] = []
    answers = s["answers"]

    def ask(current: str, session_: Json) -> str | None:
        asked.append([current, namer.question(current, session_)])
        return answers.get(current, answers.get("*"))

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        projects = root / "projects" / "p"
        projects.mkdir(parents=True)
        for session_id, info in s["transcripts"].items():
            path = projects / f"{session_id}.jsonl"
            path.write_bytes(("\n".join(info["lines"]) + "\n").encode("utf-8"))
            os.utime(path, (info["mtimeMs"] / 1000, info["mtimeMs"] / 1000))
        saved = (hs.CLAUDE_PROJECTS, namer.STATE_FILE, namer.ask, namer.hs.app_do, namer.sources.screen_text, hs.STATE)
        hs.CLAUDE_PROJECTS = root / "projects"
        namer.STATE_FILE = root / "names.json"
        namer.ask = ask
        namer.hs.app_do = lambda command, args: renames.append(["appDo", command, args])
        namer.sources.screen_text = lambda terminal_: s["screens"][terminal_]
        env_saved = os.environ.get("HERDR_NAMER_COMMAND")
        if s["namerCommand"]:
            os.environ["HERDR_NAMER_COMMAND"] = s["namerCommand"]
        else:
            os.environ.pop("HERDR_NAMER_COMMAND", None)
        state = {k: py_kept(v) for k, v in s["state"].items()}
        try:
            said = namer.name_tabs(s["tabs"], state, force=s["force"], dry_run=s["dryRun"], now=secs(s["nowMs"]))
        finally:
            hs.CLAUDE_PROJECTS, namer.STATE_FILE, namer.ask, namer.hs.app_do, namer.sources.screen_text, hs.STATE = (
                saved
            )
            if env_saved is None:
                os.environ.pop("HERDR_NAMER_COMMAND", None)
            else:
                os.environ["HERDR_NAMER_COMMAND"] = env_saved
    return {"said": said, "renames": renames, "asked": asked, "state": {k: kept_ms(v) for k, v in state.items()}}


def name_flow() -> None:
    cases: Cases = []
    release = "now cut the release and tag it for everyone to install"

    def transcript(*prompts: str, rename: bool = False, mtime_ms: int = 1_797_761_000_000, start: int = 1) -> Json:
        lines = [line(said(p, start + i)) for i, p in enumerate(prompts)]
        if rename:
            lines.insert(0, line({"type": "custom-title", "customTitle": "mine"}))
        return {"lines": lines, "mtimeMs": mtime_ms}

    def tab_(
        tab_id: str, name: str, session_id: str, app: str = "claude-code", terminal_: str = "t1", turn_: int = 0
    ) -> Json:
        return {
            "tab": tab_id,
            "name": name,
            "title": "Old title",
            "session": session_id,
            "app": app,
            "terminal": terminal_,
            "turn": turn_,
        }

    base: Json = {
        "tabs": [],
        "state": {},
        "force": False,
        "dryRun": False,
        "nowMs": 1_797_761_100_000,
        "transcripts": {},
        "screens": {},
        "answers": {"*": "Cut the release"},
        "namerCommand": None,
    }
    jan = 1_797_761_000_000

    def scenario(name: str, **change: Any) -> None:
        s = {**base, **change}
        add(cases, name, "nameTabsFlow", [s], run_name_tabs(s))

    two = {"s1": transcript("start", release), "s2": transcript("start", release)}
    scenario(
        "due tabs are renamed and remembered",
        tabs=[tab_("a", "Old title", "s1"), tab_("b", "typed by me", "s2")],
        transcripts=two,
    )
    scenario(
        "a name set here before that the model confirms is kept",
        tabs=[tab_("a", "Cut the release", "s1")],
        transcripts=two,
        state={"s1": {"name": "Cut the release", "checked": 0, "seen": 0, "mtime": 5}},
    )
    scenario(
        "a model that answers nothing leaves the tab and still remembers the look",
        tabs=[tab_("a", "Old title", "s1")],
        transcripts=two,
        answers={},
    )
    scenario(
        "a session looked at is not looked at again while its transcript is unchanged",
        tabs=[tab_("a", "Cut the release", "s1")],
        transcripts=two,
        state={"s1": {"name": "Cut the release", "checked": jan - 1000, "seen": jan, "mtime": jan}},
    )
    scenario(
        "a session whose transcript moved is looked at again",
        tabs=[tab_("a", "Cut the release", "s1")],
        transcripts={"s1": transcript("start", release, release, release, mtime_ms=jan + 5000)},
        state={"s1": {"name": "Cut the release", "checked": jan - 1000, "seen": 1_797_760_800_000, "mtime": jan}},
    )
    scenario(
        "a session named with /rename is left alone",
        tabs=[tab_("a", "Old title", "s1")],
        transcripts={"s1": transcript("start", release, rename=True)},
    )
    scenario("no transcript", tabs=[tab_("a", "Old title", "ghost")])
    scenario("no requests yet", tabs=[tab_("a", "Old title", "s1")], transcripts={"s1": {"lines": [], "mtimeMs": jan}})
    scenario("nothing new enough", tabs=[tab_("a", "Old title", "s1")], transcripts={"s1": transcript("yes", "ok")})
    scenario(
        "a dry run says what would be named and calls no model",
        tabs=[tab_("a", "Old title", "s1")],
        transcripts=two,
        dryRun=True,
    )
    scenario(
        "only three are asked a run, the rest wait",
        tabs=[tab_(c, "Old title", f"s{c}") for c in "abcde"],
        transcripts={f"s{c}": transcript("start", release) for c in "abcde"},
    )
    scenario(
        "force names every session",
        force=True,
        tabs=[tab_(c, "Old title", f"s{c}") for c in "abcde"],
        transcripts={f"s{c}": transcript("start", release) for c in "abcde"},
    )
    scenario(
        "another agent needs a model chosen for it",
        tabs=[tab_("a", "Old title", "terminal:t9", app="copilot", terminal_="t9", turn_=4)],
        screens={"t9": "adding a parser"},
    )
    scenario(
        "another agent with a model chosen",
        tabs=[tab_("a", "Old title", "terminal:t9", app="copilot", terminal_="t9", turn_=4)],
        screens={"t9": "adding a parser"},
        namerCommand="ollama run small",
    )
    scenario(
        "another agent not yet two turns in",
        tabs=[tab_("a", "Old title", "terminal:t9", app="copilot", terminal_="t9", turn_=1)],
        screens={"t9": "x"},
        namerCommand="ollama run small",
    )
    scenario(
        "another agent looked at, then not again until it moved",
        tabs=[tab_("a", "Named", "terminal:t9", app="copilot", terminal_="t9", turn_=4)],
        screens={"t9": "x"},
        namerCommand="m",
        state={"terminal:t9": {"name": "Named", "checked": jan, "turn": 4}},
    )
    scenario("a tab with no name", tabs=[tab_("a", "", "s1")], transcripts=two)
    scenario("the agent's own name is replaced", tabs=[tab_("a", "Claude Code", "s1")], transcripts=two)
    write("namer-flow", cases)


def main() -> None:
    iso_time()
    namer_decisions()
    transcript_pure()
    transcript_session()
    snapshot_pure()
    snapshot_files()
    process_tree()
    resume()
    boot()
    restore_flow()
    pending_flow()
    name_flow()


if __name__ == "__main__":
    main()
