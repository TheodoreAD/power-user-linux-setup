"""Unit tests for `inv tools.enable` in tasks/tools.py: what it writes and what it refuses."""

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from invoke import Context, Exit

from tasks import tools, util

_OTHER = "linux" if sys.platform == "win32" else "windows"
_PACKAGES: dict[str, util.PackageConfig] = {
    "always": {"method": "script", "platforms": ["linux", "windows"]},
    "extra": {"method": "script", "platforms": ["linux", "windows"], "enabled": False, "tags": ["ai"]},
    "elsewhere": {"method": "script", "platforms": [_OTHER], "enabled": False},
}


@pytest.fixture
def overrides(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[Path]:
    path = tmp_path / "config" / "overrides.toml"
    monkeypatch.setattr(util, "OVERRIDES_PATH", path)
    monkeypatch.setattr(util, "load_config", lambda: {"packages": _PACKAGES})
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.delenv("PULSE_EXCLUDE_TAGS", raising=False)
    util.load_overrides.cache_clear()
    yield path
    util.load_overrides.cache_clear()


@pytest.fixture
def installed(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    names: list[str] = []
    monkeypatch.setattr(tools, "install_one", lambda _c, name, _method: names.append(name))
    return names


def test_an_optional_package_is_remembered_once_and_installed(overrides: Path, installed: list[str]):
    overrides.parent.mkdir()
    _ = overrides.write_text("# mine\n[packages.always]\nenabled = false\n", encoding="utf-8")

    tools.enable.body(Context(), "extra")
    tools.enable.body(Context(), "extra")

    assert installed == ["extra", "extra"]
    assert overrides.read_text(encoding="utf-8") == (
        "# mine\n[packages.always]\nenabled = false\n\n[packages.extra]\nenabled = true\n"
    )
    assert "extra" in util.enabled_packages()


@pytest.mark.parametrize("name", ["always", "elsewhere", "no-such-thing"])
def test_only_an_optional_package_of_this_platform_can_be_turned_on(overrides: Path, installed: list[str], name: str):
    with pytest.raises(Exit, match="not an optional package"):
        tools.enable.body(Context(), name)
    assert installed == []
    assert not overrides.exists()


def test_a_no_in_the_users_own_file_is_theirs_to_change(overrides: Path, installed: list[str]):
    overrides.parent.mkdir()
    _ = overrides.write_text("[packages.extra]\nenabled = false\n", encoding="utf-8")
    with pytest.raises(Exit, match="change that line"):
        tools.enable.body(Context(), "extra")
    assert installed == []


def test_an_excluded_tag_still_wins(overrides: Path, installed: list[str], monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PULSE_EXCLUDE_TAGS", "ai")
    with pytest.raises(Exit, match="PULSE_EXCLUDE_TAGS"):
        tools.enable.body(Context(), "extra")
    assert installed == []


def test_a_section_of_settings_is_turned_on_with_nothing_to_install(
    overrides: Path, installed: list[str], monkeypatch: pytest.MonkeyPatch
):
    packages: dict[str, util.PackageConfig] = {"quiet": {"platforms": ["linux", "windows"], "enabled": False}}
    monkeypatch.setattr(util, "load_config", lambda: {"packages": packages})

    tools.enable.body(Context(), "quiet")

    assert installed == []
    assert "quiet" in overrides.read_text(encoding="utf-8")


def test_listing_changes_nothing(overrides: Path, installed: list[str], capsys: pytest.CaptureFixture[str]):
    tools.list_optional.body(Context())
    assert "extra" in capsys.readouterr().out
    assert installed == []
    assert not overrides.exists()


def test_turning_on_a_package_that_has_a_version_keeps_one_table(overrides: Path, installed: list[str]):
    overrides.parent.mkdir(parents=True, exist_ok=True)
    _ = overrides.write_text('[packages.extra]\nversion = "1.0"\n', encoding="utf-8")

    tools.enable.body(Context(), "extra")

    assert overrides.read_text(encoding="utf-8") == '[packages.extra]\nenabled = true\nversion = "1.0"\n'


@pytest.mark.parametrize(
    ("name", "method", "expected"),
    [
        ("node", util.PackageMethod.SCOOP, ["scoop node", "node"]),
        ("fd", util.PackageMethod.SCOOP, ["scoop fd"]),
        ("venv-shims", util.PackageMethod.WRAPPER_SCRIPT, ["deploy venv-shims"]),
        ("herdr-app", util.PackageMethod.SCRIPT, ["tools herdr-app"]),
    ],
)
def test_on_windows_one_package_reaches_the_task_that_installs_it(monkeypatch, name, method, expected):
    """Scoop's part of Node is only fnm, and tools.install leaves out wrapper scripts there."""
    ran: list[str] = []
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    monkeypatch.setattr(tools.scoop, "install_packages", lambda _c, name: ran.append(f"scoop {name}"))
    monkeypatch.setattr(tools.node, "install", lambda _c: ran.append("node"))
    monkeypatch.setattr(tools.deploy, "all_", lambda _c, name: ran.append(f"deploy {name}"))
    monkeypatch.setattr(tools, "install", lambda _c, name: ran.append(f"tools {name}"))
    tools.install_one(Context(), name, method)
    assert ran == expected
