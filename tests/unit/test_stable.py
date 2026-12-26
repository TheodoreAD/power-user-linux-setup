"""Unit tests for tasks/stable.py, against real git repositories: a bare one standing in for GitHub and
a clone standing in for the runner's checkout. Only `gh` is replaced."""

import subprocess
import sys
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from tasks import stable


def _git(repo: Path, *args: str) -> str:
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
    done = subprocess.run(["git", *identity, *args], cwd=repo, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def _commit(repo: Path, name: str, text: str) -> str:
    path = repo / name
    path.parent.mkdir(exist_ok=True)
    _ = path.write_text(text, encoding="utf-8")
    _ = _git(repo, "add", "--", name)
    _ = _git(repo, "commit", "-q", "-m", name)
    return _git(repo, "rev-parse", "HEAD")


def _release(repo: Path, version: str) -> str:
    """A released commit: the version file, on master, tagged, and all of it on the host."""
    commit = _commit(repo, "pyproject.toml", f'[project]\nversion = "{version}"\n')
    _ = _git(repo, "tag", f"v{version}")
    _ = _git(repo, "push", "-q", "origin", "HEAD:refs/heads/master", f"v{version}")
    return commit


def _host_stable(repo: Path) -> str:
    return _git(repo, "ls-remote", "origin", "refs/tags/stable").partition("\t")[0]


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    host, clone = tmp_path / "host.git", tmp_path / "clone"
    _ = subprocess.run(["git", "init", "-q", "--bare", str(host)], check=True)
    _ = subprocess.run(["git", "clone", "-q", str(host), str(clone)], check=True, capture_output=True)
    _ = _git(clone, "checkout", "-q", "-b", "master")
    monkeypatch.chdir(clone)
    return clone


def test_the_first_release_creates_stable(repo: Path):
    commit = _release(repo, "1.0.0")
    _ = stable.publish("v1.0.0")
    assert _host_stable(repo) == commit


def test_the_next_release_moves_stable_forward(repo: Path):
    _ = _release(repo, "1.0.0")
    _ = stable.publish("v1.0.0")
    commit = _release(repo, "1.1.0")
    _ = stable.publish("v1.1.0")
    assert _host_stable(repo) == commit


def test_publishing_the_same_release_again_changes_nothing(repo: Path):
    commit = _release(repo, "1.0.0")
    _ = stable.publish("v1.0.0")
    assert "already" in stable.publish("v1.0.0")
    assert _host_stable(repo) == commit


def test_an_older_release_does_not_move_stable_backwards(repo: Path):
    """What running the workflow by hand on an old tag would ask for."""
    _ = _release(repo, "1.0.0")
    newest = _release(repo, "1.1.0")
    _ = stable.publish("v1.1.0")
    with pytest.raises(SystemExit, match="backwards"):
        _ = stable.publish("v1.0.0")
    assert _host_stable(repo) == newest


@pytest.mark.parametrize("tag", ["v1.0.0rc1", "v2026.10.05", "v2026.12.14.1", "1.0.0", "stable"])
def test_a_tag_that_is_no_final_version_is_refused(repo: Path, tag: str):
    with pytest.raises(SystemExit, match="not a final version"):
        _ = stable.publish(tag)


def test_an_old_date_tag_that_reads_like_a_version_is_refused(repo: Path):
    """`v2026.12.14` has the shape of a version. Its version file never said so."""
    _ = _release(repo, "0.1.0")
    _ = _git(repo, "tag", "v2026.12.14")
    with pytest.raises(SystemExit, match=r"says 0\.1\.0"):
        _ = stable.publish("v2026.12.14")
    assert _host_stable(repo) == ""


def test_a_version_tag_outside_master_is_refused(repo: Path):
    _ = _release(repo, "1.0.0")
    _ = _git(repo, "checkout", "-q", "-b", "develop")
    _ = _commit(repo, "pyproject.toml", '[project]\nversion = "1.1.0"\n')
    _ = _git(repo, "tag", "v1.1.0")
    with pytest.raises(SystemExit, match="never released"):
        _ = stable.publish("v1.1.0")
    assert _host_stable(repo) == ""


@pytest.mark.parametrize(
    ("days", "waiting", "expected"),
    [(13, 5, False), (14, 5, True), (60, 0, False)],
    ids=["recent", "old-with-work-waiting", "old-with-nothing-new"],
)
def test_a_release_is_overdue_after_two_weeks_with_work_waiting(days: int, waiting: int, expected: bool):
    now = datetime(2027, 2, 1, tzinfo=UTC)
    assert stable.overdue(now - timedelta(days=days), now, waiting) is expected


class _Gh:
    """Stands in for `gh`: answers the issue list, and records what would be changed."""

    def __init__(self, listed: str) -> None:
        self.changes: list[tuple[str, ...]] = []
        self._listed: str = listed
        self._real: Callable[..., str] = stable._run

    def run(self, *command: str) -> str:
        if command[0] != "gh":
            return self._real(*command)
        if command[1:3] == ("issue", "list"):
            return self._listed
        self.changes.append(command[1:4])
        return ""


def _later() -> datetime:
    return datetime.now(UTC) + timedelta(days=30)


def test_the_reminder_opens_one_issue(repo: Path, monkeypatch: pytest.MonkeyPatch):
    _ = _release(repo, "1.0.0")
    _ = stable.publish("v1.0.0")
    _ = _commit(repo, "setup.toml", "new")
    gh = _Gh('[{"number": 3, "title": "something else"}]')
    monkeypatch.setattr(stable, "_run", gh.run)
    _ = stable.remind(_later())
    assert gh.changes == [("issue", "create", "--title")]


def test_the_reminder_updates_the_issue_that_is_open(repo: Path, monkeypatch: pytest.MonkeyPatch):
    _ = _release(repo, "1.0.0")
    _ = stable.publish("v1.0.0")
    _ = _commit(repo, "setup.toml", "new")
    gh = _Gh(f'[{{"number": 7, "title": "{stable.ISSUE_TITLE}"}}]')
    monkeypatch.setattr(stable, "_run", gh.run)
    _ = stable.remind(_later())
    assert gh.changes == [("issue", "edit", "7")]


def test_plans_alone_are_no_reason_for_a_release(repo: Path, monkeypatch: pytest.MonkeyPatch):
    _ = _release(repo, "1.0.0")
    _ = stable.publish("v1.0.0")
    _ = _commit(repo, "plans/idea.md", "an idea")
    gh = _Gh("[]")
    monkeypatch.setattr(stable, "_run", gh.run)
    assert "no reminder" in stable.remind(_later())
    assert gh.changes == []


def test_a_release_closes_the_reminder(monkeypatch: pytest.MonkeyPatch):
    gh = _Gh(f'[{{"number": 7, "title": "{stable.ISSUE_TITLE}"}}]')
    monkeypatch.setattr(stable, "_run", gh.run)
    stable.close_reminder("v1.0.0")
    assert gh.changes == [("issue", "close", "7")]


def test_it_runs_on_a_python_with_nothing_installed():
    """The runner has no venv: `-I -S` leaves only the standard library."""
    command = [sys.executable, "-I", "-S", str(Path(stable.__file__)), "--help"]
    assert subprocess.run(command, capture_output=True, check=False).returncode == 0
