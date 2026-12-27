"""Unit tests for tasks/__init__.py: the namespace builds successfully with every expected
top-level collection name, and _import_repo_tasks_modules' degraded branch (repo_tasks not
importable, e.g. bootstrap.sh's zero-install path) is exercised directly via its
simulate_missing parameter rather than faking an import failure via sys.modules patching."""

import subprocess
import sys
from pathlib import Path

import invoke
import pytest
from invoke import Collection

import tasks


def test_namespace_contains_every_top_level_collection():
    names = set(tasks.namespace.collections.keys())
    expected = {
        "ai",
        "allowlist",
        "apt",
        "certs",
        "clean",
        "deploy",
        "devcontainer",
        "docker",
        "fonts",
        "git",
        "gnome",
        "identity",
        "ide",
        "proxy",
        "python",
        "screenshot",
        "secrets",
        "ssh",
        "system",
        "tools",
        "node",
        "verify",
        "wsl",
        "zsh",
    }
    assert expected <= names


def test_namespace_has_setup_as_bare_top_level_task():
    assert "setup" in tasks.namespace.task_names


def test_namespace_publishes_repo_tasks_test_namespace():
    test_collection = tasks.namespace.collections.get("test")
    assert test_collection is not None
    assert {"unit", "integration", "smoke", "regression", "all"} <= set(test_collection.task_names)


def test_namespace_publishes_repo_tasks_deps_namespace():
    """`deps.check` is in `quality.check`'s pre-chain, so the gate runs it either way — this is
    about being able to invoke it on its own when it fails."""
    deps_collection = tasks.namespace.collections.get("deps")
    assert deps_collection is not None
    assert {"check", "lock", "audit"} <= set(deps_collection.task_names)


def test_namespace_publishes_repo_tasks_ci_namespace():
    """`ci.status` is the only thing here that reads a run's *annotations*, and an annotation on a
    green run is the sole signal for a deprecation — `actions/checkout@v4` carried one for eleven
    months while CI passed. The namespace went unpublished long enough that a whole CI sweep was
    done with raw `gh api` calls instead."""
    ci_collection = tasks.namespace.collections.get("ci")
    assert ci_collection is not None
    assert {"status", "check-actions"} <= set(ci_collection.task_names)


def test_namespace_publishes_what_a_release_needs():
    collections = tasks.namespace.collections
    assert {"gitflow", "protect", "release", "semver", "version"} <= set(collections)
    assert {"release-start", "release-finalize", "hotfix-start"} <= set(collections["gitflow"].task_names)


def test_import_repo_tasks_modules_returns_real_modules_when_available():
    modules = tasks._import_repo_tasks_modules()
    assert len(modules) == 16
    assert all(module is not None for module in modules)


def test_import_repo_tasks_modules_degrades_to_all_none_when_missing():
    result = tasks._import_repo_tasks_modules(simulate_missing=True)
    assert result == (None,) * 16


def test_namespace_publishes_repo_tasks_doctor_as_a_dev_only_task():
    """`inv doctor` reports on the dev checkout (venv, lock, layered configs, runner wiring), so it is
    published unnested beside `configure`, and marked dev-only so the `spowse` shim, which has no
    repo to examine, does not ship it."""
    assert "doctor" in tasks.namespace.task_names
    assert tasks.util.is_dev_only(tasks.namespace.tasks["doctor"])


def test_namespace_publishes_repo_tasks_help_as_the_default_dev_only_task():
    """`inv help` is what a bare `inv` prints: the daily commands, then every area. It is published at
    the root and is the root's default, and dev-only like `doctor`, so `spowse` does not ship it."""
    assert "help" in tasks.namespace.task_names
    assert tasks.namespace.default == "help"
    assert tasks.util.is_dev_only(tasks.namespace.tasks["help"])


def test_runner_is_installed_with_report_mode_when_the_env_var_is_set(monkeypatch: pytest.MonkeyPatch):
    """Exporting REPO_TASKS_RUN_REPORT is not sufficient on its own — repo_tasks swaps the runner on
    its own collection, which this repo does not use — so the wiring here is the whole mechanism, and
    its absence is silent: the gate just keeps printing stock invoke output."""
    monkeypatch.setenv("REPO_TASKS_RUN_REPORT", "1")
    collection = Collection()
    assert tasks._configure_runner(collection) is True
    assert collection.configuration()["runners"]["local"].__name__ == "ReportingLocal"


def test_runner_is_installed_as_the_failure_note_when_the_env_var_is_unset(monkeypatch: pytest.MonkeyPatch):
    """Stock invoke for a human at a terminal and for CI is kept, plus one closing line naming the
    command that failed and its exit code: report mode is the opt-in, the failure line is not."""
    monkeypatch.delenv("REPO_TASKS_RUN_REPORT", raising=False)
    collection = Collection()
    assert tasks._configure_runner(collection) is False
    assert collection.configuration()["runners"]["local"].__name__ == "FailureNoteLocal"


def test_runner_degrades_when_repo_tasks_is_missing(monkeypatch: pytest.MonkeyPatch):
    """bootstrap.sh's zero-install path, where the variable can be set and repo_tasks is absent."""
    monkeypatch.setenv("REPO_TASKS_RUN_REPORT", "1")
    collection = Collection()
    assert tasks._configure_runner(collection, simulate_missing=True) is False
    assert "runners" not in collection.configuration()


def test_a_bare_invoke_loads_the_tasks_with_nothing_of_this_repo_installed():
    """What bootstrap.sh leaves on a new machine. `-S` skips the .pth file that makes this checkout
    importable here, which is what hid a missing package until CI and every fresh install failed."""
    repo = Path(tasks.__file__).parent.parent
    code = (
        "import sys; sys.path.append(sys.argv[1]); from invoke.loader import FilesystemLoader; "
        "FilesystemLoader(start=sys.argv[2]).load('tasks')"
    )
    command = [sys.executable, "-I", "-S", "-c", code, str(Path(invoke.__file__).parent.parent), str(repo)]
    loaded = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)
    assert loaded.returncode == 0, loaded.stderr
