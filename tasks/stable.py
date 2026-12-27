"""What CI runs to move the tag `stable` to a released version.

`python3 tasks/stable.py v1.2.0` runs in `.github/workflows/devcontainer.yml` after its three gates
passed on that tag. It is not an `inv` task, on purpose: nobody moves `stable` by hand
(contributing/install-entry-points.md).

Standard library only, and it imports nothing from this repo: it runs on the runner's own Python 3.12,
where nothing is installed.
"""

import argparse
import re
import subprocess
import sys
import tomllib
from typing import cast

RELEASED_BRANCH = "origin/master"
STABLE = "refs/tags/stable"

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


def main() -> None:
    parser = argparse.ArgumentParser(description="Move the tag `stable` to a released version. For CI.")
    _ = parser.add_argument("tag", help="the version tag, such as v1.2.0")
    tag = cast(str, parser.parse_args().tag)
    try:
        print(publish(tag))
    except subprocess.CalledProcessError as err:
        sys.exit(f"{' '.join(cast('list[str]', err.cmd))} failed:\n{cast(str, err.stderr)}")


if __name__ == "__main__":
    main()
