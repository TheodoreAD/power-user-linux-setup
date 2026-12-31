"""`inv sync` and the receipts under it: what may be removed, what stays, and what moves."""

import subprocess
from pathlib import Path
from typing import cast, override

import pytest
from invoke import Context, Exit, Result

from tasks import deploy, lock, node, receipts, scoop, sync, tools, util, versions, wsl
from tasks.inventory import Inventory


class FakeMachine(Context):
    """A machine of uv tools: the config's sections, what is installed, and every command that ran."""

    def __init__(self) -> None:
        super().__init__()
        self.sections: dict[str, util.PackageConfig] = {}
        self.uv: dict[str, str] = {}
        self.commands: list[str] = []

    def declare(self, *names: str) -> None:
        for name in names:
            self.sections[name] = util.PackageConfig(method="uv-tool", package=name, platforms=["linux"])

    @override
    def run(self, command: str, **_: object) -> Result:
        self.commands.append(command)
        *_flags, last = command.split()
        name, *version = last.split("==")
        if command.startswith("uv tool uninstall"):
            del self.uv[last]
        elif command.startswith("uv tool install"):
            self.uv[name] = version[0] if version else "9.9.9"
        return Result(command=command)

    def sync(self, *, yes: bool = False, dry_run: bool = False, adopt: str | None = None) -> None:
        sync.sync.body(self, yes=yes, dry_run=dry_run, adopt=adopt)


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    for variable in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(variable, str(tmp_path))
    return tmp_path


@pytest.fixture
def machine(monkeypatch, home) -> FakeMachine:
    fake = FakeMachine()
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    monkeypatch.setattr(util, "is_wsl", lambda: False)
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "ASSUME_YES", False)
    monkeypatch.setattr(util, "command_exists", lambda name: name == "uv")
    monkeypatch.setattr(util, "load_config", lambda: {"packages": fake.sections, "settings": {}})
    monkeypatch.setattr(util, "confirm", lambda *_args, default, **_: default)
    monkeypatch.setattr(versions, "uv_tools", lambda: dict(fake.uv))
    monkeypatch.setattr(versions, "uv_commits", dict)
    monkeypatch.setattr(deploy, "orphans", list)
    return fake


def test_a_missing_package_is_added_at_the_locked_version_and_gets_a_receipt(machine):
    machine.declare("alpha")
    lock.put({"alpha": "1.0.0"}, lock.SHIPPED)
    machine.sync()
    assert machine.uv == {"alpha": "1.0.0"}
    assert list(receipts.load()) == ["uv:alpha"]
    assert lock.own() == {}


def test_a_package_no_lock_names_is_locked_at_what_was_installed(machine):
    machine.declare("alpha")
    machine.sync()
    assert lock.own() == {"alpha": "9.9.9"}


def test_a_recorded_package_the_config_dropped_is_removed_after_a_yes(machine, capsys):
    machine.declare("alpha", "beta")
    machine.sync()
    del machine.sections["beta"]

    machine.sync()
    assert "uv:beta" in capsys.readouterr().out
    assert "beta" in machine.uv, "nobody said yes"

    machine.sync(yes=True)
    assert machine.uv == {"alpha": "9.9.9"}
    assert list(receipts.load()) == ["uv:alpha"]
    assert lock.own() == {"alpha": "9.9.9"}


def test_a_package_that_was_there_before_is_never_removed(machine):
    machine.uv = {"alpha": "1.0.0", "somebodys-own": "1.0.0"}
    machine.declare("alpha")
    machine.sync(yes=True)
    machine.sections.clear()
    machine.sync(yes=True)
    assert machine.uv == {"alpha": "1.0.0", "somebodys-own": "1.0.0"}
    assert not [command for command in machine.commands if "uninstall" in command]


def test_adopt_makes_an_older_install_removable(machine):
    machine.uv = {"alpha": "1.0.0"}
    machine.declare("alpha")
    machine.sync(adopt="alpha")
    machine.sections.clear()
    machine.sync(yes=True)
    assert machine.uv == {}


def test_adopt_refuses_what_is_not_there(machine):
    machine.declare("alpha")
    with pytest.raises(Exit, match="alpha"):
        machine.sync(adopt="alpha")


def test_a_package_left_out_by_a_tag_is_kept(machine, monkeypatch):
    machine.declare("alpha")
    machine.sections["alpha"]["tags"] = ["gui"]
    machine.sync()
    monkeypatch.setenv("PULSE_EXCLUDE_TAGS", "gui")
    machine.sync(yes=True)
    assert "alpha" in machine.uv


def test_a_package_behind_the_lock_moves_up_and_one_ahead_waits_for_a_yes(machine):
    machine.declare("behind", "ahead")
    machine.uv = {"behind": "1.0.0", "ahead": "3.0.0"}
    lock.put({"behind": "2.0.0", "ahead": "2.0.0"})
    machine.sync()
    assert machine.uv == {"behind": "2.0.0", "ahead": "3.0.0"}
    machine.sync(yes=True)
    assert machine.uv == {"behind": "2.0.0", "ahead": "2.0.0"}


def test_latest_is_not_moved_by_sync(machine):
    machine.declare("alpha")
    machine.uv = {"alpha": "1.0.0"}
    util.OVERRIDES_PATH.write_text('[packages.alpha]\nversion = "latest"\n', encoding="utf-8")
    machine.sync()
    assert machine.uv == {"alpha": "1.0.0"}


def test_a_dry_run_changes_nothing(machine):
    machine.declare("alpha", "beta")
    machine.uv = {"beta": "1.0.0"}
    lock.put({"beta": "2.0.0"})
    before = util.LOCK_PATH.read_bytes()
    machine.sync(dry_run=True, yes=True)
    assert machine.commands == []
    assert util.LOCK_PATH.read_bytes() == before
    assert not util.RECEIPTS_PATH.exists()


def test_an_install_that_changed_nothing_is_reported(machine, monkeypatch, capsys):
    """Windows can't replace a running program, and the installer then skips it and exits 0."""
    machine.declare("alpha")
    machine.uv = {"alpha": "1.0.0"}
    lock.put({"alpha": "2.0.0"})
    monkeypatch.setattr(tools, "install_one", lambda *_: None)
    with pytest.raises(Exit):
        machine.sync()
    assert "alpha is 1.0.0, not 2.0.0" in capsys.readouterr().out


def test_one_failure_does_not_stop_the_others(machine, monkeypatch):
    machine.declare("alpha", "beta")
    real = tools.install_one

    def install(c: Context, name: str, method: util.PackageMethod) -> None:
        if name == "alpha":
            raise Exit("no network")
        real(c, name, method)

    monkeypatch.setattr(tools, "install_one", install)
    with pytest.raises(Exit):
        machine.sync()
    assert machine.uv == {"beta": "9.9.9"}


# ---------------------------------------------------------------------------
# What is looked at again before a removal
# ---------------------------------------------------------------------------

_BINARY = cast(util.PackageConfig, cast(object, {"method": "binary", "url": "https://host/x"}))


def _binary(home: Path) -> Path:
    path = home / ".local" / "bin" / "tool"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"one")
    return path


def test_a_downloaded_file_is_removed_only_as_it_was_installed(machine, home):
    path = _binary(home)
    receipts.take("tool", _BINARY)
    path.write_bytes(b"somebody's own")
    machine.sync(yes=True)
    assert path.exists()
    path.write_bytes(b"one")
    machine.sync(yes=True)
    assert not path.exists()


def test_a_replaced_download_keeps_its_receipt_and_one_without_gets_none(machine, home):
    path = _binary(home)
    receipts.refresh("tool", _BINARY)
    assert receipts.load() == {}
    receipts.take("tool", _BINARY)
    path.write_bytes(b"two")
    receipts.refresh("tool", _BINARY)
    machine.sync(yes=True)
    assert not path.exists()


def test_a_folder_somebody_added_a_file_to_stays(machine, home, capsys):
    folder = home / ".local" / "share" / "thing"
    folder.mkdir(parents=True)
    (folder / "program").write_bytes(b"x")
    cfg = cast(util.PackageConfig, cast(object, {"method": "archive", "install_dir": str(folder)}))
    receipts.take("thing", cfg)
    (folder / "notes.txt").write_text("mine", encoding="utf-8")
    machine.sync(yes=True)
    assert (folder / "notes.txt").exists()
    assert "is not what was installed any more" in capsys.readouterr().out
    (folder / "notes.txt").unlink()
    machine.sync(yes=True)
    assert not folder.exists()


def test_a_path_outside_the_home_directory_is_never_deleted(machine, home, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside") / "file"
    outside.write_bytes(b"x")
    entry: receipts.Receipt = {"package": "x", "holds": {outside.as_posix(): receipts.mark(outside)}, "at": "2026"}
    receipts._write({"tool:x": entry})
    machine.sync(yes=True)
    assert outside.exists()


def test_a_clone_with_work_in_it_stays(machine, home):
    origin, clone = home / "origin", home / "clone"
    git = ["git", "-c", "user.name=x", "-c", "user.email=x@example.com"]
    subprocess.run([*git, "init", "-q", str(origin)], check=True)
    subprocess.run([*git, "-C", str(origin), "commit", "-q", "--allow-empty", "-m", "one"], check=True)
    subprocess.run([*git, "clone", "-q", str(origin), str(clone)], check=True)
    assert not sync._local_work(clone)
    (clone / "new").write_text("x", encoding="utf-8")
    assert sync._local_work(clone)


@pytest.mark.parametrize(
    ("simulated", "kept"),
    [("Remv alpha [1.0]\n", False), ("Remv alpha [1.0]\nRemv desktop:amd64 [2.0]\n", True), (None, True)],
    ids=["alone", "takes something else along", "apt cannot say"],
)
def test_an_apt_package_goes_only_when_nothing_else_would(machine, monkeypatch, simulated, kept):
    installed = {"alpha"}
    receipts._write({"apt:alpha": {"package": "group", "holds": {}, "at": "2026-01-01"}})
    monkeypatch.setattr(util, "apt_installed", lambda name: name in installed)
    monkeypatch.setattr(util, "ensure_sudo", lambda: True)

    def simulate(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert "-s" in command
        return subprocess.CompletedProcess(command, 1 if simulated is None else 0, simulated or "", "")

    monkeypatch.setattr(sync.subprocess, "run", simulate)
    machine.sync(yes=True)
    assert bool(machine.commands) is not kept
    assert all("remove -y alpha" in command for command in machine.commands)


def test_a_shorter_package_list_leaves_a_receipt_nothing_names():
    cfg = cast(util.PackageConfig, cast(object, {"method": "apt", "packages": ["a", "b"]}))
    receipts.take("group", cfg)
    cfg["packages"] = ["a"]
    assert list(receipts.stale({"group": cfg})) == ["apt:b"]


# ---------------------------------------------------------------------------
# Scoop and npm under a lock
# ---------------------------------------------------------------------------


def test_scoop_falls_back_to_the_current_version_when_the_locked_one_is_gone(monkeypatch, capsys):
    calls: list[tuple[str, ...]] = []
    now: dict[str, str] = {}

    def fake(*args: str) -> None:
        calls.append(args)
        if args == ("install", "main/fd"):
            now["fd"] = "11.0.0"

    monkeypatch.setattr(scoop, "_run", fake)
    monkeypatch.setattr(scoop, "_ensure_bucket", lambda _b: None)
    monkeypatch.setattr(scoop, "installed", lambda app: app in now)
    monkeypatch.setattr(scoop, "installed_version", now.get)
    cfg = cast(util.PackageConfig, cast(object, {"method": "scoop", "package": "main/fd"}))
    scoop._install_locked("fd", cfg, "main", "fd", "10.0.0")
    assert calls[-1] == ("install", "main/fd")
    assert "takes its current version instead" in capsys.readouterr().out
    assert list(receipts.load()) == ["scoop:fd"]


def test_an_npm_global_is_installed_at_the_lock(machine, monkeypatch):
    section = {"method": "nvm", "platforms": ["linux"], "global_packages": ["thing"]}
    machine.sections["node"] = cast(util.PackageConfig, cast(object, section))
    lock.put({"npm/thing": "1.2.3"})
    have: dict[str, str] = {}
    monkeypatch.setattr(Inventory, "node", staticmethod(lambda: "26.0.0"))
    monkeypatch.setattr(node, "global_version", lambda _c, package: have.get(package))
    monkeypatch.setattr(node, "install_global", lambda _c, package, version: have.update({package: version}))
    machine.sync()
    assert have == {"thing": "1.2.3"}
    assert list(receipts.load()) == ["npm:thing"]


def test_under_wsl_sync_leaves_out_what_wsl_install_does(monkeypatch):
    monkeypatch.setattr(util, "is_wsl", lambda: True)
    monkeypatch.setattr(wsl, "_wslg_available", lambda: False)
    monkeypatch.setenv("PULSE_EXCLUDE_TAGS", "")
    monkeypatch.delenv("PULSE_EXCLUDE_TAGS")
    wsl.exclude_default_tags()
    assert "gui" in util._excluded_tags()


def test_global_packages_are_checked_again_under_a_newly_installed_node(monkeypatch):
    # nvm keeps them per Node version: the new default can hold an older one than the old default did.
    globals_ = {"skills": "1.13.1"}
    steps: list[str] = []

    def switch(_c, name, _method):
        steps.append(name)
        globals_["skills"] = "1.13.0"

    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    monkeypatch.setattr(util, "enabled_packages", lambda: {"node": {"method": "nvm", "global_packages": ["skills"]}})
    monkeypatch.setattr(tools, "install_one", switch)
    monkeypatch.setattr(node, "global_version", lambda _c, package: globals_[package])
    monkeypatch.setattr(node, "install_global", lambda _c, package, version: steps.append(f"{package}@{version}"))
    lock.put({"npm/skills": "1.13.1"})
    sync.install(Context(), [sync.Change(sync.Kind.BACK, "node", "26.15.1", "26.15.0")], [])
    assert steps == ["node", "skills@1.13.1"]
