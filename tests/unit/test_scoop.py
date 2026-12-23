import json
import os
import subprocess
from pathlib import Path

import pytest
from invoke import Context, Exit

from tasks import scoop, util

_RIPGREP: util.PackageConfig = {
    "description": "search",
    "method": "apt",
    "platforms": ["linux", "windows"],
    "tags": ["search"],
    "zshrc": "source <(rg completion)",
    "windows": {"method": "scoop", "package": "main/ripgrep", "verify_cmd": "rg --version"},
}


@pytest.fixture
def machine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty Scoop on a Windows machine whose setup.toml declares ripgrep alone."""
    monkeypatch.setenv("SCOOP", str(tmp_path))
    monkeypatch.delenv("PULSE_EXCLUDE_TAGS", raising=False)
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    monkeypatch.setattr(util, "load_config", lambda: {"packages": {"ripgrep": _RIPGREP}})
    monkeypatch.setattr(util, "load_overrides", dict)
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(scoop, "_allow_local_scripts", lambda: None)
    (tmp_path / "buckets" / "main").mkdir(parents=True)
    script = scoop._script()
    script.parent.mkdir(parents=True)
    script.touch()
    return tmp_path


def _mark_installed(root: Path, app: str, record: str = "scoop-install.json") -> None:
    current = root / "apps" / app / "current"
    current.mkdir(parents=True)
    _ = (current / record).write_text(json.dumps({"bucket": "main"}), encoding="utf-8", newline="\n")


def test_the_windows_table_replaces_the_linux_install_and_leaves_its_shell_settings_behind(machine: Path):
    cfg = util.enabled_packages()["ripgrep"]

    assert (cfg.get("method"), cfg.get("package")) == ("scoop", "main/ripgrep")
    assert cfg.get("tags") == ["search"]
    assert "zshrc" not in cfg


def test_linux_never_sees_the_windows_table(machine: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    cfg = util.enabled_packages()["ripgrep"]

    assert cfg.get("method") == "apt"
    assert "windows" not in cfg


def test_a_windows_table_on_a_section_that_does_not_list_windows_is_an_error(
    machine: Path, monkeypatch: pytest.MonkeyPatch
):
    section: util.PackageConfig = {**_RIPGREP, "platforms": ["linux"]}
    monkeypatch.setattr(util, "load_config", lambda: {"packages": {"ripgrep": section}})

    with pytest.raises(RuntimeError, match="ripgrep"):
        _ = util.enabled_packages()


@pytest.mark.parametrize("record", ["scoop-install.json", "install.json"])
def test_an_installed_package_is_left_alone(machine: Path, monkeypatch: pytest.MonkeyPatch, record: str):
    _mark_installed(machine, "ripgrep", record)
    monkeypatch.setattr(scoop, "_run", lambda *args: pytest.fail(f"ran scoop {args}"))

    scoop.install_packages.body(Context())


def test_a_missing_package_is_installed_from_its_own_bucket(machine: Path, monkeypatch: pytest.MonkeyPatch):
    calls: list[tuple[str, ...]] = []

    def fake(*args: str) -> None:
        calls.append(args)
        _mark_installed(machine, "ripgrep")

    monkeypatch.setattr(scoop, "_run", fake)
    scoop.install_packages.body(Context())

    assert calls == [("install", "main/ripgrep")]


def test_an_install_that_left_nothing_behind_fails_whatever_scoop_returned(
    machine: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(scoop, "_run", lambda *args: None)

    with pytest.raises(Exit, match="main/ripgrep"):
        scoop.install_packages.body(Context())


def test_scoop_itself_is_installed_only_when_it_is_missing(machine: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SYSTEMROOT", "C:/Windows")
    commands: list[list[str]] = []

    def fake(command: list[str], **_: object) -> None:
        commands.append(command)
        if "-o" in command:
            Path(command[command.index("-o") + 1]).touch()
        else:
            scoop._script().touch()

    monkeypatch.setattr(subprocess, "run", fake)
    scoop._ensure_scoop()
    assert commands == []

    scoop._script().unlink()
    scoop._ensure_scoop()
    download, install = commands
    assert download[-1] == "https://get.scoop.sh"
    assert install[0] == "powershell.exe"


def test_a_failed_scoop_download_stops_the_run(machine: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SYSTEMROOT", "C:/Windows")
    scoop._script().unlink()
    monkeypatch.setattr(subprocess, "run", lambda *_, **__: None)

    with pytest.raises(Exit, match="Scoop did not install"):
        scoop._ensure_scoop()


def test_one_package_can_be_installed_by_name(machine: Path, monkeypatch: pytest.MonkeyPatch):
    git: util.PackageConfig = {**_RIPGREP, "windows": {"method": "scoop", "package": "main/git"}}
    monkeypatch.setattr(util, "load_config", lambda: {"packages": {"ripgrep": _RIPGREP, "git": git}})
    calls: list[tuple[str, ...]] = []

    def fake(*args: str) -> None:
        calls.append(args)
        _mark_installed(machine, "git")

    monkeypatch.setattr(scoop, "_run", fake)
    scoop.install_packages.body(Context(), name="git")

    assert calls == [("install", "main/git")]
    with pytest.raises(Exit, match="nothing"):
        scoop.install_packages.body(Context(), name="nothing")


def test_a_package_file_of_our_own_is_installed_by_its_path(machine: Path, monkeypatch: pytest.MonkeyPatch):
    own: util.PackageConfig = {**_RIPGREP, "windows": {"method": "scoop", "package": "config/scoop/thing.json"}}
    monkeypatch.setattr(util, "load_config", lambda: {"packages": {"thing": own}})
    calls: list[tuple[str, ...]] = []

    def fake(*args: str) -> None:
        calls.append(args)
        _mark_installed(machine, "thing")

    monkeypatch.setattr(scoop, "_run", fake)
    scoop.install_packages.body(Context())

    assert calls == [("install", str(scoop._REPO_ROOT / "config/scoop/thing.json"))]


def test_a_held_package_is_held_once(machine: Path, monkeypatch: pytest.MonkeyPatch):
    font: util.PackageConfig = {**_RIPGREP, "windows": {"method": "scoop", "package": "main/font", "hold": True}}
    monkeypatch.setattr(util, "load_config", lambda: {"packages": {"font": font}})
    (machine / "buckets" / "main").mkdir(parents=True, exist_ok=True)
    calls: list[tuple[str, ...]] = []

    def fake(*args: str) -> None:
        calls.append(args)
        if args[0] == "install":
            _mark_installed(machine, "font")

    monkeypatch.setattr(scoop, "_run", fake)
    scoop.install_packages.body(Context())
    scoop.install_packages.body(Context())

    assert calls == [("install", "main/font"), ("hold", "font")]


def test_what_scoop_installs_is_found_in_the_same_run(machine: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("PATH", "elsewhere")
    _mark_installed(machine, "ripgrep")

    scoop.install_packages.body(Context())
    scoop.install_packages.body(Context())

    assert os.environ["PATH"].split(os.pathsep) == [str(machine / "shims"), "elsewhere"]


def test_every_real_scoop_package_names_its_bucket():
    for name, cfg in util.load_config()["packages"].items():
        table = cfg.get("windows", cfg)
        if table.get("method") == "scoop":
            bucket, app = scoop.split_package(name, table)
            if bucket is None:
                manifest = json.loads((scoop._REPO_ROOT / table.get("package", "")).read_text(encoding="utf-8"))
                assert all(len(arch["hash"]) == 64 for arch in manifest["architecture"].values()), app
                assert all(f"v{manifest['version']}/" in arch["url"] for arch in manifest["architecture"].values())
