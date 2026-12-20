"""The JavaScript gate (tasks/js.py): its tasks are wired into the one quality gate, stay out of the
`spowse` shim, say what is missing instead of failing obscurely, and the files that gate checks are
the ones in the strict type list."""

import json
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest
from invoke import Context, Exit, Task

import tasks
from tasks import cli, js


def _run(task: object) -> None:
    """Call a task's own function, without invoke's machinery around it."""
    cast(Callable[[Context], None], cast(Task[Callable[..., object]], task).body)(Context())


def test_the_quality_gate_runs_the_javascript_tasks_too():
    """`quality.check` is what CI runs and `quality.precommit` what a commit is gated on, so the
    JavaScript steps have to be in both, and `quality.fix` has to format it."""
    quality = tasks.namespace.collections["quality"]

    assert js.fix in quality.tasks["fix"].pre
    assert js.check in quality.tasks["check"].pre
    assert js.check in quality.tasks["precommit"].pre


def test_the_javascript_tasks_belong_to_the_checkout_and_do_not_ship_in_the_shim():
    """They act on config/herdr-app in this repo, so a machine with only `spowse` has no use for them."""
    assert "js" in tasks.namespace.collections
    assert "js" not in cli.production_namespace().collections


@pytest.mark.parametrize("name", ["lint", "fix", "types"])
def test_a_task_without_the_tools_installed_says_what_to_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, name: str
):
    monkeypatch.setattr(js, "APP_DIR", tmp_path)

    with pytest.raises(Exit, match=r"inv js\.install"):
        _run({"lint": js.lint, "fix": js.fix, "types": js.types}[name])


def test_pull_types_copies_the_apps_two_files_and_leaves_our_own(monkeypatch, tmp_path):
    home, types = tmp_path / "home", tmp_path / "types"
    app = home / ".config" / "herdr-app"
    app.mkdir(parents=True)
    for name in js._APP_TYPE_FILES:
        (app / name).write_text(f"// {name}\n", encoding="utf-8")
    types.mkdir()
    (types / "herdr-typed.d.ts").write_text("ours\n", encoding="utf-8")
    monkeypatch.setattr(Path, "home", lambda: home)
    monkeypatch.setattr(js, "_TYPES", types)

    _run(js.pull_types)

    assert sorted(p.name for p in types.iterdir()) == sorted([*js._APP_TYPE_FILES, "herdr-typed.d.ts"])
    assert (types / "herdr-typed.d.ts").read_text(encoding="utf-8") == "ours\n"


def test_pull_types_without_the_app_started_names_the_missing_files(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)

    with pytest.raises(Exit, match=r"gpui-kit\.d\.ts.*start Herdr"):
        _run(js.pull_types)


def _strict_config() -> dict[str, list[str]]:
    return cast(dict[str, list[str]], json.loads((js.APP_DIR / "tsconfig.strict.json").read_text(encoding="utf-8")))


def _strict_files() -> list[Path]:
    config = _strict_config()
    return [
        path
        for pattern in config["include"]
        if not pattern.endswith(".d.ts")
        for path in js.APP_DIR.glob(pattern)
        if path.is_file()
    ]


def test_every_pattern_in_the_strict_type_list_matches_a_file():
    """A path renamed away from the list would be checked loosely again with nothing saying so."""
    config = _strict_config()

    for pattern in config["include"]:
        assert list(js.APP_DIR.glob(pattern)), pattern


def test_no_file_in_the_strict_list_opts_out_of_checking():
    for path in _strict_files():
        text = path.read_text(encoding="utf-8")
        assert "@ts-nocheck" not in text, path
        assert "@ts-ignore" not in text, path


@pytest.mark.skipif(shutil.which("node") is None or not js._installed(), reason="needs node and `inv js.install`")
def test_the_whole_javascript_gate_passes_on_the_committed_code():
    """The real thing, as the quality gate runs it: Biome and both type passes on config/herdr-app."""
    _run(js.lint)
    _run(js.types)
