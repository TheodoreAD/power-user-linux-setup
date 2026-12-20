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
    sys.modules[name] = module  # namer imports herdr_sessions as the script beside it
    spec.loader.exec_module(module)
    return module


_ = _load("herdr_sessions")
namer = _load("namer")


def _said(text: str, minute: int, **extra: object) -> dict[str, object]:
    return {"type": "user", "timestamp": f"2026-12-20T10:{minute:02d}:00+00:00", "message": {"content": text}, **extra}


def _transcript(path: Path, records: Sequence[object]) -> Path:
    _ = path.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in records), encoding="utf-8")
    return path


def test_a_session_is_read_as_what_its_person_typed(tmp_path):
    attached = {"type": "queued_command", "commandMode": "prompt", "prompt": "and this"}
    queued = {"type": "attachment", "attachment": attached}
    records = [
        _said("fix the login", 1),
        _said("<command-name>/clear</command-name>", 2),
        _said("a note", 3, isMeta=True),
        {"type": "user", "message": {"content": [{"type": "tool_result", "content": "output"}]}},
        queued,
        {"type": "system", "subtype": "away_summary", "content": "Fixing the login."},
    ]

    session = namer.read_session(_transcript(tmp_path / "s.jsonl", records))

    assert [said for _, said in session["prompts"]] == ["fix the login", "and this"]
    assert (session["recap"], session["renamed"]) == ("Fixing the login.", False)


def test_a_session_named_with_rename_is_known(tmp_path):
    records = [{"type": "custom-title", "customTitle": "mine"}, _said("go", 1)]

    assert namer.read_session(_transcript(tmp_path / "s.jsonl", records))["renamed"]


@pytest.mark.parametrize(
    ("name", "ours"),
    [("", True), ("Old title", True), ("Claude Code", True), ("Named by us", True), ("my own words", False)],
    ids=["unnamed", "the terminal's title", "the agent's name", "set here before", "typed"],
)
def test_only_a_name_nobody_typed_is_replaced(name, ours):
    assert namer.replaceable(name, "\u2733 Old title", {"name": "Named by us"}) is ours


@pytest.mark.parametrize(
    ("new", "waited", "due"),
    [(0, 9999, False), (1, 60, False), (1, 1500, True), (3, 0, True)],
    ids=["nothing new", "one, just looked", "one, a while ago", "three at once"],
)
def test_a_session_is_looked_at_once_it_has_said_enough(new, waited, due):
    session = {"prompts": [(float(i), "x") for i in range(new)]}

    assert namer.due(session, {"seen": -1.0, "checked": 1000.0}, 1000.0 + waited) is due


def test_due_tabs_are_renamed_and_remembered(tmp_path, monkeypatch):
    projects = tmp_path / "projects" / "p"
    projects.mkdir(parents=True)
    _ = _transcript(projects / "s1.jsonl", [_said("start", 1), _said("now the release", 2)])
    _ = _transcript(projects / "s2.jsonl", [_said("start", 1), _said("more", 2)])
    monkeypatch.setattr(namer.hs, "CLAUDE_PROJECTS", tmp_path / "projects")
    monkeypatch.setattr(namer, "STATE_FILE", tmp_path / "names.json")
    monkeypatch.setattr(namer, "ask", lambda _current, _session: "Cut the release")
    renames = []
    monkeypatch.setattr(namer.hs, "app_do", lambda command, args: renames.append((command, args)))
    tabs = [
        {"tab": "a", "name": "Old title", "title": "Old title", "session": "s1"},
        {"tab": "b", "name": "typed by me", "title": "Old title", "session": "s2"},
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
