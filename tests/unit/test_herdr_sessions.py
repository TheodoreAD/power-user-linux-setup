"""Unit tests for what is left of the herdr-sessions mod's Python helper, herdr_sessions.py beside its main.js.

Only the process tree, the boot time and Claude Code's session records remain in it, for the
session-panel mod (see the helper's own docstring); the rest of the mod is JavaScript and is tested
under tests/herdr_mods/. The helper ships inside the mod folder and runs on whatever Python it meets,
so it is loaded by path rather than imported from `tasks`. Nothing here talks to Herdr.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any, no-any-return-implicit]
# Structural: a module loaded by path is a bare ModuleType, so every name read from it is Any.

import importlib.util
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from types import ModuleType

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


@pytest.fixture
def records(tmp_path, monkeypatch) -> Path:
    """Claude Code's session folder, on a machine that booted at 1000 s and runs pids 22 and 40."""
    folder = tmp_path / "sessions"
    folder.mkdir()
    monkeypatch.setattr(hs, "CLAUDE_SESSIONS", folder)
    monkeypatch.setattr(hs, "boot_time", lambda: 1000.0)
    monkeypatch.setattr(hs, "parent_pids", lambda: {22: 1, 40: 1})
    return folder


@pytest.mark.parametrize(
    ("pid", "started_s", "running"),
    [
        pytest.param(22, 2000, True, id="live"),
        pytest.param(22, 990, True, id="started-within-the-boot-time-slack"),
        pytest.param(33, 2000, False, id="process-gone"),
        pytest.param(40, 500, False, id="left-over-from-before-the-boot-pid-reused"),
    ],
)
def test_running_claude_sessions_ignores_leftover_records(records, pid, started_s, running):
    """A reboot leaves the records behind, and counting one as running made restore open a plain
    shell instead of resuming its session."""
    record = {"pid": pid, "sessionId": "s1", "startedAt": started_s * 1000}
    (records / f"{pid}.json").write_text(json.dumps(record), encoding="utf-8")
    assert [s["sessionId"] for s in hs.running_claude_sessions()] == (["s1"] if running else [])


def test_proc_parents_reads_the_parent_after_a_command_name_with_spaces_and_parens(tmp_path):
    (tmp_path / "42").mkdir()
    (tmp_path / "42" / "stat").write_text("42 (tmux: server (x)) S 7 42 42 0", encoding="utf-8")
    (tmp_path / "self").mkdir()
    assert hs._proc_parents(tmp_path) == {42: 7}


# --- against this machine, with nothing faked: the per-OS code runs only on its own OS ----------


def test_a_child_process_descends_from_this_one_in_the_real_process_tree():
    """How a pane's Claude session is found: its process descends from the pane's terminal."""
    child = subprocess.Popen([sys.executable, "-c", "import sys; sys.stdin.read()"], stdin=subprocess.PIPE)
    try:
        parents = hs.parent_pids()
        assert hs.descends_from(child.pid, os.getpid(), parents)
        assert parents[os.getpid()] == os.getppid()
    finally:
        child.communicate()


def test_boot_time_is_in_the_past_and_the_same_on_a_second_read():
    boot = hs.boot_time()
    assert 0 < boot < time.time()
    assert abs(hs.boot_time() - boot) < 1


def test_running_claude_sessions_counts_a_record_of_a_process_running_now(tmp_path, monkeypatch):
    monkeypatch.setattr(hs, "CLAUDE_SESSIONS", tmp_path)
    record = {"pid": os.getpid(), "sessionId": "s1", "startedAt": int(time.time() * 1000)}
    (tmp_path / "me.json").write_text(json.dumps(record), encoding="utf-8")
    assert [s["sessionId"] for s in hs.running_claude_sessions()] == ["s1"]
