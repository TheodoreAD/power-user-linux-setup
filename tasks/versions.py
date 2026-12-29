"""Which version a package is installed at: what this machine asks for, and what it got.

setup.toml ships the versions everybody gets. One machine asks for another in overrides.toml:

    [packages.repo-tasks]
    version = "latest"

`latest` is the newest release at the moment of the install; anything else is used as written. Every
installer that can install a chosen version asks `target()` or `uv_requirement()` here, records what
it got with `record()`, and `inv versions.status` (version_status.py) shows the two side by side. Without an override
nothing about an install changes.
"""

import json
import re
import shutil
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from invoke import Exit

from . import util

LATEST = util.LATEST
INSTALLED_NAME = "installed-versions.json"
# Its version is Node's on every platform, although on Windows Scoop installs fnm under this name.
NODE = "node"

_RELEASE_TAG = re.compile(r"refs/tags/(v?(\d+)\.(\d+)\.(\d+))$")
_DISTRIBUTION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")


def asked(name: str) -> str | None:
    """The version this machine asks for, or None to take what setup.toml says."""
    return util.load_version_overrides().get(name)


def target(name: str, newest: Callable[[], str]) -> str | None:
    """The version to install, `latest` already looked up, or None without an override."""
    wanted = asked(name)
    return newest() if wanted == LATEST else wanted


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


def distribution(requirement: str) -> str:
    """`apm-cli` of `apm-cli==1.0.2`, `repo-tasks` of `repo-tasks @ git+https://…`."""
    match = _DISTRIBUTION.match(requirement)
    if match is None:
        raise Exit(f"[versions] no distribution name in {requirement!r}")
    return match[0]


def uv_requirement(name: str, package: str) -> str:
    """The requirement to hand `uv tool install`: setup.toml's, or the one an override makes of it.

    A package installed from git takes the override as a ref, and `latest` is its newest release tag,
    never its default branch."""
    wanted = asked(name)
    if wanted is None:
        return package
    dist = distribution(package)
    _, git, source = package.partition(" @ git+")
    if git:
        repo, at, ref = source.rpartition("@")
        url = repo if at and "/" not in ref else source
        return f"{dist} @ git+{url}@{newest_tag(url) if wanted == LATEST else wanted}"
    return dist if wanted == LATEST else f"{dist}=={wanted}"


def uv_tools() -> dict[str, str]:
    """Distribution name -> version of every uv tool installed here."""
    if shutil.which("uv") is None:
        return {}
    result = subprocess.run(["uv", "--color", "never", "tool", "list"], capture_output=True, text=True, check=False)
    found = re.findall(r"(?m)^([A-Za-z0-9][A-Za-z0-9._-]*) v(\S+)", result.stdout)
    return dict(cast(list[tuple[str, str]], found))
