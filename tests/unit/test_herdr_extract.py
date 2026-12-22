"""`scripts/herdr_extract.py`: what moves to the Herdr repository, and the scan that says the result is clean.

The scan is the part that must be able to fail, so each case is a real git repository under `tmp_path`
with a planted detail, and one case plants nothing. The end-to-end `extract` runs `git filter-repo`
over a clone of this whole repository, so it is not run here; it is the same two commands by hand.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any]

from __future__ import annotations

import importlib.util
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "herdr_extract.py"


def _load() -> Any:
    spec = importlib.util.spec_from_file_location("herdr_extract_script", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


extract = _load()

LOGIN = "my-login"
NOREPLY = f"123+{LOGIN}@users.noreply.github.com"


@pytest.fixture(autouse=True)
def known_machine(monkeypatch: pytest.MonkeyPatch) -> None:
    """The scan treats the OS username and computer name as personal; pin them to strings nothing contains."""
    for var, value in (
        ("USERNAME", "zq-os-user"),
        ("USER", "zq-os-user"),
        ("COMPUTERNAME", "zq-host"),
        ("HOSTNAME", "zq-host"),
    ):
        monkeypatch.setenv(var, value)


def _git(repo: Path, *args: str, name: str = LOGIN, email: str = NOREPLY) -> None:
    env = {
        "GIT_AUTHOR_NAME": name,
        "GIT_AUTHOR_EMAIL": email,
        "GIT_COMMITTER_NAME": name,
        "GIT_COMMITTER_EMAIL": email,
    }
    subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, env={**os.environ, **env})


def make_repo(tmp_path: Path, name: str, commits: list[tuple[str, str, str, str]]) -> Path:
    """Commits of (author name, author email, file name, file text), in order, on `main`."""
    repo = tmp_path / name
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    for who, email, filename, text in commits:
        (repo / filename).write_text(text, encoding="utf-8", newline="\n")
        _git(repo, "add", "--", filename)
        _git(repo, "commit", "-q", "-m", f"Add {filename}\n\nBody.", name=who, email=email)
    return repo


def run_scan(repo: Path, source: Path | None = None, names: list[str] | None = None, tmp: Path | None = None) -> int:
    """Scan `repo`, taking what is personal from `source` (itself unless told), never from this repository."""
    argv = ["scan", str(repo), "--source", str(source or repo)]
    if names and tmp:
        listing = tmp / "names.txt"
        listing.write_text("\n".join(names), encoding="utf-8")
        argv += ["--private-names", str(listing)]
    return int(extract.main(argv))


@pytest.mark.parametrize(
    "path",
    [
        "config/herdr-app/mods/session-panel/main.js",
        "tasks/herdr.py",
        "tasks/herdr_preview.py",
        "tasks/creature_font.py",
        "tests/herdr_mods/support/memory-files.js",
        "tests/unit/test_herdr_shared.py",
        "docs/herdr.md",
        "contributing/session-panel.md",
    ],
)
def test_these_paths_move(path: str):
    assert extract.MOVE.match(path)


@pytest.mark.parametrize(
    "path",
    [
        "plans/2026-12-21-herdr-deploy-and-look.md",
        "tasks/ai.py",
        "tests/unit/test_cli.py",
        "docs/wsl.md",
        "setup.toml",
        "scripts/herdr_extract.py",
        "tests/unit/test_herdr_extract.py",  # scaffolding: deleted with the move, so it must not be carried by it
        "tests/unit/test_herdr_replay.py",
    ],
)
def test_these_paths_stay(path: str):
    assert not extract.MOVE.match(path)


def test_the_login_is_read_from_the_noreply_addresses_in_the_history(tmp_path: Path):
    repo = make_repo(tmp_path, "r", [(LOGIN, NOREPLY, "a.txt", "x\n")])
    assert extract.login_of(repo) == LOGIN


def test_a_history_with_no_noreply_address_has_no_login_to_rewrite_to(tmp_path: Path):
    repo = make_repo(tmp_path, "r", [("Someone", "someone@example.invalid", "a.txt", "x\n")])
    with pytest.raises(extract.ExtractError, match="noreply"):
        extract.login_of(repo)


def test_a_clean_history_passes_the_scan(tmp_path: Path):
    repo = make_repo(tmp_path, "clean", [(LOGIN, NOREPLY, "a.txt", "nothing personal\n")])
    assert run_scan(repo) == 0


def test_a_personal_name_in_the_authors_fails_the_scan(tmp_path: Path):
    source = make_repo(tmp_path, "source", [("Jane Roe", NOREPLY, "a.txt", "x\n")])
    assert run_scan(source, source) == 1


def test_a_personal_email_in_the_authors_fails_the_scan_by_the_address_and_its_local_part(tmp_path: Path):
    source = make_repo(
        tmp_path,
        "source",
        [(LOGIN, "janeroe.plan@mail.example", "old.txt", "x\n"), (LOGIN, NOREPLY, "new.txt", "x\n")],
    )
    clean = make_repo(tmp_path, "clean", [(LOGIN, NOREPLY, "a.txt", "x\n")])
    leaked = make_repo(tmp_path, "leaked", [(LOGIN, NOREPLY, "a.txt", "write to janeroe.plan about it\n")])
    assert run_scan(clean, source) == 0
    assert run_scan(leaked, source) == 1, "the bare local part is enough to identify a person"


def test_a_private_name_in_a_file_a_message_or_a_diff_fails_the_scan(tmp_path: Path):
    clean = make_repo(tmp_path, "clean", [(LOGIN, NOREPLY, "a.txt", "fine\n")])
    leaked = make_repo(tmp_path, "leaked", [(LOGIN, NOREPLY, "a.txt", "see the sibling repo zorbulon for this\n")])
    assert run_scan(clean, names=["zorbulon"], tmp=tmp_path) == 0
    assert run_scan(leaked, names=["zorbulon"], tmp=tmp_path) == 1


def test_a_name_removed_before_the_tip_is_still_found_in_history(tmp_path: Path):
    repo = make_repo(
        tmp_path, "r", [(LOGIN, NOREPLY, "a.txt", "mentions zorbulon\n"), (LOGIN, NOREPLY, "a.txt", "clean now\n")]
    )
    assert run_scan(repo, names=["zorbulon"], tmp=tmp_path) == 1, "a clone holds every commit, not only the tip"


def test_a_bot_identity_does_not_turn_github_or_noreply_into_a_personal_pattern(tmp_path: Path):
    source = make_repo(
        tmp_path,
        "source",
        [
            (LOGIN, NOREPLY, "a.txt", "x\n"),
            ("GitHub", "noreply@github.com", "b.txt", "x\n"),
            ("Claude", "noreply@anthropic.example", "c.txt", "x\n"),
        ],
    )
    clean = make_repo(
        tmp_path,
        "clean",
        [(LOGIN, NOREPLY, "a.txt", "see https://github.com/x\n\nCo-Authored-By: Claude <noreply@anthropic.example>\n")],
    )
    assert run_scan(clean, source) == 0


def test_the_login_alone_is_allowed_because_it_is_public_in_urls(tmp_path: Path):
    repo = make_repo(tmp_path, "r", [(LOGIN, NOREPLY, "a.txt", f"https://github.com/{LOGIN}/thing\n")])
    assert run_scan(repo) == 0


@pytest.mark.parametrize(
    ("text", "hit"),
    [
        (r"C:\Users\realperson\projects", True),
        (r"C:\\Users\\realperson", True),
        ("/home/realperson/.config", True),
        ("/Users/realperson/Library", True),
        (r"C:\Users\someone\x", False),
        ("/home/tester/.config", False),
        ("/home/dev/app", False),
        ("/Users/me/x", False),
    ],
)
def test_a_real_users_home_path_is_found_and_a_fixture_is_not(text: str, hit: bool):
    assert bool(extract.HOME_PATH.search(text)) is hit


def test_a_private_name_is_rewritten_but_a_longer_hyphenated_name_is_left():
    rules = extract.replacement_rules(["zorbulon"]).strip()
    pattern, replacement = rules.removeprefix("regex:").split("==>")
    assert re.sub(pattern, replacement, "see Zorbulon here") == "see a private sibling repo here"
    assert re.sub(pattern, replacement, "the zorbulon-brain skill") == "the zorbulon-brain skill"


def _rewritten(message: bytes) -> bytes:
    """What `git filter-repo --message-callback` would return for a message, by running its own source."""
    body = "\n".join("    " + line for line in extract.MESSAGE_CALLBACK.splitlines())
    namespace: dict[str, Any] = {}
    exec(f"def callback(message):\n{body}", namespace)
    return namespace["callback"](message)


def test_a_plan_trailer_is_removed_and_the_rest_of_the_trailers_stay():
    message = (
        b"Subject\n\nBody.\n\nPlan: plans/2026-12-20-x.md\n"
        b"Verified: pytest\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\n"
    )
    assert _rewritten(message) == (
        b"Subject\n\nBody.\n\nVerified: pytest\nCo-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\n"
    )


def test_a_plan_named_in_prose_becomes_a_description_of_where_it_was():
    message = b"Subject\n\nSee plans/2026-12-21-herdr-no-shell-leftovers.md for what is left.\n"
    assert b"plans/" not in _rewritten(message)
    assert b"a plan of the repository this was extracted from" in _rewritten(message)


def test_a_message_with_no_plan_in_it_is_returned_unchanged():
    message = b"Subject\n\nBody with plans in the plural and a path like docs/plans.md only.\n"
    assert _rewritten(message) == message


def test_without_git_filter_repo_or_uvx_the_extraction_says_what_to_install(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(extract.shutil, "which", lambda _name: None)
    with pytest.raises(extract.ExtractError, match="git-filter-repo"):
        extract.filter_repo_command()


def test_the_tags_of_the_source_are_dropped_from_the_extraction(tmp_path: Path):
    repo = make_repo(tmp_path, "r", [(LOGIN, NOREPLY, "a.txt", "a\n")])
    _git(repo, "tag", "v2026.12.14")
    _git(repo, "tag", "v2026.12.07")

    assert extract.drop_tags(repo) == 2
    listed = subprocess.run(["git", "-C", str(repo), "tag", "--list"], check=True, capture_output=True, text=True)
    assert listed.stdout == ""
    assert extract.drop_tags(repo) == 0


def test_extract_refuses_a_destination_that_exists(tmp_path: Path):
    existing = tmp_path / "there"
    existing.mkdir()
    assert extract.main(["extract", str(existing)]) == 2, "it never filters in place and never deletes"
