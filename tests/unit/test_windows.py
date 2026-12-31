"""Unit tests for tasks/windows.py's PATH arithmetic and its refusals. The registry itself is not
touched here; `inv windows.configure-path` was run against the real user PATH on Windows. See
tests/README.md.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest
from invoke import Exit, MockContext

from tasks import phases, setup, tailscale, util, windows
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


@pytest.fixture
def declared_environment(monkeypatch) -> dict[str, str]:
    """Two packages with variables, on a faked user environment: what is in the dict is set."""
    packages = {
        "plans": {"platforms": EVERYWHERE, "windows_env": {"PLANS_HOME": "~/plans"}},
        "quiet-git": {"platforms": EVERYWHERE, "windows_env": {"ONE": "1", "TWO": "never"}},
    }
    user: dict[str, str] = {}
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "enabled_packages", lambda: packages)
    monkeypatch.setattr(windows, "_read_user", lambda name: user.get(name, ""))
    monkeypatch.setattr(windows, "set_user_variable", user.__setitem__)
    return user


def test_declared_variables_are_set_with_the_home_folder_spelled_out(declared_environment: dict[str, str]):
    windows.configure_environment(MockContext())

    assert declared_environment == {"PLANS_HOME": (Path.home() / "plans").as_posix(), "ONE": "1", "TWO": "never"}


def test_a_variable_the_user_set_keeps_its_whole_package_away(declared_environment: dict[str, str]):
    # The same folder spelled the Windows way is no difference; another value is.
    declared_environment.update(PLANS_HOME=str(Path.home() / "plans").replace("/", "\\"), TWO="always")

    windows.configure_environment(MockContext())

    assert set(declared_environment) == {"PLANS_HOME", "TWO"}
    assert declared_environment["TWO"] == "always"


def test_a_missing_variable_is_missing_to_the_phase_probe(monkeypatch, capsys, declared_environment: dict[str, str]):
    monkeypatch.setattr(util, "DRY_RUN", True)

    windows.configure_environment(MockContext())

    assert "MISSING" in capsys.readouterr().out
    assert not declared_environment


@pytest.mark.parametrize(
    "task",
    [
        windows.check_path,
        windows.configure_environment,
        windows.configure_path,
        windows.configure_python_utf8,
        windows.disable_nordvpn_autostart,
    ],
)
def test_every_task_refuses_off_windows(monkeypatch, task):
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(Exit, match="native Windows"):
        task(MockContext())


def test_a_program_installed_since_this_terminal_started_is_found(monkeypatch):
    monkeypatch.setenv("PATH", r"C:\Windows;C:\mine")
    monkeypatch.setattr(windows, "_read_user", lambda _name: r"c:\MINE\;C:\new")
    windows.adopt_user_path()
    assert os.environ["PATH"] == r"C:\Windows;C:\mine;C:\new"


@pytest.mark.parametrize("windows_has_it", [True, False])
def test_pythons_visual_cpp_runtime_is_used_only_where_windows_has_none(monkeypatch, tmp_path, windows_has_it: bool):
    home, system, python = tmp_path / "home", tmp_path / "Windows" / "System32", tmp_path / "python"
    for folder in (home, system, python):
        folder.mkdir(parents=True)
    for name in windows._VC_RUNTIME:
        _ = (python / name).write_bytes(b"signed by Microsoft")
    if windows_has_it:
        _ = (system / "vcruntime140.dll").write_bytes(b"")
    written: list[str] = []
    monkeypatch.setattr(windows, "_require_windows", lambda: None)
    monkeypatch.setattr(windows, "_read_user", lambda _name: written[-1] if written else r"C:\mine")
    monkeypatch.setattr(windows, "_write_user", lambda _name, value: written.append(value))
    monkeypatch.setattr(windows, "_expansions", lambda: {"USERPROFILE": str(home)})
    monkeypatch.setattr(windows.Path, "home", lambda: home)
    monkeypatch.setattr(windows.sys, "base_prefix", str(python))
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setenv("SYSTEMROOT", str(tmp_path / "Windows"))
    monkeypatch.setenv("PATH", os.environ["PATH"])

    windows.configure_vc_runtime.body(MockContext())
    windows.configure_vc_runtime.body(MockContext())

    copied = sorted(path.name for path in home.rglob("*.dll"))
    if windows_has_it:
        assert (copied, written) == ([], [])
    else:
        assert copied == sorted(windows._VC_RUNTIME)
        assert written[0] == r"C:\mine;%USERPROFILE%\.local\share\vc-runtime"


@pytest.mark.parametrize(("active", "prompts"), [("nordvpn-service\r\nNordVPN\r\n", 1), ("", 0)])
def test_nordvpn_asks_for_admin_only_when_there_is_something_to_stop(monkeypatch, active: str, prompts: int):
    elevated: list[str] = []
    monkeypatch.setattr(windows, "_require_windows", lambda: None)
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(windows, "powershell", lambda _script: active)
    monkeypatch.setattr(windows, "run_elevated", lambda script, _why: elevated.append(script) or 0)

    windows.disable_nordvpn_autostart.body(MockContext())

    assert len(elevated) == prompts


def test_a_declined_admin_prompt_is_an_error(monkeypatch):
    declined = subprocess.CompletedProcess([], windows._PROMPT_DECLINED, "", "")
    monkeypatch.setattr(windows, "_start_powershell", lambda _script: declined)
    with pytest.raises(Exit, match="declined"):
        _ = windows.run_elevated("exit 0", "change nothing")


def test_the_reason_for_admin_is_shown_before_windows_asks(monkeypatch, capsys):
    shown: list[str] = []

    def start(_script: str) -> subprocess.CompletedProcess[str]:
        shown.append(capsys.readouterr().out)
        return subprocess.CompletedProcess([], 0, "", "")

    monkeypatch.setattr(windows, "_start_powershell", start)
    assert windows.run_elevated("exit 0", "install a service") == 0
    assert "to install a service" in shown[0]


def test_setup_on_windows_asks_for_no_admin():
    """Every task that elevates is one a person starts by name."""
    elevating = {windows.disable_nordvpn_autostart, tailscale.install, tailscale.setup}
    assert elevating.isdisjoint(setup.WINDOWS_PHASE)


def test_setup_on_windows_makes_python_utf8():
    """The global agent instructions tell sessions that it is set already."""
    assert windows.configure_python_utf8 in setup.WINDOWS_PHASE


def test_a_quoted_value_cannot_end_its_powershell_string():
    assert windows.quote("it's") == "'it''s'"


@pytest.mark.parametrize(
    ("line", "managed"),
    [
        ("AzureAdJoined : YES", True),
        ("DomainJoined : YES", True),
        ("DomainJoined : NO", False),
        ("WorkplaceJoined : YES", False),
    ],
)
def test_only_a_pc_joined_to_an_organisation_counts_as_managed(line: str, managed: bool):
    assert windows.is_managed(f"| Device State |\r\n          {line}\r\n") is managed


@pytest.mark.parametrize(
    ("admin", "managed", "phase", "mentions_extras"),
    [(False, False, "windows", True), (False, True, "windows", False), (True, False, "windows admin", False)],
    ids=["home", "work", "admin"],
)
def test_the_admin_extras_run_alone_and_are_not_offered_on_a_work_pc(
    monkeypatch, capsys, admin: bool, managed: bool, phase: str, mentions_extras: bool
):
    ran: list[str] = []
    monkeypatch.setattr(phases, "run_phase", lambda _c, label, _steps, note: ran.append(label))
    monkeypatch.setattr(windows, "managed_by_an_organisation", lambda: managed)
    setup._windows(MockContext(), admin)
    assert ran == [phase]
    assert ("--admin" in capsys.readouterr().out) is mentions_extras


@pytest.fixture
def screen(monkeypatch) -> list[int]:
    """A 60 Hz display that also offers 30 and 165, and the rates it was switched to."""
    changed: list[int] = []
    monkeypatch.setattr(windows, "_require_windows", lambda: None)
    monkeypatch.setattr(windows.display, "read", lambda: (2560, 1440, 60, [30, 60, 165]))
    monkeypatch.setattr(windows.display, "change", changed.append)
    monkeypatch.setattr(util, "DRY_RUN", False)
    return changed


@pytest.mark.parametrize(("hz", "switched"), [(0, []), (60, []), (165, [165])])
def test_the_refresh_rate_changes_only_when_another_one_is_asked(screen, hz, switched):
    windows.set_refresh_rate.body(MockContext(), hz=hz)
    assert screen == switched


def test_a_rate_the_display_does_not_offer_is_refused(screen):
    with pytest.raises(Exit, match="not offered"):
        windows.set_refresh_rate.body(MockContext(), hz=144)
    assert screen == []
