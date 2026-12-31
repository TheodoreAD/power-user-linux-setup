"""`inv upgrade`: it shows and writes nothing, and with --apply it locks only what really moved."""

from pathlib import Path
from typing import cast

import pytest
from invoke import Context, Exit

from tasks import ai, apm_skills, lock, newest, setup, sync, upgrade, util, versions
from tasks.inventory import Inventory

COMMIT = "a" * 40


class Machine:
    """What is installed, by section, and what upstream has."""

    def __init__(self) -> None:
        self.sections: dict[str, util.PackageConfig] = {}
        self.have: dict[str, str | None] = {}
        self.upstream: dict[str, str] = {}
        self.stuck: set[str] = set()

    def add(self, name: str, have: str | None, upstream: str, **fields: object) -> None:
        section = {"method": "uv-tool", "package": name, "platforms": ["linux"], **fields}
        self.sections[name] = cast(util.PackageConfig, cast(object, section))
        self.have[name], self.upstream[name] = have, upstream

    def install(self, _c: Context, changes: list[sync.Change], _failed: list[str]) -> None:
        for change in changes:
            if change.name not in self.stuck:
                self.have[change.name] = self.upstream[change.name]


@pytest.fixture
def machine(monkeypatch, tmp_path) -> Machine:
    fake = Machine()
    for variable in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(variable, str(tmp_path))
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    monkeypatch.setattr(util, "is_wsl", lambda: False)
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "load_config", lambda: {"packages": fake.sections, "settings": {}})
    monkeypatch.setattr(versions, "uv_tools", dict)
    monkeypatch.setattr(versions, "uv_commits", dict)
    monkeypatch.setattr(Inventory, "present", lambda _self, name, _cfg: name in fake.have)
    monkeypatch.setattr(Inventory, "version", lambda _self, name, _cfg: fake.have[name])
    monkeypatch.setattr(newest, "version", lambda name, _cfg: fake.upstream[name])
    monkeypatch.setattr(apm_skills, "active", lambda: False)
    monkeypatch.setattr(sync, "install", fake.install)
    return fake


def _run(*, apply: bool = False, name: str | None = None, with_debs: bool = False) -> bool:
    return upgrade.upgrade.body(Context(), apply=apply, name=name, with_debs=with_debs)


def _everything_below(folder: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def test_without_apply_nothing_is_installed_or_written(machine, monkeypatch, tmp_path, capsys):
    machine.add("alpha", "1.0", "2.0")
    lock.put({"alpha": "1.0"})
    places = (tmp_path, util.LOCK_PATH.parent)
    before = [_everything_below(place) for place in places]
    monkeypatch.setattr(sync, "install", lambda *_: pytest.fail("installed something"))
    assert _run() is True
    assert [_everything_below(place) for place in places] == before
    out = capsys.readouterr().out
    assert "alpha  1.0 -> 2.0" in out
    assert "nothing was changed" in out


def test_apply_installs_and_then_locks(machine):
    machine.add("alpha", "1.0", "2.0")
    machine.add("beta", "3.0", "3.0")
    _run(apply=True)
    assert machine.have == {"alpha": "2.0", "beta": "3.0"}
    assert lock.own() == {"alpha": "2.0"}


def test_the_lock_never_names_a_version_that_did_not_get_installed(machine):
    machine.add("alpha", "1.0", "2.0")
    machine.add("beta", "1.0", "2.0")
    machine.stuck = {"alpha"}
    with pytest.raises(Exit):
        _run(apply=True)
    assert lock.own() == {"beta": "2.0"}


def test_something_newer_than_upstreams_newest_is_left(machine):
    machine.add("alpha", "3.0", "2.0")
    assert _run(apply=True) is False
    assert machine.have == {"alpha": "3.0"}


def test_name_takes_only_that_package(machine):
    machine.add("alpha", "1.0", "2.0")
    machine.add("beta", "1.0", "2.0")
    _run(apply=True, name="beta")
    assert machine.have == {"alpha": "1.0", "beta": "2.0"}


def test_a_name_that_is_nothing_here_is_an_error(machine):
    with pytest.raises(Exit, match="nonsense"):
        _run(name="nonsense")


def test_deb_packages_are_shown_and_wait_for_their_flag(machine, capsys):
    machine.add("alpha", "1.0", "2.0", method="deb-github", repo="a/b")
    _run(apply=True)
    assert "only with --with-debs: alpha" in capsys.readouterr().out
    assert machine.have == {"alpha": "1.0"}
    _run(apply=True, with_debs=True)
    assert machine.have == {"alpha": "2.0"}


def test_an_unknown_version_moves_only_by_name(machine, capsys):
    machine.add("alpha", None, "2.0")
    _run(apply=True)
    assert machine.have == {"alpha": None}
    assert "--name" in capsys.readouterr().out
    _run(apply=True, name="alpha")
    assert machine.have == {"alpha": "2.0"}


def test_an_override_holds_and_latest_moves_without_a_lock_entry(machine, capsys):
    machine.add("alpha", "1.0", "2.0")
    machine.add("beta", "1.0", "2.0")
    util.OVERRIDES_PATH.write_text(
        '[packages.alpha]\nversion = "1.0"\n[packages.beta]\nversion = "latest"\n', encoding="utf-8"
    )
    _run(apply=True)
    assert machine.have == {"alpha": "1.0", "beta": "2.0"}
    assert lock.own() == {}
    assert "overrides.toml names its version" in capsys.readouterr().out


def test_upstream_not_answering_is_one_packages_problem(machine, monkeypatch, capsys):
    machine.add("alpha", "1.0", "2.0")
    machine.add("beta", "1.0", "2.0")

    def ask(name: str, _cfg: util.PackageConfig) -> str:
        if name == "alpha":
            raise newest.LookupFailed("no route")
        return "2.0"

    monkeypatch.setattr(newest, "version", ask)
    _run(apply=True)
    assert machine.have == {"alpha": "1.0", "beta": "2.0"}
    assert "alpha: upstream did not answer: no route" in capsys.readouterr().out


def test_skills_are_compared_by_commit_and_moved_by_apm(machine, monkeypatch, tmp_path):
    apm_lock = tmp_path / ".apm" / "apm.lock.yaml"
    apm_lock.parent.mkdir()
    apm_lock.write_text(
        "dependencies:\n- repo_url: someone/skills\n  materialization_repo_url: Someone/Skills\n"
        f"  host: github.com\n  resolved_commit: {COMMIT}\n  deployed_files:\n  - .agents/skills/x\n",
        encoding="utf-8",
    )
    ran: list[bool] = []
    monkeypatch.setattr(apm_skills, "active", lambda: True)
    monkeypatch.setattr(ai, "update_skills", lambda _c: ran.append(True))
    monkeypatch.setattr(newest, "head", lambda _address: COMMIT)
    assert _run(apply=True) is False
    monkeypatch.setattr(newest, "head", lambda address: "b" * 40 if address.endswith("/someone/skills") else "")
    _run(apply=True)
    assert ran == [True]
    assert lock.own() == {}


def test_setup_never_upgrades():
    """The whole reason the command exists separately: setup reproduces, upgrade takes upstream."""
    assert upgrade.upgrade not in setup.PACKAGES_PHASE + setup.WINDOWS_PHASE


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"method": "apt"}, "apt decides"),
        ({"method": "script"}, "vendor's installer"),
        ({"method": "uv-tool", "package": "x==1.0"}, "setup.toml names"),
        ({"method": "deb-github", "tag": "nightly"}, "nightly"),
        ({"method": "binary", "url": "https://host/latest/x"}, "always serves the newest"),
        ({"method": "archive", "download_url": "https://host/{version}", "self_updates": True}, "updates itself"),
    ],
)
def test_what_no_lock_can_hold_says_why(fields, reason):
    assert reason in (newest.unlockable(cast(util.PackageConfig, cast(object, fields))) or "")
