"""Unit tests for tasks/windows.py's PATH arithmetic and its refusals. The registry itself is not
touched here; `inv windows.configure-path` was run against the real user PATH on Windows. See
tests/README.md.
"""

import os
import sys

import pytest
from invoke import Exit, MockContext

from tasks import util, windows
from tests.platforms import EVERYWHERE

_EXPAND = {"USERPROFILE": r"C:\Users\me"}
_SHIMS = r"%USERPROFILE%\.local\share\venv-shims"


def test_a_declared_directory_goes_first_and_everything_else_keeps_its_order():
    entries = [r"C:\a", r"C:\b"]
    assert windows.with_dirs_first(entries, [_SHIMS], _EXPAND) == [_SHIMS, r"C:\a", r"C:\b"]


def test_an_existing_entry_is_moved_not_duplicated_however_it_is_spelled():
    # Already present as an absolute path, further down: recognised as the same directory.
    entries = [r"C:\a", r"C:\Users\me\.local\share\venv-shims\\", r"C:\b"]
    assert windows.with_dirs_first(entries, [_SHIMS], _EXPAND) == [_SHIMS, r"C:\a", r"C:\b"]


def test_empty_entries_are_dropped():
    assert windows.with_dirs_first(["", r"C:\a", ""], [_SHIMS], _EXPAND) == [_SHIMS, r"C:\a"]


def test_declared_dirs_are_spelled_relative_to_the_profile(monkeypatch):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {"packages": {"venv-shims": {"platforms": EVERYWHERE, "windows_path": ["~/.local/share/venv-shims"]}}},
    )
    monkeypatch.setattr(util, "load_overrides", dict)
    monkeypatch.setattr(util, "_excluded_tags", set)

    assert windows.declared_dirs() == [_SHIMS]


def test_what_an_installer_changed_reaches_this_process(monkeypatch):
    monkeypatch.setenv("PATH", r"C:\session;C:\old")
    monkeypatch.setenv("KEPT", "mine")
    monkeypatch.setenv("UV_TOOL_DIR", "")
    before = {"Path": r"C:\old", "KEPT": "theirs"}
    after = {"Path": r"C:\new;C:\old", "KEPT": "theirs", "UV_TOOL_DIR": r"C:\tools"}

    windows.adopt_changes(before, after)

    assert os.environ["PATH"] == r"C:\new;C:\session;C:\old"
    assert os.environ["UV_TOOL_DIR"] == r"C:\tools"
    assert os.environ["KEPT"] == "mine"


@pytest.mark.parametrize(("chosen", "written"), [("", [("PYTHONUTF8", "1")]), ("0", [])])
def test_utf8_mode_is_set_unless_the_user_already_chose(monkeypatch, chosen: str, written: list[tuple[str, str]]):
    writes: list[tuple[str, str]] = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setenv("PYTHONUTF8", "")
    monkeypatch.setattr(windows, "_read_user", lambda _name: chosen)
    monkeypatch.setattr(windows, "_write_user", lambda name, value: writes.append((name, value)))

    windows.configure_python_utf8(MockContext())

    assert writes == written


@pytest.mark.parametrize("task", [windows.check_path, windows.configure_path, windows.configure_python_utf8])
def test_every_task_refuses_off_windows(monkeypatch, task):
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(Exit, match="native Windows"):
        task(MockContext())


def test_a_program_installed_since_this_terminal_started_is_found(monkeypatch):
    monkeypatch.setenv("PATH", r"C:\Windows;C:\mine")
    monkeypatch.setattr(windows, "_read_user", lambda _name: r"c:\MINE\;C:\new")
    windows.adopt_user_path()
    assert os.environ["PATH"] == r"C:\Windows;C:\mine;C:\new"
