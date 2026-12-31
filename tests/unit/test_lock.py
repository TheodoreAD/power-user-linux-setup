"""setup.lock: what is read, which entry wins, and what an installer makes of it."""

import pytest
from invoke import Context, Exit

from tasks import lock, newest, python, util, versions

REAL_SHIPPED = lock.SHIPPED


@pytest.fixture(autouse=True)
def _linux(monkeypatch):
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    monkeypatch.setattr(util, "DRY_RUN", False)


def _ship(**entries: str) -> None:
    lock.put({name.replace("_", "-"): v for name, v in entries.items()}, lock.SHIPPED)


def _override(name: str, version: str) -> None:
    util.OVERRIDES_PATH.write_text(f'[packages.{name}]\nversion = "{version}"\n', encoding="utf-8")
    util.load_version_overrides.cache_clear()


def test_the_shipped_lock_covers_what_a_lock_can_hold_and_nothing_else():
    tables = lock.read(REAL_SHIPPED)
    for platform in util.Platform:
        sections = util.sections(platform)
        lockable = {n for n, cfg in sections.items() if newest.has_version(cfg) and newest.unlockable(cfg) is None}
        node = sections["node"]
        npm = {f"npm/{p}" for p in node.get("global_packages", []) if node.get("method") == "nvm"}
        assert set(tables[platform.value]) == lockable | npm


def test_what_is_written_is_read_back_the_same():
    lock.put({"npm/@scope/tool": "1.2.3", "go": "go1.25.1"})
    lock.put({"k9s": "0.50.6", "go": None})
    assert lock.own() == {"npm/@scope/tool": "1.2.3", "k9s": "0.50.6"}


def test_writing_one_platform_keeps_the_other():
    lock.put({"fd": "10.0.0"}, platform="windows")
    lock.put({"k9s": "0.50.6"})
    assert lock.read(util.LOCK_PATH) == {"windows": {"fd": "10.0.0"}, "linux": {"k9s": "0.50.6"}}


@pytest.mark.parametrize(
    "text",
    [
        "format = 2\n",
        "[linux]\nk9s = '1'\n",
        "format = 1\n[linux]\nk9s = '1; rm -rf /'\n",
        "format = 1\n[linux]\nk9s = 1\n",
        "format = 1\n[linux]\n'$(x)' = '1'\n",
        "format = 1\n[macos]\nk9s = '1'\n",
        "not toml",
    ],
)
def test_a_lock_that_is_not_understood_stops_the_run(text):
    util.LOCK_PATH.write_text(text, encoding="utf-8")
    with pytest.raises(Exit):
        lock.version("k9s")


def test_this_machines_entry_beats_the_shipped_one_and_an_override_beats_both():
    _ship(k9s="0.1.0", dive="0.2.0")
    lock.put({"k9s": "0.3.0"})
    assert (versions.chosen("k9s"), versions.chosen("dive")) == ("0.3.0", "0.2.0")
    _override("k9s", "0.4.0")
    assert versions.chosen("k9s") == "0.4.0"
    _override("k9s", "latest")
    assert versions.chosen("k9s") is None


def test_the_lock_alone_never_asks_to_move_a_package_that_is_there():
    """`asked()` is what makes an installer replace something, so the lock must not reach it."""
    _ship(k9s="0.1.0")
    assert versions.asked("k9s") is None


def test_asking_replaces_the_overrides_and_only_for_as_long():
    _override("k9s", "0.4.0")
    with versions.asking({"dive": "1.0"}):
        assert (versions.asked("k9s"), versions.asked("dive")) == (None, "1.0")
    assert versions.asked("k9s") == "0.4.0"


@pytest.mark.parametrize(
    ("version", "than", "expected"),
    [
        ("1.9", "1.10", True),
        ("1.10", "1.9", False),
        ("go1.25", "go1.25.1", True),
        ("v2.0", "2.0", False),
        ("2.0", "2.0.0", None),
        ("2.0rc1", "2.0", None),
        ("a" * 40, "1.0", None),
        ("nightly", "1.0", None),
    ],
)
def test_older(version, than, expected):
    assert versions.older(version, than) is expected


@pytest.mark.parametrize(
    ("have", "expected"),
    [(None, "copier==9.0.0"), ("8.0.0", "copier==9.0.0"), ("9.5.0", "copier==9.5.0")],
    ids=["missing", "behind", "ahead"],
)
def test_a_uv_tool_goes_up_to_the_lock_and_never_down(have, expected):
    _ship(copier="9.0.0")
    assert versions.uv_requirement("copier", "copier", have) == expected


def test_a_version_setup_toml_names_beats_the_lock():
    _ship(apm="2.0.0")
    assert versions.uv_requirement("apm", "apm-cli==1.0.2") == "apm-cli==1.0.2"


def test_a_uv_tool_from_git_is_installed_at_the_locked_commit_and_then_left(monkeypatch, capsys):
    commit = "c" * 40
    _ship(repo_tasks=commit)
    package = "repo-tasks @ git+https://host/a/repo-tasks@main"
    assert versions.uv_requirement("repo-tasks", package) == f"repo-tasks @ git+https://host/a/repo-tasks@{commit}"

    monkeypatch.setattr(python.deploy, "apply_config_files", lambda *_: None)
    monkeypatch.setattr(Context, "run", lambda _self, command, **_: pytest.fail(f"ran {command}"))
    python._install_tool(Context(), "repo-tasks", {"package": package}, "3.14", {"repo-tasks": "0.1.0"})
    assert "inv sync" in capsys.readouterr().out
