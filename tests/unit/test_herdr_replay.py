"""`scripts/herdr_replay.py`: the git half of the replay, offline, against real repositories under `tmp_path`.

What cannot be tried here is the publishing half (pr-scribe and GitHub): it was rehearsed on two throwaway
repositories and is the same calls by hand. The part that must be able to fail is the tree: a bundle with a
merged feature branch is forced to the original's tree, and that must not delete the seed files, which the
first version did while its own check agreed.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any]

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "herdr_replay.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("herdr_replay_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


replay = _load()

SIGNER = "Co-Authored-By: Test Model 1.0 <noreply@example.invalid>"


@pytest.fixture(autouse=True)
def git_identity(monkeypatch: pytest.MonkeyPatch) -> None:
    """A fixed identity and no global git config, so nothing reads or writes the real home."""
    for key, value in (("NAME", "my-login"), ("EMAIL", "1+my-login@users.noreply.github.com")):
        monkeypatch.setenv(f"GIT_AUTHOR_{key}", value)
        monkeypatch.setenv(f"GIT_COMMITTER_{key}", value)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", os.devnull)


def _git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=True)
    return done.stdout.strip()


def _commit(repo: Path, name: str, text: str, message: str) -> str:
    (repo / name).write_text(text, encoding="utf-8", newline="\n")
    _git(repo, "add", "--", name)
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _repo(path: Path) -> Path:
    path.mkdir()
    _git(path, "init", "-q", "-b", "master")
    return path


def _destination(tmp_path: Path, extract: Path) -> Path:
    """A clone of an empty bare origin, with the seed commit on main and develop cut from it, as `--setup` does."""
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(origin)], check=True)
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", str(origin), str(clone)], check=True, capture_output=True)
    replay.make_seed(clone, "main", "develop", SIGNER, None)
    replay.fetch_extract(clone, extract)
    return clone


def test_the_extractions_tags_are_not_brought_into_the_clone(tmp_path: Path) -> None:
    extract = _repo(tmp_path / "extract")
    _commit(extract, "a.txt", "a\n", "first")
    _git(extract, "tag", "v2026.12.14")  # a promotion tag of the repository the extraction came from
    clone = _destination(tmp_path, extract)

    assert _git(clone, "tag", "--list") == ""
    assert _git(clone, "rev-parse", "--verify", replay.EXTRACT_REF)  # the history itself did arrive


def _table(rows: list[tuple[int, str, str]]) -> str:
    head = (
        "| **#** | **Dates** | **Commits** | **Title** | **Where the lines are** | **First commit** |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
    )
    return (
        head
        + "\n".join(f"| {n} | 2026-12-01 | 3 | {title} | docs 90% | `{first}` |" for n, title, first in rows)
        + "\n"
    )


def test_the_table_is_read_into_bundles_in_order() -> None:
    bundles = replay.read_bundles(
        "intro\n\n" + _table([(1, "First", "abc1234"), (2, "Second", "def5678")]) + "\nafter\n"
    )
    assert [(b.number, b.title, b.first) for b in bundles] == [(1, "First", "abc1234"), (2, "Second", "def5678")]


def test_a_table_that_is_missing_or_out_of_order_is_refused() -> None:
    with pytest.raises(replay.ReplayError):
        replay.read_bundles("no table here")
    with pytest.raises(replay.ReplayError):
        replay.read_bundles(_table([(2, "Second", "abc1234"), (1, "First", "def5678")]))


def test_a_title_over_the_limit_is_named_before_anything_is_opened() -> None:
    bundles = replay.read_bundles(_table([(1, "x" * 72, "abc1234"), (2, "y" * 73, "def5678")]))
    assert replay.title_problems(bundles) == ["bundle 2: the title is 73 characters; keep it to 72"]


def test_the_history_is_cut_at_the_first_commits_and_merges_are_not_replayed(tmp_path: Path) -> None:
    extract = _repo(tmp_path / "extract")
    root = _commit(extract, "a.txt", "a\n", "root")
    _git(extract, "checkout", "-q", "-b", "side")
    side = _commit(extract, "s.txt", "s\n", "side")
    _git(extract, "checkout", "-q", "master")
    main = _commit(extract, "m.txt", "m\n", "main")
    _git(extract, "merge", "-q", "--no-ff", "-m", "merge", "side")
    after = _commit(extract, "z.txt", "z\n", "after")
    bundles = replay.read_bundles(_table([(1, "One", root[:7]), (2, "Two", after[:7])]))
    cuts = replay.stretches(extract, bundles)
    assert sorted(cuts[0].commits) == sorted([root, side, main])
    assert cuts[0].end == _git(extract, "rev-parse", f"{after}^")  # the merge ends bundle 1 and is not replayed
    assert cuts[1].commits == [after]
    assert cuts[1].end == after


def test_a_first_commit_that_matches_nothing_is_refused(tmp_path: Path) -> None:
    extract = _repo(tmp_path / "extract")
    _commit(extract, "a.txt", "a\n", "root")
    with pytest.raises(replay.ReplayError, match="matches 0 commits"):
        replay.stretches(extract, replay.read_bundles(_table([(1, "One", "deadbee")])))


def test_a_linear_stretch_is_picked_in_order_and_keeps_the_seed(tmp_path: Path) -> None:
    extract = _repo(tmp_path / "extract")
    first = _commit(extract, "a.txt", "a\n", "one")
    _commit(extract, "b.txt", "b\n", "two")
    clone = _destination(tmp_path, extract)
    cuts = replay.stretches(extract, replay.read_bundles(_table([(1, "One", first[:7])])))
    forced = replay.apply_stretch(clone, extract, cuts[0], "replay/01-one", "develop", "main", SIGNER)
    assert forced is False
    assert sorted(_git(clone, "ls-tree", "-r", "--name-only", "HEAD").splitlines()) == sorted(
        [".gitattributes", ".gitignore", "LICENSE", "README.md", "a.txt", "b.txt"]
    )
    assert _git(clone, "log", "--format=%s", "origin/develop..HEAD").splitlines() == ["two", "one"]


def test_a_merged_feature_branch_is_forced_to_the_original_tree_and_keeps_the_seed(tmp_path: Path) -> None:
    extract = _repo(tmp_path / "extract")
    root = _commit(extract, "a.txt", "a\n", "root")
    _git(extract, "checkout", "-q", "-b", "feat")
    _commit(extract, "f.txt", "feature\n", "feature adds f")
    _git(extract, "checkout", "-q", "master")
    _commit(extract, "f.txt", "main\n", "main adds f")
    _git(extract, "merge", "-q", "--no-ff", "-X", "ours", "-m", "merge", "feat")
    (extract / "f.txt").write_text("merged\n", encoding="utf-8", newline="\n")
    _git(extract, "commit", "-q", "-a", "--amend", "--no-edit")
    clone = _destination(tmp_path, extract)
    cuts = replay.stretches(extract, replay.read_bundles(_table([(1, "One", root[:7])])))
    forced = replay.apply_stretch(clone, extract, cuts[0], "replay/01-one", "develop", "main", SIGNER)
    assert forced is True
    assert (clone / "f.txt").read_text(encoding="utf-8") == "merged\n"
    for seed in ("LICENSE", "README.md", ".gitattributes", ".gitignore"):
        assert (clone / seed).exists(), f"{seed} was deleted by the forced tree"
    want = _git(extract, "rev-parse", f"{cuts[0].end}^{{tree}}")
    assert replay.off_target(clone, "HEAD", want, "main") == []
    messages = _git(clone, "log", "--format=%s", "origin/develop..HEAD").splitlines()
    assert "feature adds f" in messages  # every commit's message survives
    assert "main adds f" in messages


def test_the_tree_check_ignores_the_seed_files_and_nothing_else(tmp_path: Path) -> None:
    extract = _repo(tmp_path / "extract")
    root = _commit(extract, "a.txt", "a\n", "root")
    clone = _destination(tmp_path, extract)
    want = _git(extract, "rev-parse", f"{root}^{{tree}}")
    _git(clone, "checkout", "-q", "-b", "work", "develop")
    (clone / "a.txt").write_text("a\n", encoding="utf-8", newline="\n")
    _git(clone, "add", "--", "a.txt")
    _git(clone, "commit", "-q", "-m", "a")
    assert replay.off_target(clone, "HEAD", want, "main") == []  # only the seed files are extra
    (clone / "a.txt").write_text("changed\n", encoding="utf-8", newline="\n")
    _git(clone, "commit", "-q", "-a", "-m", "drift")
    assert replay.off_target(clone, "HEAD", want, "main") == ["M a.txt"]
    _git(clone, "rm", "-q", "LICENSE")
    _git(clone, "commit", "-q", "-m", "lose a seed file")
    # a seed file lost from both sides leaves no diff at all, which is how the first forced tree went unnoticed
    assert replay.off_target(clone, "HEAD", want, "main") == ["M a.txt", "seed LICENSE"]


SKELETON = """<!-- prs:section summary -->
## Summary

<TODO: what changed and why, named the way a reader would search for it>
<!-- /prs:section summary -->

<!-- prs:section breaking -->
## Breaking changes

Semver impact: **minor**

- `abc123` renamed thing
<!-- /prs:section breaking -->

<!-- prs:section trailers -->
## Trailers

```text
Plan: plans/2026-11-28-gone.md
Co-Authored-By: Claude <noreply@anthropic.com>
Rejected: an approach (a reason)
```
<!-- /prs:section trailers -->

- <TODO: what a reviewer can skip, with the command that regenerates it>
- <TODO: command — result>
"""


def test_a_description_is_completed_for_replayed_history(tmp_path: Path) -> None:
    text = replay.fill(SKELETON, tmp_path, "develop", "A title", SIGNER)
    assert "Plan:" not in text  # plans stay in the old repository
    assert "Co-Authored-By: Claude <" not in text  # a name with no version is refused by the check
    assert SIGNER in text
    assert "Rejected: an approach (a reason)" in text
    assert "None. Replayed history" in text
    assert "`abc123` replayed history" in text
    assert "<TODO" not in text.replace("- <TODO: command — result>", "")  # nothing else is left open
    assert "A title." in text  # with no written summary the title stands in


def test_a_written_summary_replaces_the_placeholder_and_the_old_default_is_the_title(tmp_path: Path) -> None:
    written = replay.fill(SKELETON, tmp_path, "develop", "A title", SIGNER, "A paragraph a reviewer reads.")
    assert "A paragraph a reviewer reads." in written
    assert "A paragraph a reviewer reads." not in replay.fill(SKELETON, tmp_path, "develop", "A title", SIGNER)
    assert "A title." in replay.fill(SKELETON, tmp_path, "develop", "A title", SIGNER)


def test_every_bundle_has_a_summary_under_the_reviewable_length() -> None:
    """The summaries are the part of a description that a person reads: each must stay short enough that the
    description, with its list of replayed commits, is still about 300 words."""
    summaries = replay.load_summaries(
        Path(__file__).resolve().parent.parent.parent / "scripts" / "herdr_bundle_summaries.json"
    )
    assert sorted(summaries) == list(range(1, 34))
    assert max(len(text.split()) for text in summaries.values()) <= 90


def test_the_replayed_commits_are_listed_with_their_dates(tmp_path: Path) -> None:
    repo = _repo(tmp_path / "x")
    first = _commit(repo, "a.txt", "1", "the first change\n\na body that is not carried")
    stretch = replay.Stretch(replay.Bundle(1, "t", first[:7]), [first], first)
    listed = replay.replayed_lines(repo, stretch)
    assert listed.splitlines()[0].startswith("Commits replayed")
    assert listed.endswith("the first change")
    assert "a body that is not carried" not in listed


def test_the_real_seed_files_are_all_there_and_make_a_seed_commit_with_a_nested_folder(tmp_path: Path) -> None:
    seed = Path(__file__).resolve().parent.parent.parent / "scripts" / "herdr_seed"
    names = sorted(p.relative_to(seed).as_posix() for p in seed.rglob("*") if p.is_file())
    assert names == [
        ".gitattributes",
        ".gitignore",
        "LICENSE",
        "LICENSES/Apache-2.0.txt",
        "README.md",
        "SECURITY.md",
        "THIRD-PARTY-NOTICES.md",
    ]
    extract = _repo(tmp_path / "extract")
    clone = _repo(tmp_path / "clone")
    _git(clone, "remote", "add", "origin", str(tmp_path / "origin.git"))
    _git(tmp_path, "init", "-q", "--bare", "-b", "main", str(tmp_path / "origin.git"))
    replay.make_seed(clone, "main", "develop", SIGNER, seed)
    listed = _git(clone, "ls-tree", "-r", "--name-only", "origin/main").split()
    assert "LICENSES/Apache-2.0.txt" in listed
    assert "THIRD-PARTY-NOTICES.md" in listed
    assert extract.exists()


class _Done:
    def __init__(self, returncode: int = 0, stdout: str = "", stderr: str = "") -> None:
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def _publish_with(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, merges: list[_Done]) -> tuple[int, int]:
    """Run `publish` with pr-scribe replaced by a recorder; returns the pull request number and merge attempts."""
    attempts = {"merge": 0}

    def fake(cwd: Path, *args: str, check: bool = True) -> _Done:
        if args[0] == "describe":
            Path(args[args.index("--out") + 1]).write_text(SKELETON, encoding="utf-8")
        if args[0] == "open":
            return _Done(stdout="https://github.com/x/y/pull/7\n")
        if args[0] == "merge":
            attempts["merge"] += 1
            return merges.pop(0)
        return _Done()

    monkeypatch.setattr(replay, "scribe", fake)
    monkeypatch.setattr(replay, "MERGE_RETRY_SECONDS", 0)
    stretch = replay.Stretch(replay.Bundle(1, "A title", "abc1234"), [], "abc1234")
    number = replay.publish(tmp_path, stretch, "develop", SIGNER, tmp_path, "A summary a reviewer reads.")
    return number, attempts["merge"]


def test_a_merge_that_fails_on_a_pull_ref_not_there_yet_is_retried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    not_yet = _Done(
        1, stderr="pr_scribe: `git fetch origin pull/7/head` failed (128): fatal: couldn't find remote ref pull/7/head"
    )
    assert _publish_with(monkeypatch, tmp_path, [not_yet, not_yet, _Done()]) == (7, 3)


def test_a_merge_that_fails_for_any_other_reason_is_not_retried(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    with pytest.raises(replay.ReplayError, match="did not merge"):
        _publish_with(monkeypatch, tmp_path, [_Done(2, stdout="checks failed on abc: check")])


def test_a_versioned_co_author_is_kept_and_not_signed_over(tmp_path: Path) -> None:
    kept = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
    text = replay.fill(
        SKELETON.replace("Co-Authored-By: Claude <noreply@anthropic.com>", kept), tmp_path, "develop", "A title", SIGNER
    )
    assert kept in text
    assert SIGNER not in text
