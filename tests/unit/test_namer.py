"""Unit tests for the herdr-sessions mod's namer, config/herdr-app/mods/herdr-sessions/namer.py."""

import importlib.util
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest

_MOD = Path(__file__).parents[2] / "config" / "herdr-app" / "mods" / "herdr-sessions"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, _MOD / f"{name}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # namer imports its neighbours as the scripts beside it
    spec.loader.exec_module(module)
    return module


_ = _load("herdr_sessions")
sources = _load("sources")
namer = _load("namer")


def _said(text: str, minute: int, **extra: object) -> dict[str, object]:
    return {"type": "user", "timestamp": f"2026-12-20T10:{minute:02d}:00+00:00", "message": {"content": text}, **extra}


def _answer(text: str, tools: int = 0) -> dict[str, object]:
    blocks = [{"type": "text", "text": text}, *[{"type": "tool_use", "name": "Read"}] * tools]
    return {"type": "assistant", "message": {"content": blocks}}


def _turn(at: float, prompt: str = "x", calls: int = 0) -> dict[str, object]:
    return {"at": at, "prompt": prompt, "reply": "", "calls": calls}


def _transcript(path: Path, records: Sequence[object]) -> Path:
    _ = path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in records), encoding="utf-8")
    return path


def test_a_session_is_read_as_turns_of_what_was_asked_and_done(tmp_path):
    attached = {"type": "queued_command", "commandMode": "prompt", "prompt": "and this"}
    records = [
        _said("fix the login", 1),
        _answer("Looking.", tools=2),
        _said("<command-name>/clear</command-name>", 2),
        _said("a note", 3, isMeta=True),
        {"type": "user", "message": {"content": [{"type": "tool_result", "content": "output"}]}},
        _answer("Fixed it.", tools=1),
        {"type": "attachment", "attachment": attached},
        {"type": "system", "subtype": "away_summary", "content": "Fixing the login."},
    ]

    session = sources.claude_session(_transcript(tmp_path / "s.jsonl", records))

    first, second = session["turns"]
    assert (first["prompt"], first["reply"], first["calls"]) == ("fix the login", "Fixed it.", 3)
    assert (second["prompt"], second["calls"]) == ("and this", 0)
    assert (session["recap"], session["renamed"]) == ("Fixing the login.", False)


def test_a_session_named_with_rename_is_known(tmp_path):
    records = [{"type": "custom-title", "customTitle": "mine"}, _said("go", 1)]

    assert sources.claude_session(_transcript(tmp_path / "s.jsonl", records))["renamed"]


def test_the_question_reaches_back_past_short_turns_to_the_ones_that_counted():
    long = "move the upstream pin and re-port every one of our patches"
    turns = [_turn(0, long), *[_turn(i, "yes") for i in range(1, 4)]]

    asked = namer.question("Old", {"turns": turns, "recap": ""})

    assert long in asked
    assert asked.count("asked: yes") == 3


@pytest.mark.parametrize(
    ("name", "ours"),
    [("", True), ("Old title", True), ("Claude Code", True), ("Named by us", True), ("my own words", False)],
    ids=["unnamed", "the terminal's title", "the agent's name", "set here before", "typed"],
)
def test_only_a_name_nobody_typed_is_replaced(name, ours):
    assert namer.replaceable(name, "\u2733 Old title", {"name": "Named by us"}) is ours


@pytest.mark.parametrize(
    ("turns", "waited", "due"),
    [
        ([], 9999, False),
        ([_turn(1, "yes"), _turn(2, "go on"), _turn(3, "ok")], 9999, False),
        ([_turn(1, "yes", calls=5)], 60, False),
        ([_turn(1, "yes", calls=5)], 1500, True),
        ([_turn(1, calls=5), _turn(2, calls=3)], 0, True),
    ],
    ids=["nothing new", "only short replies", "one, just looked", "one, a while ago", "two that counted"],
)
def test_a_session_is_looked_at_once_it_has_moved(turns, waited, due):
    assert namer.due({"turns": turns}, {"seen": 0.0, "checked": 1000.0}, 1000.0 + waited) is due


def test_another_agent_is_only_read_when_a_model_was_chosen_for_it(monkeypatch):
    monkeypatch.setattr(namer.sources, "screen_text", lambda _terminal: "adding a parser")
    tab = {"app": "copilot", "terminal": "t9", "turn": 4}
    monkeypatch.delenv("HERDR_NAMER_COMMAND", raising=False)

    assert namer.look(tab, {}, 100.0, force=False)[2] == "copilot: set HERDR_NAMER_COMMAND to name it"
    monkeypatch.setenv("HERDR_NAMER_COMMAND", "ollama run small")
    session, mark, reason = namer.look(tab, {}, 100.0, force=False)
    assert (session["screen"], mark, reason) == ("adding a parser", {"turn": 4}, None)
    assert namer.model_command()[0] == ["ollama", "run", "small"]


def test_due_tabs_are_renamed_and_remembered(tmp_path, monkeypatch):
    projects = tmp_path / "projects" / "p"
    projects.mkdir(parents=True)
    release = "now cut the release and tag it for everyone to install"
    _ = _transcript(projects / "s1.jsonl", [_said("start", 1), _said(release, 2)])
    _ = _transcript(projects / "s2.jsonl", [_said("start", 1), _said(release, 2)])
    monkeypatch.setattr(namer.hs, "CLAUDE_PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(namer, "STATE_FILE", tmp_path / "names.json")
    monkeypatch.setattr(namer, "ask", lambda _current, _session: "Cut the release")
    renames = []
    monkeypatch.setattr(namer.hs, "app_do", lambda command, args: renames.append((command, args)))
    tabs = [
        {"tab": "a", "name": "Old title", "title": "Old title", "session": "s1", "app": "claude-code"},
        {"tab": "b", "name": "typed by me", "title": "Old title", "session": "s2", "app": "claude-code"},
    ]
    state: dict[str, object] = {}

    said = namer.name_tabs(tabs, state, force=False, dry_run=False, now=100.0)

    assert renames == [("tab.rename", {"id": "a", "name": "Cut the release"})]
    assert said == ["Old title -> Cut the release", "typed by me: left, its name was typed"]
    again = namer.name_tabs([tabs[0] | {"name": "Cut the release"}], state, force=False, dry_run=False, now=200.0)
    assert again == ["Cut the release: left, unchanged"]


@pytest.mark.parametrize(
    ("reply", "name"),
    [('"Cut the release."\n', "Cut the release"), ("", None), ("I cannot name this session because " * 3, None)],
    ids=["quoted", "empty", "a sentence"],
)
def test_a_reply_that_is_no_name_is_dropped(reply, name):
    assert namer.tidy(reply) == name


def test_another_agents_screen_is_read_as_its_words(monkeypatch):
    asked = []
    drawn = "\u256d\u2500\u2500\u256e\n\u2502 adding a parser \u2502\n\n\u2570\u2500\u2500\u256f\n"
    screen = {"text": drawn, "complete": True}
    monkeypatch.setattr(sources.hs, "hc_call", lambda request: asked.append(request) or [screen])

    assert sources.screen_text("t9") == "\u2502 adding a parser \u2502"
    assert asked == [("terminal.read", {"terminal": "t9", "lines": sources.SCREEN_LINES})]
