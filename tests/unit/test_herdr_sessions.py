"""Unit tests for the herdr-sessions mod's helper, config/herdr-app/mods/herdr-sessions/herdr_sessions.py.

The helper ships inside the mod folder and runs on whatever Python it meets, so it is loaded by
path rather than imported from `tasks`. Nothing here talks to Herdr: the layout document, the
terminal list, Claude Code's session records and the process tree are all passed in, and
snapshots are written under tmp_path.
"""

# pyright: reportAny=false, reportExplicitAny=false
# Structural: a module loaded by path is a bare ModuleType, so every name read from it is Any,
# and the fixtures are JSON shaped like herdr-core's replies, which is what the helper types as Any.

import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_HELPER = Path(__file__).parents[2] / "config" / "herdr-app" / "mods" / "herdr-sessions" / "herdr_sessions.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("herdr_sessions", _HELPER)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


hs = _load()


def _doc() -> dict[str, Any]:
    """One space with a plain tab and a tab split right then down."""
    return {
        "version": 7,
        "value": {
            "spaces": [
                {
                    "id": "sp1",
                    "name": "",
                    "folder": "/work/repo",
                    "tabs": [
                        {
                            "id": "tb1",
                            "name": "plain",
                            "root": {
                                "type": "row",
                                "children": [{"type": "block", "id": "p1", "content": {"terminal": "t1"}}],
                            },
                        },
                        {
                            "id": "tb2",
                            "name": "agent",
                            "root": {
                                "type": "row",
                                "children": [
                                    {"type": "block", "id": "p2", "content": {"terminal": "t2"}},
                                    {
                                        "type": "column",
                                        "children": [
                                            {"type": "block", "id": "p3", "content": {"terminal": "t3"}},
                                            {"type": "block", "id": "p4", "content": {"mod": "files"}},
                                        ],
                                    },
                                ],
                            },
                        },
                    ],
                }
            ]
        },
    }


def _terminals() -> list[dict[str, Any]]:
    shell = ["pwsh", "-NoExit", "-Command", "hook"]
    return [
        {"address": "t1", "state": "live", "pid": 10, "argv": shell, "cwd": "/work/repo", "title": "repo"},
        {"address": "t2", "state": "live", "pid": 20, "argv": shell, "cwd": "/work/repo", "title": "Fix login"},
        {"address": "t3", "state": "finished", "pid": 30, "argv": shell, "cwd": "/work/repo"},
    ]


# pid 22 (claude) <- 21 (the + menu's pwsh) <- 20 (terminal t2's shell)
_PARENTS = {22: 21, 21: 20, 20: 1, 10: 1}
_CLAUDE = [{"pid": 22, "sessionId": "s-new", "cwd": "/work/repo", "name": "fix", "updatedAt": 2}]


def test_pane_entries_records_the_split_direction_that_made_each_pane():
    root = _doc()["value"]["spaces"][0]["tabs"][1]["root"]
    assert [(p["id"], p["direction"]) for p in hs.pane_entries(root)] == [
        ("p2", "right"),
        ("p3", "right"),
        ("p4", "down"),
    ]


def test_build_snapshot_matches_a_claude_session_through_the_process_tree():
    """claude.exe is a grandchild of the terminal's shell, never the shell itself."""
    snap = hs.build_snapshot(_doc(), _terminals(), _CLAUDE, _PARENTS)
    plain, agent = snap["spaces"][0]["tabs"]
    assert "claude" not in plain["panes"][0]
    assert agent["panes"][0]["claude"] == {"session": "s-new", "cwd": "/work/repo", "name": "fix"}
    assert agent["panes"][1] == {"direction": "right", "terminal": "t3", "live": False}
    assert agent["panes"][2] == {"direction": "down", "mod": {"mod": "files"}}


def test_build_snapshot_takes_the_most_recently_updated_session_under_one_terminal():
    claude = [*_CLAUDE, {"pid": 23, "sessionId": "s-old", "updatedAt": 1}]
    snap = hs.build_snapshot(_doc(), _terminals(), claude, {**_PARENTS, 23: 20})
    assert snap["spaces"][0]["tabs"][1]["panes"][0]["claude"]["session"] == "s-new"


@pytest.fixture
def snapshots(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "snapshots"
    monkeypatch.setattr(hs, "SNAPSHOTS", folder)
    return folder


def test_write_snapshot_skips_one_that_differs_only_in_terminal_titles(snapshots):
    """Claude Code retitles its terminal as it works; that alone must not write a file per tick."""
    first = hs.build_snapshot(_doc(), _terminals(), _CLAUDE, _PARENTS)
    assert hs.write_snapshot(first)
    retitled = _terminals()
    retitled[1]["title"] = "Something else"
    assert hs.write_snapshot(hs.build_snapshot(_doc(), retitled, _CLAUDE, _PARENTS)) is None
    assert len(list(snapshots.glob("*.json"))) == 1


def test_write_snapshot_never_writes_an_empty_layout(snapshots):
    """After a Windows reboot the layout is empty; saving that would bury the one worth restoring."""
    assert hs.write_snapshot({"taken": "2026-11-28T10:00:00+00:00", "spaces": []}) is None
    assert not snapshots.exists()


def test_pick_snapshot_takes_the_newest_from_before_the_boot(snapshots, monkeypatch):
    snapshots.mkdir()
    for name, hour in [("a", 10), ("b", 11), ("c", 13)]:
        taken = f"2026-11-28T{hour}:00:00+00:00"
        (snapshots / f"{name}.json").write_text(json.dumps({"taken": taken, "spaces": []}), encoding="utf-8")
    boot = hs.datetime.fromisoformat("2026-11-28T12:00:00+00:00").timestamp()
    monkeypatch.setattr(hs, "boot_time", lambda: boot)
    assert hs.pick_snapshot(None).name == "b.json"


def test_resume_argv_keeps_herdrs_powershell_hook():
    argv = hs.resume_argv(["pwsh.exe", "-NoExit", "-Command", "hook"], "abc")
    assert argv == ["pwsh.exe", "-NoExit", "-Command", "hook; claude --resume abc"]


@pytest.mark.skipif(sys.platform == "win32", reason="the Unix fallback")
def test_resume_argv_on_unix_stays_a_shell_after_claude_exits():
    assert hs.resume_argv(["/bin/zsh", "-l"], "abc") == ["/bin/zsh", "-c", 'claude --resume abc; exec "/bin/zsh"']


def test_pane_launch_skips_a_session_that_is_still_running(monkeypatch):
    monkeypatch.setattr(hs, "transcript_exists", lambda _: True)
    pane = {"argv": ["pwsh", "-NoExit", "-Command", "hook"], "cwd": "/w", "claude": {"session": "s1", "cwd": "/w"}}
    assert hs.pane_launch(pane, {"s1"}) == ("/w", None, "shell (Claude session s1 still running)")
    assert hs.pane_launch(pane, set())[1] == ["pwsh", "-NoExit", "-Command", "hook; claude --resume s1"]


def test_proc_parents_reads_the_parent_after_a_command_name_with_spaces_and_parens(tmp_path):
    (tmp_path / "42").mkdir()
    (tmp_path / "42" / "stat").write_text("42 (tmux: server (x)) S 7 42 42 0", encoding="utf-8")
    (tmp_path / "self").mkdir()
    assert hs._proc_parents(tmp_path) == {42: 7}
