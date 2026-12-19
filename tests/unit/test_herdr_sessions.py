"""Unit tests for the herdr-sessions mod's helper, config/herdr-app/mods/herdr-sessions/herdr_sessions.py.

The helper ships inside the mod folder and runs on whatever Python it meets, so it is loaded by
path rather than imported from `tasks`. Nothing here talks to Herdr: the layout document, the
terminal list, Claude Code's session records and the process tree are all passed in, and
snapshots are written under tmp_path.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any, no-any-return-implicit]
# Structural: a module loaded by path is a bare ModuleType, so every name read from it is Any,
# and the fixtures are JSON shaped like herdr-core's replies, which is what the helper types as Any.

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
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


def _saved_space() -> dict[str, Any]:
    """A space as saved before a reboot: t2 ran Claude session s-old, t1 was a plain shell."""
    return {
        "id": "sp1",
        "tabs": [
            {"panes": [{"terminal": "t1", "live": True, "cwd": "/work/repo"}]},
            {
                "panes": [
                    {"terminal": "t2", "live": True, "cwd": "/w", "claude": {"session": "s-old", "cwd": "/work/repo"}},
                ]
            },
        ],
    }


def _recovered(**t2: Any) -> list[dict[str, Any]]:
    """After the reboot: both terminals recovered as shells at the same address."""
    shell = ["/bin/zsh", "-l"]
    return [
        {"address": "t1", "state": "live", "pid": 10, "argv": shell},
        {"address": "t2", "state": "live", "pid": 20, "argv": shell, **t2},
    ]


@pytest.fixture
def transcripts(monkeypatch) -> None:
    monkeypatch.setattr(hs, "transcript_exists", lambda _: True)


def test_resumes_in_place_types_the_resume_into_the_recovered_shell(transcripts):
    """A space that survived a reboot keeps its panes, so the session is resumed where it was."""
    assert hs.resumes_in_place(_saved_space(), _recovered(), [], {}) == [
        ("t2", "cd '/work/repo' && claude --resume s-old", "claude --resume s-old"),
    ]


def test_resumes_in_place_leaves_a_pane_alone_while_any_claude_runs_under_it(transcripts):
    """A new session started by hand in the pane must not get a second claude typed into it."""
    claude = [{"pid": 22, "sessionId": "s-other"}]
    assert hs.resumes_in_place(_saved_space(), _recovered(), claude, {22: 21, 21: 20}) == []


def test_resumes_in_place_skips_a_running_session_a_busy_pane_and_a_lost_terminal(transcripts):
    running = [{"pid": 99, "sessionId": "s-old"}]
    assert hs.resumes_in_place(_saved_space(), _recovered(), running, {99: 1}) == []
    assert hs.resumes_in_place(_saved_space(), _recovered(status={"state": "working"}), [], {}) == []
    assert hs.resumes_in_place(_saved_space(), _recovered(state="finished"), [], {}) == []


def test_resumes_in_place_needs_the_transcript(monkeypatch):
    monkeypatch.setattr(hs, "transcript_exists", lambda _: False)
    assert hs.resumes_in_place(_saved_space(), _recovered(), [], {}) == []


def test_resume_line_changes_folder_the_way_the_pane_shell_does():
    pwsh = ["C:/scoop/shims/pwsh.exe", "-NoExit", "-Command", "hook"]
    assert hs.resume_line(pwsh, "C:/it's here", "s1") == "Set-Location -LiteralPath 'C:/it''s here'; claude --resume s1"
    assert hs.resume_line(["/bin/bash"], "/it's", "s1") == "cd '/it'\\''s' && claude --resume s1"
    assert hs.resume_line(["/bin/bash"], None, "s1") == "claude --resume s1"


def test_pending_work_counts_lost_spaces_and_resumes_in_surviving_ones(transcripts):
    survived = _saved_space()
    lost = {"id": "sp2", "tabs": [{"panes": [{"terminal": "t9", "live": True}]}]}
    mods_only = {"id": "sp3", "tabs": [{"panes": [{"mod": {"mod": "files"}}]}]}
    snap = {"spaces": [survived, lost, mods_only]}
    doc = {"value": {"spaces": [{"id": "sp1"}]}}
    assert hs.pending_work(snap, doc, _recovered(), [], {}) == 2
    claude_back = [{"pid": 22, "sessionId": "s-old"}]
    assert hs.pending_work(snap, doc, _recovered(), claude_back, {22: 20}) == 1


@pytest.fixture
def offered(tmp_path, monkeypatch) -> Path:
    marker = tmp_path / "offered-boot"
    monkeypatch.setattr(hs, "OFFERED", marker)
    return marker


def test_offered_this_boot_tolerates_the_boot_time_jitter_but_not_a_new_boot(offered):
    """The Windows boot time comes from an uptime counter, so it moves by milliseconds per read."""
    assert not hs.offered_this_boot(1000.0)
    offered.write_text("1000.4", encoding="utf-8")
    assert hs.offered_this_boot(1000.0)
    assert not hs.offered_this_boot(5000.0)


def test_pending_once_answers_nonzero_only_the_first_time_per_boot(offered, snapshots, monkeypatch, capsys):
    snapshots.mkdir()
    lost = {"id": "sp2", "tabs": [{"panes": [{"terminal": "t9", "live": True}]}]}
    snap = {"taken": "2026-11-30T03:00:00+00:00", "spaces": [lost]}
    (snapshots / "a.json").write_text(json.dumps(snap), encoding="utf-8")
    monkeypatch.setattr(hs, "STATE", offered.parent)
    monkeypatch.setattr(hs, "boot_time", lambda: hs.datetime.fromisoformat("2026-11-30T09:00:00+00:00").timestamp())
    monkeypatch.setattr(hs, "hc_call", lambda *_: [{"value": {"spaces": []}}, {"terminals": []}])
    monkeypatch.setattr(hs, "running_claude_sessions", list)
    monkeypatch.setattr(hs, "parent_pids", dict)
    args = hs.argparse.Namespace(once=True)
    hs.cmd_pending(args)
    hs.cmd_pending(args)
    assert capsys.readouterr().out.split() == ["1", "0"]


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


_UNIX_SHELLS = [s for s in (shutil.which(n) for n in ("sh", "bash", "zsh")) if s and sys.platform != "win32"]


@pytest.fixture
def fake_claude(tmp_path, monkeypatch) -> Path:
    """A `claude` first on PATH that logs its folder and arguments. Answers the log's path."""
    log = tmp_path / "claude.log"
    exe = tmp_path / "bin" / "claude"
    exe.parent.mkdir()
    exe.write_text(f'#!/bin/sh\nprintf "%s|%s\\n" "$PWD" "$*" >> "{log}"\n', encoding="utf-8")
    exe.chmod(0o755)
    monkeypatch.setenv("PATH", f"{exe.parent}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("HOME", str(tmp_path))  # no shell reads the real startup files
    monkeypatch.setenv("ZDOTDIR", str(tmp_path))
    return log


@pytest.mark.parametrize("shell", _UNIX_SHELLS)
def test_resume_argv_runs_claude_then_leaves_a_shell(shell, fake_claude, tmp_path):
    argv = hs.resume_argv([shell], "abc")
    done = subprocess.run(argv, cwd=tmp_path, input="echo still-a-shell\n", capture_output=True, text=True, check=True)
    assert fake_claude.read_text(encoding="utf-8") == f"{tmp_path}|--resume abc\n"
    assert done.stdout == "still-a-shell\n"


@pytest.mark.parametrize("shell", _UNIX_SHELLS)
def test_resume_line_resumes_in_a_folder_with_a_space_and_a_quote(shell, fake_claude, tmp_path):
    folder = tmp_path / "it's here"
    folder.mkdir()
    subprocess.run([shell, "-c", hs.resume_line([shell], str(folder), "abc")], check=True)
    assert fake_claude.read_text(encoding="utf-8") == f"{folder}|--resume abc\n"
