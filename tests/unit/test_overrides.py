"""`inv overrides.absorb`, with a real local git repository as the source."""

import subprocess
from pathlib import Path

import pytest
from invoke import Exit

from tasks import deploy, lock, overrides, util

OVERRIDES = '[packages.wezterm]\nversion = "1.2.3"\n'
LOCK = 'format = 1\n\n[linux]\n"k9s" = "0.1.0"\n\n[windows]\n"k9s" = "0.1.0"\n'
OWN_LUA = "-- my own\n"
LUA = Path(".config/wezterm/wezterm.lua")


@pytest.fixture
def home(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "home"
    folder.mkdir()
    for variable in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(variable, str(folder))
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "deployed.json")
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "ASSUME_YES", False)
    monkeypatch.setattr(util, "confirm", lambda *_args, default, **_: default)
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    return folder


@pytest.fixture
def source(tmp_path, home) -> Path:
    """Somebody's repo, with files at the agreed places and others beside them."""
    repo = tmp_path / "my-config"
    base = repo / overrides.FOLDER
    for name, text in {
        "overrides.toml": OVERRIDES,
        "setup.lock": LOCK,
        f"home/{LUA.as_posix()}": OWN_LUA,
        "home/.ssh/authorized_keys": "not for this\n",
        "notes.md": "hello\n",
    }.items():
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    (repo / "README.md").write_text("mine\n", encoding="utf-8")
    git = ["git", "-C", str(repo), "-c", "user.name=x", "-c", "user.email=x@example.com"]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "."], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "one"], check=True)
    return repo


@pytest.mark.parametrize("as_url", [True, False], ids=["git address", "folder"])
def test_the_agreed_files_are_taken_and_the_rest_is_named(source, home, capsys, as_url):
    overrides.take_from(source.as_uri() if as_url else str(source))
    assert util.OVERRIDES_PATH.read_text(encoding="utf-8") == OVERRIDES
    assert lock.own() == {"k9s": "0.1.0"}
    assert (util.OWN_FILES / LUA).read_text(encoding="utf-8") == OWN_LUA
    assert util.load_version_overrides() == {"wezterm": "1.2.3"}
    out = capsys.readouterr().out
    assert "left out: home/.ssh/authorized_keys" in out
    assert "left out: notes.md" in out
    assert not (home / ".ssh").exists()


def _lua() -> deploy.Managed:
    cfg = util.load_config()["packages"]["wezterm"]
    return next(m for m in deploy.config_file_entries("wezterm", cfg) if m.path == Path.home() / LUA)


def test_the_own_file_is_what_gets_seeded(source, home):
    overrides.take_from(str(source))
    deploy.deploy(_lua())
    assert (home / LUA).read_text(encoding="utf-8") == OWN_LUA


def test_a_file_pulse_seeded_is_replaced_with_its_difference_shown(source, home, capsys):
    deploy.deploy(_lua())
    overrides.take_from(str(source))
    assert (home / LUA).read_text(encoding="utf-8") == OWN_LUA
    assert "+-- my own" in capsys.readouterr().out


def test_a_seeded_file_edited_here_is_left_alone(source, home):
    deploy.deploy(_lua())
    (home / LUA).write_text("-- edited here\n", encoding="utf-8")
    overrides.take_from(str(source))
    assert (home / LUA).read_text(encoding="utf-8") == "-- edited here\n"


def test_a_file_that_differs_is_shown_and_kept_and_the_run_stops(source, home, capsys):
    util.OVERRIDES_PATH.write_text("[packages.atuin]\nenabled = true\n", encoding="utf-8")
    with pytest.raises(Exit, match="kept"):
        overrides.take_from(str(source))
    assert "atuin" in util.OVERRIDES_PATH.read_text(encoding="utf-8")
    out = capsys.readouterr().out
    assert "-[packages.atuin]" in out
    assert "+[packages.wezterm]" in out

    overrides.take_from(str(source), yes=True)
    assert util.OVERRIDES_PATH.read_text(encoding="utf-8") == OVERRIDES


@pytest.mark.parametrize(("name", "text"), [("overrides.toml", "[broken"), ("setup.lock", "format = 7\n")])
def test_a_file_that_would_break_every_run_is_refused_before_anything_is_written(source, home, name, text):
    (source / overrides.FOLDER / name).write_text(text, encoding="utf-8")
    with pytest.raises(Exit):
        overrides.take_from(str(source))
    assert not util.OVERRIDES_PATH.exists()
    assert not util.LOCK_PATH.exists()


def test_a_dry_run_writes_nothing(source, home, monkeypatch):
    monkeypatch.setattr(util, "DRY_RUN", True)
    overrides.take_from(str(source))
    assert not util.OVERRIDES_PATH.exists()
    assert not util.OWN_FILES.exists()


@pytest.mark.parametrize("where", ["no-such-folder", "empty"])
def test_a_source_without_the_folder_is_refused(tmp_path, home, where):
    (tmp_path / "empty").mkdir()
    with pytest.raises(Exit):
        overrides.take_from(str(tmp_path / where) if where == "empty" else where)


def test_a_package_the_incoming_overrides_enables_brings_its_config_file(source, home):
    # codex ships disabled, so under this machine's own settings its file would be left out.
    base = source / overrides.FOLDER
    (base / "overrides.toml").write_text("[packages.codex]\nenabled = true\n", encoding="utf-8")
    (base / "home/.codex").mkdir(parents=True)
    (base / "home/.codex/config.toml").write_text("# my own\n", encoding="utf-8")
    overrides.take_from(str(source))
    assert (util.OWN_FILES / ".codex/config.toml").is_file()
