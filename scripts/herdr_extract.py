#!/usr/bin/env python3
"""Extract the Herdr code from this repository into its own history, and scan the result.

One-off scaffolding for the move to its own repository (`plans/2026-12-21-herdr-tsukimori-move-as-pull-requests.md`),
deleted with the move. It only ever works on a scratch clone and never writes to this repository.

    herdr_extract.py paths                        # what moves: the tracked paths at the tip
    herdr_extract.py extract DEST [--private-names FILE]
    herdr_extract.py scan REPO [--source SRC] [--private-names FILE]

`extract` clones this repository to DEST (which must not exist), keeps the paths `paths` lists with
`git filter-repo` (the real one, or `uvx git-filter-repo` where it is not installed), rewrites every
author and committer name to the GitHub login, and rewrites each name in `--private-names` (one per
line, in a file outside any repository: a list of private repositories is itself what must not be
published) to "a private sibling repo", in files and in messages.

`scan` counts, over a repository's tip, every commit message, every added line and every author and
committer identity: private names, the personal names and emails the SOURCE repository's own history
carries, the OS username and computer name, and home paths of a real user. It prints counts and never
a matched value, and exits 1 when any count is not zero. The login is the one pattern allowed to hit.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

SOURCE = Path(__file__).resolve().parent.parent

# What moves, by what exists at the tip. `plans/` stays: the new repository has none, and the private
# repository names that the plans carry go with them.
MOVE = re.compile(
    r"^(config/herdr-app/"
    r"|tasks/(herdr[^/]*\.py|creature_font\.py|js\.py)$"
    r"|tests/(herdr_mods|herdr_mods_integration|herdr_panel)/"
    # The tests of this script and of the replay are scaffolding that is deleted with the move, like the scripts.
    r"|tests/unit/(test_herdr(?!_extract|_replay)[^/]*\.py|test_session_panel_ui\.py|test_js\.py)$"
    r"|docs/herdr\.md$"
    r"|contributing/(herdr-keep-cut-add|session-panel)\.md$)"
)
NOREPLY = re.compile(r"^(?:\d+\+)?([A-Za-z0-9-]+)@users\.noreply\.github\.com$")
REPLACEMENT = "a private sibling repo"
HOME_PATH = re.compile(
    r"C:\\{1,2}Users\\{1,2}(?!someone|tester|me\b|test\b|dev\b|user\b|name\b|<)[A-Za-z]"
    r"|/home/(?!dev|me|test|tester|testerx|runner|vscode|user|name|<)[a-z]"
    r"|/Users/(?!me\b|someone|user|name|<)[A-Za-z]"
)


class ExtractError(Exception):
    """What went wrong, said so a person can act on it."""


def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False
    )
    if check and done.returncode:
        raise ExtractError(f"git {' '.join(args[:2])} failed in {repo}: {done.stderr.strip()[:200]}")
    return done.stdout


def paths_at_tip(repo: Path, ref: str = "HEAD") -> list[str]:
    return [p for p in git(repo, "ls-tree", "-r", "--name-only", ref).splitlines() if MOVE.match(p)]


def login_of(repo: Path) -> str:
    """The GitHub login, read from the noreply addresses the repository's own commits already use."""
    seen = Counter(m.group(1) for e in git(repo, "log", "--format=%ae%n%ce").split() if (m := NOREPLY.match(e)))
    if not seen:
        raise ExtractError("no GitHub noreply address in the history, so there is no login to rewrite names to")
    return seen.most_common(1)[0][0]


def read_names(path: Path | None) -> list[str]:
    if path is None:
        return []
    return [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def filter_repo_command() -> list[str]:
    if shutil.which("git-filter-repo"):
        return ["git-filter-repo"]
    if shutil.which("uvx"):
        return ["uvx", "--color", "never", "git-filter-repo"]
    raise ExtractError(
        "git-filter-repo is not installed and neither is uvx (declare it in setup.toml, then install it)"
    )


def replacement_rules(names: list[str]) -> str:
    """A `--replace-text` file. The lookahead leaves a longer hyphenated name that merely starts with a
    private one (a public skill called `<name>-something`) alone."""
    return "".join(f"regex:(?i)\\b{re.escape(n)}\\b(?!-\\w)==>{REPLACEMENT}\n" for n in names)


# The new repository tracks no plan, so a message may not name one: the owner's rule, "the plans we use should not be
# mentioned in the commits unless they are in the repo". A `Plan:` trailer goes, and a `plans/<file>.md` in prose
# becomes a description of where it was. Python source for `git filter-repo --message-callback`.
PLAN_MENTIONS = "a plan of the repository this was extracted from"
MESSAGE_CALLBACK = (
    "import re\n"
    "message = re.sub(rb'(?m)^Plan: [^\\n]*\\n?', b'', message)\n"
    f"message = re.sub(rb'plans/[A-Za-z0-9._-]+\\.md', b'{PLAN_MENTIONS}', message)\n"
    "return message.rstrip(b'\\n') + b'\\n'"
)


def cmd_paths(_args: argparse.Namespace) -> int:
    found = paths_at_tip(SOURCE)
    print("\n".join(found))
    print(f"{len(found)} paths at the tip", file=sys.stderr)
    return 0


def drop_tags(repo: Path) -> int:
    """Delete every tag of a filtered clone and say how many there were. filter-repo keeps the tags of the source, and
    here they are its `vYYYY.MM.DD` promotions: they name nothing in the new repository, and the release tasks read
    the newest one as the latest release (`develop holds 0.1.0.dev0, which is not above v2026.12.14`)."""
    tags = git(repo, "tag", "--list").split()
    for tag in tags:
        git(repo, "tag", "--delete", tag)
    return len(tags)


def cmd_extract(args: argparse.Namespace) -> int:
    dest = Path(args.dest)
    if dest.exists():
        raise ExtractError(f"{dest} exists: pick a new path, this never filters in place and never deletes")
    names = read_names(Path(args.private_names) if args.private_names else None)
    subprocess.run(["git", "clone", "-q", "--no-local", "--no-hardlinks", str(SOURCE), str(dest)], check=True)
    login = login_of(dest)
    keep = dest.parent / f"{dest.name}.paths.txt"
    keep.write_text("\n".join(paths_at_tip(dest)) + "\n", encoding="utf-8")
    command = [
        *filter_repo_command(),
        *("--paths-from-file", str(keep)),
        *("--name-callback", f"return b'{login}'"),
        *("--message-callback", MESSAGE_CALLBACK),
    ]
    if names:
        rules = dest.parent / f"{dest.name}.replace.txt"
        rules.write_text(replacement_rules(names), encoding="utf-8")
        command += ["--replace-text", str(rules), "--replace-message", str(rules)]
    subprocess.run(command, cwd=dest, check=True)
    dropped = drop_tags(dest)
    count = git(dest, "rev-list", "--count", "HEAD").strip()
    print(f"extracted {count} commits to {dest}; dropped {dropped} tag(s); kept path list: {keep}")
    return 0


@dataclass
class Pattern:
    label: str
    regex: re.Pattern[str]
    informational: bool = False


def personal_identities(source: Path, login: str) -> tuple[set[str], set[str]]:
    """The names and emails that identify a person, from (name, email) pairs.

    A bot is not a person: `GitHub <noreply@github.com>` (web merges) and `Claude <noreply@...>` would turn
    "github" and "noreply" into patterns that match every URL and every trailer. A name counts when its
    email is a personal one or the owner's own GitHub noreply address; an email counts when it is not any
    noreply address."""
    people: set[str] = set()
    emails: set[str] = set()
    fields = git(source, "log", "--all", "--format=%an%x1f%ae%x1f%cn%x1f%ce").splitlines()
    for line in fields:
        an, ae, cn, ce = [*line.split("\x1f"), "", "", "", ""][:4]
        for name, email in ((an, ae), (cn, ce)):
            if "noreply" not in email:
                emails.add(email)
            if name and name.lower() != login.lower() and (NOREPLY.match(email) or "noreply" not in email):
                people.add(name)
    emails.discard("")
    return people, emails


def personal_patterns(source: Path, names: list[str]) -> list[Pattern]:
    """What this machine and the source history say is personal. Never printed, only counted."""
    login = login_of(source)
    people, emails = personal_identities(source, login)
    found = [
        ("OS username", [os.environ.get("USERNAME") or os.environ.get("USER") or ""]),
        ("computer name", [os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or ""]),
        ("a name the history carries besides the login", sorted(people)),
        (
            "an email the history carries besides noreply (and its local part)",
            sorted(emails | {e.split("@")[0] for e in emails}),
        ),
        ("a private repository name", names),
    ]
    patterns = [
        Pattern(label, re.compile("|".join(re.escape(v) for v in values if v), re.IGNORECASE))
        for label, values in found
        if any(values)
    ]
    patterns.append(Pattern("a real user's home path", HOME_PATH))
    patterns.append(Pattern("the GitHub login (public in URLs)", re.compile(re.escape(login), re.IGNORECASE), True))
    return patterns


def scan_repo(repo: Path, patterns: list[Pattern]) -> list[tuple[Pattern, int, int, int, int]]:
    """For each pattern: tip files, commit messages, commits whose added lines hit, identity lines."""
    commits = git(repo, "rev-list", "HEAD").split()
    tip = {f: git(repo, "show", f"HEAD:{f}") for f in git(repo, "ls-tree", "-r", "--name-only", "HEAD").splitlines()}
    messages = [git(repo, "log", "-1", "--format=%B", c) for c in commits]
    added = []
    for c in commits:
        diff = git(repo, "show", "-U0", "--format=", "--no-color", c)
        added.append("\n".join(x[1:] for x in diff.splitlines() if x.startswith("+") and not x.startswith("+++")))
    idents = git(repo, "log", "--format=%an%n%ae%n%cn%n%ce").splitlines()
    return [
        (
            p,
            sum(1 for f, text in tip.items() if p.regex.search(text) or p.regex.search(f)),
            sum(1 for m in messages if p.regex.search(m)),
            sum(1 for a in added if p.regex.search(a)),
            sum(1 for i in idents if p.regex.search(i)),
        )
        for p in patterns
    ]


def cmd_scan(args: argparse.Namespace) -> int:
    repo = Path(args.repo)
    source = Path(args.source) if args.source else SOURCE
    rows = scan_repo(
        repo, personal_patterns(source, read_names(Path(args.private_names) if args.private_names else None))
    )
    print(f"{'pattern':68} {'tip files':>9} {'messages':>8} {'diffs':>6} {'idents':>6}")
    for pattern, tip, messages, diffs, idents in rows:
        print(
            f"{pattern.label:68} {tip:9} {messages:8} {diffs:6} {idents:6}"
            + ("  (informational)" if pattern.informational else "")
        )
    hits = sum(sum(r[1:]) for r in rows if not r[0].informational)
    print("clean" if not hits else f"{hits} hit(s): not clean")
    return 1 if hits else 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("paths", help="list the paths that move").set_defaults(run=cmd_paths)
    p = sub.add_parser("extract", help="clone, filter and rewrite into DEST")
    p.add_argument("dest")
    p.add_argument("--private-names", help="a file outside any repository: one private repository name per line")
    p.set_defaults(run=cmd_extract)
    p = sub.add_parser("scan", help="count personal details in a repository")
    p.add_argument("repo")
    p.add_argument("--source", help="the repository whose history says what is personal (default: this one)")
    p.add_argument("--private-names", help="as for extract")
    p.set_defaults(run=cmd_scan)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return int(args.run(args))
    except ExtractError as exc:
        print(f"herdr_extract: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
