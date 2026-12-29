"""Which version a package is installed at: what this machine asks for, and what it got.

Three things decide it, the first that has an answer:

1. overrides.toml, where one machine asks for a version, or for `latest`, the newest release at the
   moment of the install: `asked()`. It also moves a package that is there already.
2. setup.lock (lock.py), the exact version everybody gets: `locked()`. It decides what a *missing*
   package is installed at and moves nothing by itself; `inv sync` does that.
3. Upstream, for what no lock names.

        [packages.repo-tasks]
        version = "latest"

Every installer that can install a chosen version asks here, records what it got with `record()`, and
`inv versions.status` (version_status.py) shows it all side by side.
"""

import json
import re
import shutil
import subprocess
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from invoke import Exit

from . import lock, util

LATEST = util.LATEST
INSTALLED_NAME = "installed-versions.json"
# Its version is Node's on every platform, although on Windows Scoop installs fnm under this name.
NODE = "node"

_RELEASE_TAG = re.compile(r"refs/tags/(v?(\d+)\.(\d+)\.(\d+))$")
_COMMIT = re.compile(r"[0-9a-f]{40}")
_NUMBERS = re.compile(r"[A-Za-z]*(\d+(?:\.\d+)*)")

# What `asking()` put in the place of overrides.toml.
_instead: Mapping[str, str] | None = None


def asked(name: str) -> str | None:
    """The version this machine asks for, or None to leave a package that is there alone."""
    return (util.load_version_overrides() if _instead is None else _instead).get(name)


@contextmanager
def asking(wanted: Mapping[str, str]) -> Generator[None]:
    """Ask for these versions, and for no other, whatever overrides.toml says. This is how `inv sync`
    and `inv upgrade` move the packages they listed through the installers and nothing beside them."""
    global _instead  # noqa: PLW0603 — read by every installer below this call
    before, _instead = _instead, wanted
    try:
        yield
    finally:
        _instead = before


def locked(name: str) -> str | None:
    """What setup.lock says, or None where overrides.toml asks for something itself."""
    return None if asked(name) else lock.version(name)


def chosen(name: str) -> str | None:
    """The exact version to install, or None to look up the newest."""
    wanted = asked(name)
    return lock.version(name) if wanted is None else None if wanted == LATEST else wanted


def target(name: str, newest: Callable[[], str]) -> str | None:
    """The version an override asks for, `latest` already looked up, or None without one."""
    wanted = asked(name)
    return newest() if wanted == LATEST else wanted


def older(version: str, than: str) -> bool | None:
    """Whether `version` comes before `than`, or None where nothing says: a commit, a tag by name."""
    if _COMMIT.fullmatch(version) or _COMMIT.fullmatch(than):
        return None
    left, right = _NUMBERS.match(version), _NUMBERS.match(than)
    if left is None or right is None:
        return None
    a, b = ([int(part) for part in match[1].split(".")] for match in (left, right))
    width = max(len(a), len(b))
    a, b = a + [0] * (width - len(a)), b + [0] * (width - len(b))
    if a == b:
        # Only what follows the numbers differs (a pre-release, a build), which has no common order.
        return False if version.removeprefix("v") == than.removeprefix("v") else None
    return a < b


# ---------------------------------------------------------------------------
# The record
# ---------------------------------------------------------------------------


def _record_path() -> Path:
    return util.PULSE_STATE_DIR / INSTALLED_NAME


def records() -> dict[str, dict[str, str]]:
    path = _record_path()
    return cast(dict[str, dict[str, str]], util.load_json(path)) if path.is_file() else {}


def recorded(name: str) -> str | None:
    return records().get(name, {}).get("version")


def record(name: str, version: str) -> None:
    """Note that `name` is now at `version` here. Called after an install succeeded."""
    if util.DRY_RUN:
        return
    entry = {"version": version, "asked": asked(name) or "", "at": datetime.now(UTC).isoformat(timespec="seconds")}
    path = _record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({**records(), name: entry}, indent=2, sort_keys=True) + "\n"
    _ = path.write_text(text, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------
# Upstream
# ---------------------------------------------------------------------------


def newest_of(refs: str) -> str | None:
    """The highest `vX.Y.Z` in `git ls-remote --tags` output. Anything else, a branch-like tag or a
    pre-release, is not a release."""
    found = [match for line in refs.splitlines() if (match := _RELEASE_TAG.search(line.strip()))]
    if not found:
        return None
    return max(found, key=lambda m: (int(m[2]), int(m[3]), int(m[4])))[1]


def newest_tag(repo: str) -> str:
    """The newest release tag of a git repository, asked of the host."""
    result = subprocess.run(["git", "ls-remote", "--tags", "--refs", repo], capture_output=True, text=True, check=False)
    tag = newest_of(result.stdout) if result.returncode == 0 else None
    if tag is None:
        raise Exit(f"[versions] no release tag to take as `latest` from {repo}: {result.stderr.strip() or 'none'}")
    return tag


# ---------------------------------------------------------------------------
# uv tools
# ---------------------------------------------------------------------------


def git_source(package: str) -> tuple[str, str | None] | None:
    """(address, ref) of `name @ git+https://host/a/b@ref`, or None for a package from an index."""
    _, git, source = package.partition(" @ git+")
    if not git:
        return None
    repo, at, ref = source.rpartition("@")
    return (repo, ref) if at and "/" not in ref else (source, None)


def uv_requirement(name: str, package: str, have: str | None = None) -> str:
    """The requirement to hand `uv tool install`: an override's, setup.toml's own exact one, the
    lock's, or setup.toml's as it stands.

    A package installed from git takes a version as a ref, and `latest` is its newest release tag,
    never its default branch. `have` is what is installed: without an override it is never replaced
    by something older."""
    wanted = asked(name)
    dist, source = util.distribution(package), git_source(package)
    if wanted is None:
        held = lock.version(name)
        if held is None or "==" in package:
            return package
        wanted = have if have and source is None and older(held, than=have) else held
    if source:
        return f"{dist} @ git+{source[0]}@{newest_tag(source[0]) if wanted == LATEST else wanted}"
    return dist if wanted == LATEST else f"{dist}=={wanted}"


def _uv_tool_list(*args: str) -> str:
    if shutil.which("uv") is None:
        return ""
    command = ["uv", "--color", "never", "tool", "list", *args]
    return subprocess.run(command, capture_output=True, text=True, check=False).stdout


def uv_tools() -> dict[str, str]:
    """Distribution name -> version of every uv tool installed here."""
    found = re.findall(r"(?m)^([A-Za-z0-9][A-Za-z0-9._-]*) v(\S+)", _uv_tool_list())
    return dict(cast(list[tuple[str, str]], found))


def uv_commits() -> dict[str, str]:
    """Distribution name -> commit, for each uv tool that was installed from git.

    Read from the record each install leaves in its environment: `uv tool list` names a commit only for
    a tool that was asked for by one, not for one installed from a branch."""
    if shutil.which("uv") is None:
        return {}
    command = ["uv", "--color", "never", "tool", "dir"]
    root = subprocess.run(command, capture_output=True, text=True, check=False).stdout.strip()
    if not root:
        return {}
    return {dist: commit for dist in uv_tools() if (commit := _installed_commit(Path(root) / dist, dist))}


def _installed_commit(environment: Path, dist: str) -> str | None:
    """The commit `dist` was installed at, from its direct_url.json, or None if not from git."""
    module = re.sub(r"[-.]+", "_", dist)
    for site in ("lib/python*/site-packages", "Lib/site-packages"):
        for record in environment.glob(f"{site}/{module}-*.dist-info/direct_url.json"):
            data = cast(dict[str, dict[str, str]], util.load_json(record))
            return data.get("vcs_info", {}).get("commit_id")
    return None
