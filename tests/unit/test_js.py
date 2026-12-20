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
from repo_tasks import javascript, projects

import tasks
from tasks import cli, js


def _run(task: object) -> None:
    """Call a task's own function, without invoke's machinery around it."""
    cast(Callable[[Context], None], cast(Task[Callable[..., object]], task).body)(Context())


def test_the_quality_gate_runs_the_javascript_tasks_too():
    """`quality.check` is what CI runs and `quality.precommit` what a commit is gated on, so the
    JavaScript steps have to be in both, and `quality.fix` has to format it. They are repo-tasks'
    (`js_check`, `js_apply`); this pins that the namespace built here still carries them."""
    quality = tasks.namespace.collections["quality"]

    assert javascript.js_apply in quality.tasks["fix"].pre
    assert javascript.js_check in quality.tasks["check"].pre
    assert javascript.js_check in quality.tasks["precommit"].pre


def test_this_repo_declares_its_javascript_root():
    """Without the declaration both steps no-op, so the gate would pass on code it never looked at."""
    assert projects.javascript_roots(js._REPO_ROOT) == ["config/herdr-app"]
    assert (js.APP_DIR / "package-lock.json").is_file()


def test_the_checkouts_javascript_tasks_do_not_ship_in_the_shim():
    """They act on this checkout, so a machine with only `spowse` has no use for them: not Herdr's
    type files, and not repo-tasks' `javascript.install`, which reads this checkout's declaration."""
    assert list(tasks.namespace.collections["js"].tasks) == ["pull-types"]
    assert "javascript" in tasks.namespace.collections
    assert "js" not in cli.production_namespace().collections
    assert "javascript" not in cli.production_namespace().collections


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


@pytest.mark.skipif(
    shutil.which("node") is None or not (js.APP_DIR / "node_modules" / ".bin").is_dir(),
    reason="needs node and `inv javascript.install`",
)
def test_the_whole_javascript_gate_passes_on_the_committed_code(monkeypatch: pytest.MonkeyPatch):
    """The real thing, as the quality gate runs it: Biome and both type passes on config/herdr-app."""
    monkeypatch.chdir(js._REPO_ROOT)

    _run(javascript.js_check)
