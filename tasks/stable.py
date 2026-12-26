"""What CI runs to move the tag `stable`, and to say that a release is overdue.

`python3 tasks/stable.py publish v1.2.0` runs in `.github/workflows/devcontainer.yml` after its three
gates passed on that tag. `python3 tasks/stable.py remind` runs there every Monday. Neither is an
`inv` task, on purpose: nobody moves `stable` by hand (contributing/install-entry-points.md).

Standard library only, and it imports nothing from this repo: it runs on the runner's own Python 3.12,
where nothing is installed.
"""

import argparse
import json
import re
import subprocess
import sys
import tomllib
from datetime import UTC, datetime
from typing import cast

RELEASED_BRANCH = "origin/master"
STABLE = "refs/tags/stable"
OVERDUE_DAYS = 14
ISSUE_TITLE = "A release is due"

# A final version, without the leading zeros the old date tags have. `v2026.10.26` still fits, which is
# why `publish` also compares the version file and refuses to go backwards.
_VERSION_TAG = re.compile(r"v(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")


def _run(*command: str) -> str:
    return subprocess.run(command, check=True, capture_output=True, text=True, encoding="utf-8").stdout.strip()


def _is_ancestor(older: str, newer: str) -> bool:
    return subprocess.run(["git", "merge-base", "--is-ancestor", older, newer], check=False).returncode == 0


def _published() -> str:
    """The commit `stable` names on the host, or "". A local tag that moved is never updated by a plain
    fetch, so only the host can say."""
    return _run("git", "ls-remote", "origin", STABLE).partition("\t")[0]


def publish(tag: str) -> str:
    """Move `stable` to the released commit `tag` names, and say what happened. Exits with a reason when
    that commit is not a release, or when an installed machine could not follow it."""
    if not _VERSION_TAG.fullmatch(tag):
        sys.exit(f"{tag} is not a final version (vX.Y.Z), so `stable` stays where it is")
    released = _run("git", "rev-parse", f"refs/tags/{tag}^{{commit}}")
    project = tomllib.loads(_run("git", "show", f"{released}:pyproject.toml"))
    version = cast("dict[str, str]", project["project"])["version"]
    if f"v{version}" != tag:
        sys.exit(f"{tag} names a commit whose pyproject.toml says {version}, so it is not that release")
    if not _is_ancestor(released, RELEASED_BRANCH):
        sys.exit(f"{tag} is not on {RELEASED_BRANCH}, so it was never released")
    before = _published()
    if before == released:
        return f"stable is already at {tag}"
    # `spowse self.update` pulls --ff-only, so a move sideways or backwards would strand every machine.
    if before and not _is_ancestor(before, released):
        sys.exit(f"stable ({before}) does not lead to {tag} ({released}); refusing to move it backwards or sideways")
    # The lease refuses the push when somebody moved `stable` since it was read above.
    _ = _run("git", "push", f"--force-with-lease={STABLE}:{before}", "origin", f"{released}:{STABLE}")
    return f"stable moved from {before or 'nothing'} to {tag} ({released})"


def overdue(released_on: datetime, now: datetime, waiting: int) -> bool:
    return waiting > 0 and (now - released_on).days >= OVERDUE_DAYS


def _open_reminder() -> str:
    """The number of the open reminder, or ""."""
    listed = _run("gh", "issue", "list", "--state", "open", "--limit", "200", "--json", "number,title")
    issues = cast("list[dict[str, object]]", json.loads(listed))
    return next((str(issue["number"]) for issue in issues if issue["title"] == ISSUE_TITLE), "")


def remind(now: datetime) -> str:
    """Keep one open issue while released machines are far behind. Plans don't count as waiting work:
    nobody installs them."""
    published = _published()
    if not published:
        return "nothing is published yet"
    released_on = datetime.fromisoformat(_run("git", "log", "-1", "--format=%cI", published))
    waiting = int(_run("git", "rev-list", "--count", "--no-merges", f"{published}..HEAD", "--", ".", ":(exclude)plans"))
    state = f"`stable` is from {released_on:%Y-%m-%d}, and {waiting} commits on `develop` are not released"
    if not overdue(released_on, now, waiting):
        return f"no reminder: {state}"
    body = f"{state}.\n\nHow a release runs is in CONTRIBUTING.md. The next release closes this."
    number = _open_reminder()
    if number:
        _ = _run("gh", "issue", "edit", number, "--body", body)
        return f"reminder #{number} is still open: {state}"
    return f"reminder opened: {_run('gh', 'issue', 'create', '--title', ISSUE_TITLE, '--body', body)}"


def close_reminder(tag: str) -> None:
    number = _open_reminder()
    if number:
        _ = _run("gh", "issue", "close", number, "--comment", f"Released as {tag}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Move the tag `stable`, or say that a release is overdue. For CI.")
    commands = parser.add_subparsers(dest="command", required=True)
    _ = commands.add_parser("publish", help="move `stable` to a released tag").add_argument("tag")
    _ = commands.add_parser("remind", help="open an issue when a release is overdue")
    args = parser.parse_args()
    try:
        if args.command == "publish":
            tag = cast(str, args.tag)
            print(publish(tag))
            close_reminder(tag)
        else:
            print(remind(datetime.now(UTC)))
    except subprocess.CalledProcessError as err:
        sys.exit(f"{' '.join(cast('list[str]', err.cmd))} failed:\n{cast(str, err.stderr)}")


if __name__ == "__main__":
    main()
