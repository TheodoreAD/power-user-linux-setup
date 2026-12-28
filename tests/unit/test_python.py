"""Unit tests for tasks/python.py's uv-tool installer, specifically the `editable` branch that
installs this repo itself as the `spowse` shim.

Why this is worth pinning: a non-editable install of this project succeeds, exits 0, and leaves a
tool whose `Path(__file__).parent.parent` points at its own site-packages — where setup.toml and
config/ do not exist. Nothing errors; every repo-side read just comes back missing. Probed
2026-09-08 with a throwaway package of the same shape, and it is the reason `editable = true` is not
a preference. So the flag is asserted both at the command that gets built and at the setup.toml
declaration behind it.
"""

import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import override

import pytest
from invoke import Context, Exit, Result, UnexpectedExit

from tasks import python as python_tasks
from tasks import util


class _FakeContext(Context):
    """Records commands instead of running them, on invoke's own non-zero contract."""

    def __init__(self, fail: Sequence[str] = ()) -> None:
        super().__init__()
        self.commands: list[str] = []
        self._fail: tuple[str, ...] = tuple(fail)

    @override
    def run(self, command: str, **kwargs: object) -> Result:
        self.commands.append(command)
        exited = 1 if any(fragment in command for fragment in self._fail) else 0
        result = Result(command=command, exited=exited)
        if exited and not kwargs.get("warn"):
            raise UnexpectedExit(result)
        return result


@pytest.fixture(autouse=True)
def _live_mode(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "command_exists", lambda _name: True)
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)


def _run_with(
    monkeypatch: pytest.MonkeyPatch, packages: dict[str, util.PackageConfig], name: str | None = None
) -> list[str]:
    monkeypatch.setattr(util, "packages_by_method", lambda _method: packages)
    monkeypatch.setattr(util, "load_config", lambda: {})
    context = _FakeContext()
    python_tasks.install_tools(context, name=name)
    return context.commands


def test_an_editable_package_installs_from_an_absolute_repo_path(monkeypatch: pytest.MonkeyPatch):
    commands = _run_with(monkeypatch, {"spowse": {"package": ".", "editable": True}})
    repo_root = Path(python_tasks.__file__).parent.parent.resolve()
    assert commands == [f"uv tool install --upgrade --editable {repo_root}"]


def test_a_normal_package_is_untouched_by_the_editable_branch(monkeypatch: pytest.MonkeyPatch):
    """The flag has to be inert for the other thirteen uv-tool packages, which install by name."""
    commands = _run_with(monkeypatch, {"glances": {"package": "glances"}})
    assert commands == ["uv tool install --upgrade glances"]
    assert "--editable" not in commands[0]


def test_name_installs_that_package_alone(monkeypatch: pytest.MonkeyPatch):
    """So installing one tool from a second checkout doesn't repoint the editable `spowse` at it."""
    declared: dict[str, util.PackageConfig] = {
        "spowse": {"package": ".", "editable": True},
        "apm": {"package": "apm-cli==1.0.2"},
    }
    assert _run_with(monkeypatch, declared, name="apm") == ["uv tool install --upgrade apm-cli==1.0.2"]


def test_editable_composes_with_python_and_extras(monkeypatch: pytest.MonkeyPatch):
    cfg: util.PackageConfig = {"package": ".", "editable": True, "python": "3.14", "extras": ["rich"]}
    commands = _run_with(monkeypatch, {"spowse": cfg})
    assert "--python 3.14" in commands[0]
    assert "--with rich" in commands[0]
    assert "--editable" in commands[0]


def test_on_windows_a_tool_gets_the_python_that_runs_this(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    running = f"{sys.version_info.major}.{sys.version_info.minor}"
    packages: dict[str, util.PackageConfig] = {
        "same": {"package": "same", "python": running},
        "other": {"package": "other", "python": "3.9"},
    }
    same, other = _run_with(monkeypatch, packages)

    assert f'--python "{Path(sys.base_prefix) / "python.exe"}"' in same
    assert "--python 3.9" in other


def test_spowse_never_replaces_itself_while_it_runs_on_windows(monkeypatch: pytest.MonkeyPatch):
    packages: dict[str, util.PackageConfig] = {"spowse": {"package": ".", "editable": True}}
    monkeypatch.setattr(python_tasks, "_runs_as_uv_tool", lambda: True)
    monkeypatch.setattr(python_tasks, "_own_tool_works", lambda: True)
    assert len(_run_with(monkeypatch, packages)) == 1  # Linux can

    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    assert _run_with(monkeypatch, packages) == []

    monkeypatch.setattr(python_tasks, "_own_tool_works", lambda: False)
    with pytest.raises(Exit, match=r"install\.py"):
        _ = _run_with(monkeypatch, packages)


def test_a_tool_whose_commands_no_longer_start_counts_as_missing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(subprocess, "run", lambda command, **_: subprocess.CompletedProcess(command, 1))
    assert not python_tasks._own_tool_works()
    monkeypatch.setattr(subprocess, "run", lambda command, **_: subprocess.CompletedProcess(command, 0))
    assert python_tasks._own_tool_works()


def test_setup_toml_still_declares_the_shim_as_editable():
    """The regression this file exists for. Dropping `editable` from the section leaves an install
    that succeeds and a tool that silently reads nothing, so no runtime check would catch it."""
    package = util.load_config()["packages"]["spowse"]
    assert package.get("method") == "uv-tool"
    assert package.get("editable") is True
    assert package.get("package") == "."


def _seeding_context(monkeypatch: pytest.MonkeyPatch, packages: dict[str, util.PackageConfig]):
    """A context whose command log also records `apply_config_files` calls, so order is assertable."""
    monkeypatch.setattr(util, "packages_by_method", lambda _method: packages)
    monkeypatch.setattr(util, "load_config", lambda: {})
    context = _FakeContext()
    monkeypatch.setattr(
        python_tasks.deploy,
        "apply_config_files",
        lambda name, _cfg: context.commands.append(f"seed:{name}"),
    )
    python_tasks.install_tools(context)
    return context.commands


def test_a_uv_tool_packages_config_files_are_seeded_after_it_installs(monkeypatch: pytest.MonkeyPatch):
    """The gap that broke every dev container build from 2026-09-05: this was the one installer not
    calling `deploy.apply_config_files`, while `inv verify.all` — the last step of the same phase —
    requires every declared destination to exist. It stayed invisible because `act` was the only
    uv-tool package declaring one, and it is tagged `workstation`, so containers exclude it.

    Order is part of the assertion: seeding before the tool exists would write config for something
    that may then fail to install.
    """
    cfg: util.PackageConfig = {
        "package": "keyring",
        "config_files": [{"src": "config/uv.toml", "dst": "~/.config/uv/uv.toml"}],
    }
    assert _seeding_context(monkeypatch, {"python-keyring": cfg}) == [
        "uv tool install --upgrade keyring",
        "seed:python-keyring",
    ]


def test_seeding_is_unconditional_so_a_future_declaration_needs_no_edit_here(
    monkeypatch: pytest.MonkeyPatch,
):
    """Called for every package rather than only those declaring `config_files` — the empty case is
    a no-op inside `apply_config_files`. That is what stops the next uv-tool package to declare one
    from reintroducing this bug, which is exactly how it arrived."""
    assert _seeding_context(monkeypatch, {"glances": {"package": "glances"}}) == [
        "uv tool install --upgrade glances",
        "seed:glances",
    ]


def test_pin_default_applies_the_setting_as_uvs_own_global_pin(monkeypatch: pytest.MonkeyPatch):
    """The replacement for `export UV_PYTHON`. The variable is an *explicit* interpreter request to
    uv, so it outranked every project's own declaration — measured on uv 0.11.19, a `uv tool
    install` of a package excluding 3.14 landed on 3.14.5 with no warning of any kind. The pin is
    the same default and yields wherever something declares otherwise."""
    monkeypatch.setattr(util, "load_config", lambda: {"settings": {"uv_python_default": "3.14"}})
    context = _FakeContext()

    python_tasks.pin_default(context)

    assert context.commands == ["uv python pin --global 3.14"]


def test_pin_default_does_nothing_when_no_default_is_declared(monkeypatch: pytest.MonkeyPatch):
    """`uv python pin --global` with no argument errors on a machine with no pin file, so an unset
    setting has to stop before the call rather than pass an empty string into it."""
    monkeypatch.setattr(util, "load_config", lambda: {"settings": {}})
    context = _FakeContext()

    python_tasks.pin_default(context)

    assert context.commands == []


def test_set_default_repins_and_no_longer_rewrites_a_shell_export(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    """setup.toml used to carry the same version twice — the setting and `[packages.uv-env]`'s
    `export UV_PYTHON` — and this task's job was half keeping them equal. The export is gone, so a
    UV_PYTHON anywhere in the file is now somebody else's text and must be left alone."""
    setup_toml = tmp_path / "setup.toml"
    setup_toml.write_text(
        '[settings]\nuv_python_default = "3.14"\nuv_python_extra = ["3.11"]\n\n'
        "[packages.something]\nzshenv = 'export UV_PYTHON=\"3.14\"'\n",
        encoding="utf-8",
        newline="\n",
    )
    monkeypatch.setattr(python_tasks, "_SETUP_TOML", setup_toml)
    settings = {"uv_python_default": "3.14", "uv_python_extra": ["3.11"], "uv_python_set_default": False}
    monkeypatch.setattr(util, "load_config", lambda: {"settings": settings})
    context = _FakeContext()

    python_tasks.set_default(context, "3.15")

    assert "uv python pin --global 3.15" in context.commands
    text = setup_toml.read_text(encoding="utf-8")
    assert 'uv_python_default = "3.15"' in text
    assert 'export UV_PYTHON="3.14"' in text, "an unrelated UV_PYTHON is not this task's to rewrite"


def test_setup_toml_declares_no_uv_python_export_anywhere():
    """The regression this swap exists to prevent coming back. A single `zshenv` line reinstating
    the variable silently restores the override for every uv call on the machine, and nothing else
    here would fail."""
    for name, cfg in util.load_config()["packages"].items():
        for field in ("zshenv", "zshrc", "zprofile"):
            # pyrefly: ignore[not-iterable]  -- a [packages] field is a str in the TOML, typed `object` by `.get`
            assert "UV_PYTHON" not in cfg.get(field, ""), f"[packages.{name}] {field} exports UV_PYTHON"


def test_every_uv_tool_package_declaring_config_files_is_reachable_by_that_call():
    """A structural check on the real setup.toml rather than a fixture: if this list ever empties,
    the tests above are still green while guarding nothing, because no shipped package would
    exercise the path any more."""
    uv_tools = util.load_config()["packages"]
    declaring = [name for name, cfg in uv_tools.items() if cfg.get("method") == "uv-tool" and cfg.get("config_files")]
    assert "python-keyring" in declaring
