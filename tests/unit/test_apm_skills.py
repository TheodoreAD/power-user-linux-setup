"""tasks/apm_skills.py: the manifest, the hand-edit check and the takeover from the `skills` CLI, on
a home under tmp_path. APM itself is stood in for by a context that records the command and does to
the tree what the trial saw APM do (plans/2026-12-20-replace-npx-skills-with-apm.md)."""

import hashlib
import json
from collections.abc import Callable
from pathlib import Path
from typing import cast, override

import pytest
from invoke import Context, Exit, Result

from tasks import apm_skills, deploy, util

REPO = "owner/skills"
ALL = [apm_skills.Source(REPO, local=False, names=None)]


@pytest.fixture(autouse=True)
def _isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "ASSUME_YES", False)
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "state" / "deployed.json")
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    monkeypatch.setattr(apm_skills, "layout", lambda: apm_skills.Layout(tmp_path / "home"))
    monkeypatch.setattr(apm_skills, "executable", lambda _where: "apm")


@pytest.fixture
def where() -> apm_skills.Layout:
    return apm_skills.layout()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(text, encoding="utf-8", newline="\n")


def _cli_install(where: apm_skills.Layout, *names: str, source: str = REPO) -> None:
    """What `skills add` leaves: the copy, Claude Code's link to it, and the lock record."""
    data = json.loads(where.cli_lock.read_text(encoding="utf-8")) if where.cli_lock.exists() else {"skills": {}}
    for name in names:
        _write(where.agents / name / "SKILL.md", f"{name} old\n")
        where.claude.mkdir(parents=True, exist_ok=True)
        apm_skills._link(where.agents / name, where.claude / name)
        data["skills"][name] = {"source": source, "sourceType": "github"}
    _write(where.cli_lock, json.dumps(data))


def _apm_install(where: apm_skills.Layout, *names: str) -> None:
    """What `apm install` leaves: a copy in each folder, and a hash per file in the lock."""
    lines = ["deployments:", "  deployed_file_hashes:"]
    for name in names:
        for root in (".agents", ".claude"):
            rel = f"{root}/skills/{name}/SKILL.md"
            _write(where.home / rel, f"{name} published\n")
            lines.append(f"    {rel}: sha256:{hashlib.sha256((where.home / rel).read_bytes()).hexdigest()}")
    _write(where.lock, "\n".join(lines) + "\n")


class _Apm(Context):
    def __init__(self, effect: Callable[[], None] | None = None, *, ok: bool = True) -> None:
        super().__init__()
        self.commands: list[str] = []
        self._effect: Callable[[], None] | None = effect
        self._ok: bool = ok

    @override
    def run(self, command: str, **kwargs: object) -> Result:
        assert kwargs.get("env") == {"APM_NON_INTERACTIVE": "1"}
        self.commands.append(command)
        if self._effect:
            self._effect()
        return Result(exited=0 if self._ok else 1)


def _cli_names(where: apm_skills.Layout) -> set[str]:
    return set(apm_skills._read_cli_lock(where.cli_lock)["skills"])


def test_entries_naming_one_repo_merge_and_a_whole_repo_entry_wins(tmp_path: Path):
    entries: list[tuple[str, util.SkillEntry]] = [
        ("a", {"source": "npx", "repo": "o/one", "names": ["y"]}),
        ("b", {"source": "npx", "repo": "o/one", "names": ["x"]}),
        ("c", {"source": "npx", "repo": "o/two", "names": ["z"]}),
        ("d", {"source": "npx", "repo": "o/two"}),
    ]
    assert apm_skills.sources(entries, tmp_path) == [
        apm_skills.Source("o/one", local=False, names=("x", "y")),
        apm_skills.Source("o/two", local=False, names=None),
    ]


def test_an_entry_choosing_agents_is_refused(tmp_path: Path):
    with pytest.raises(Exit, match="agents"):
        _ = apm_skills.sources([("a", {"source": "npx", "repo": "o/one", "agents": ["codex"]})], tmp_path)


def test_manifest_lists_whole_repos_names_and_folders():
    text = apm_skills.manifest_text(
        [
            apm_skills.Source("o/whole", local=False, names=None),
            apm_skills.Source("o/some", local=False, names=("x",)),
            apm_skills.Source("/srv/mine", local=True, names=None),
        ]
    )
    body = cast(dict[str, object], json.loads(text.split("\n", 1)[1]))
    assert body["targets"] == ["claude", "agent-skills"]
    assert body["dependencies"] == {"apm": ["o/whole", {"git": "o/some", "skills": ["x"]}, {"path": "/srv/mine"}]}


def test_a_changed_file_is_an_edit_and_a_missing_or_added_one_is_not(where: apm_skills.Layout):
    _apm_install(where, "one", "two")
    _write(where.claude / "one" / "SKILL.md", "mine\n")
    (where.agents / "two" / "SKILL.md").unlink()
    _write(where.agents / "two" / "notes.txt", "mine\n")
    assert apm_skills.edited_files(where) == [".claude/skills/one/SKILL.md"]


def test_takeover_leaves_other_sources_alone(where: apm_skills.Layout):
    _cli_install(where, "ours")
    _cli_install(where, "theirs", source="someone/else")

    def install() -> None:
        assert not (where.agents / "ours").exists()  # APM refuses a folder it did not make
        _apm_install(where, "ours")

    apm_skills.sync(_Apm(install), ALL, yes=True, replace_edited=False)

    assert not apm_skills._is_link(where.claude / "ours")
    assert (where.agents / "ours" / "SKILL.md").read_text() == "ours published\n"
    assert apm_skills._is_link(where.claude / "theirs")
    assert _cli_names(where) == {"theirs"}
    [backup] = where.backups.iterdir()
    assert (backup / "agents" / "ours" / "SKILL.md").read_text() == "ours old\n"


@pytest.mark.parametrize("ok", [False, True], ids=["apm-fails", "apm-owns-nothing-yet-exits-0"])
def test_a_takeover_apm_does_not_complete_puts_the_old_install_back(where: apm_skills.Layout, ok: bool):
    _cli_install(where, "ours")
    if ok:
        apm_skills.sync(_Apm(ok=ok), ALL, yes=True, replace_edited=False)
    else:
        with pytest.raises(Exit):
            apm_skills.sync(_Apm(ok=ok), ALL, yes=True, replace_edited=False)
    assert apm_skills._is_link(where.claude / "ours")
    assert (where.claude / "ours" / "SKILL.md").read_text() == "ours old\n"
    assert _cli_names(where) == {"ours"}


def test_a_folder_a_program_runs_from_is_emptied_file_by_file(
    where: apm_skills.Layout, monkeypatch: pytest.MonkeyPatch
):
    """Windows refuses to rename a folder some process sits in. `shutil.move` then copied it and
    failed half way through the delete, which left a skill incomplete on a real machine."""
    _cli_install(where, "ours")
    held = where.agents / "ours"
    _write(held / "scripts" / "run.py", "old\n")
    real = Path.rename

    def rename(self: Path, target: Path) -> Path:
        if self == held:
            raise PermissionError("in use")
        return real(self, target)

    monkeypatch.setattr(Path, "rename", rename)

    def install() -> None:
        assert not [p for p in held.rglob("*") if p.is_file()]
        _apm_install(where, "ours")

    apm_skills.sync(_Apm(install), ALL, yes=True, replace_edited=False)

    [backup] = where.backups.iterdir()
    assert (backup / "agents" / "ours" / "scripts" / "run.py").read_text() == "old\n"
    assert (held / "SKILL.md").read_text() == "ours published\n"


def test_a_move_that_fails_leaves_every_file_where_it_was(where: apm_skills.Layout, monkeypatch: pytest.MonkeyPatch):
    _cli_install(where, "one", "two")

    def move(source: Path, target: Path) -> None:
        if source == where.agents / "two":
            raise PermissionError("in use")
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = source.rename(target)

    monkeypatch.setattr(apm_skills, "_move_tree", move)
    apm = _Apm()
    with pytest.raises(PermissionError):
        apm_skills.sync(apm, ALL, yes=True, replace_edited=False)
    assert apm.commands == []
    for name in ("one", "two"):
        assert (where.claude / name / "SKILL.md").read_text() == f"{name} old\n"
    assert _cli_names(where) == {"one", "two"}


def test_declining_the_takeover_runs_nothing(where: apm_skills.Layout, monkeypatch: pytest.MonkeyPatch):
    _cli_install(where, "ours")
    monkeypatch.setattr(apm_skills.ui, "ask", lambda *_a, **_k: False)
    apm = _Apm()
    apm_skills.sync(apm, ALL, yes=False, replace_edited=False)
    assert apm.commands == []
    assert not where.manifest.exists()


def test_install_keeps_an_edit_and_says_so(where: apm_skills.Layout, capsys: pytest.CaptureFixture[str]):
    _apm_install(where, "one")
    _write(where.claude / "one" / "SKILL.md", "mine\n")
    apm = _Apm()
    apm_skills.sync(apm, ALL, yes=True, replace_edited=False)
    assert "edited by hand" in capsys.readouterr().out
    assert (where.claude / "one" / "SKILL.md").read_text() == "mine\n"
    assert not any("--force" in command for command in apm.commands)


def test_replace_edited_moves_the_edit_into_a_backup(where: apm_skills.Layout):
    _apm_install(where, "one")
    _write(where.claude / "one" / "SKILL.md", "mine\n")
    apm_skills.sync(_Apm(), ALL, yes=True, replace_edited=True)
    [backup] = where.backups.iterdir()
    assert (backup / ".claude/skills/one/SKILL.md").read_text() == "mine\n"


def test_a_failed_update_names_the_edited_file(where: apm_skills.Layout):
    _apm_install(where, "one")
    _write(where.claude / "one" / "SKILL.md", "mine\n")
    with pytest.raises(Exit, match=r"edited by hand(.|\n)*SKILL\.md"):
        apm_skills.update(_Apm(ok=False), [])


def test_the_way_back_refuses_while_a_file_is_edited(where: apm_skills.Layout):
    _apm_install(where, "one")
    _write(where.claude / "one" / "SKILL.md", "mine\n")
    apm = _Apm()
    with pytest.raises(Exit, match="edited by hand"):
        apm_skills.remove_all(apm, replace_edited=False)
    assert apm.commands == []


def test_the_way_back_empties_the_manifest(where: apm_skills.Layout):
    _apm_install(where, "one")
    apm = _Apm()
    apm_skills.remove_all(apm, replace_edited=False)
    assert where.manifest.read_text() == apm_skills.manifest_text([])
    assert len(apm.commands) == 1
