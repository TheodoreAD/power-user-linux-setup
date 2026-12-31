"""What this repo itself installed on this machine: the only things `inv sync` may remove.

One receipt per *thing* rather than per setup.toml section (`apt:ripgrep`, `uv:keyring`, `tool:go`),
so that a section whose `packages` list got shorter, or that changed its method, leaves a receipt no
section names any more. An installer writes one only for a thing that was absent before it ran. What
was there already may be somebody's own, so it never gets one, except by `inv sync --adopt`.

A receipt also says how to recognise the thing: the digest of a file, the file names of a folder.
tasks/sync.py compares them before it deletes anything.
"""

import hashlib
import json
import shutil
import subprocess
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import TypedDict, cast

from . import util

_FORMAT = 1
CLONE = "clone"


class Receipt(TypedDict):
    package: str  # the [packages.*] section it was installed for
    # Path -> how to recognise it (mark()), or for a .deb the dpkg package's name -> "".
    holds: dict[str, str]
    at: str


Receipts = dict[str, Receipt]


def load() -> Receipts:
    if not util.RECEIPTS_PATH.is_file():
        return {}
    data = cast(dict[str, object], util.load_json(util.RECEIPTS_PATH))
    # Of a later version's format nothing is known, and nothing known is nothing removed.
    return cast(Receipts, data.get("receipts", {})) if data.get("format") == _FORMAT else {}


def _write(receipts: Receipts) -> None:
    util.RECEIPTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps({"format": _FORMAT, "receipts": receipts}, indent=2, sort_keys=True) + "\n"
    _ = util.RECEIPTS_PATH.write_text(text, encoding="utf-8", newline="\n")


def forget(thing: str) -> None:
    receipts = load()
    if receipts.pop(thing, None) is not None:
        _write(receipts)


# ---------------------------------------------------------------------------
# From a section to its things
# ---------------------------------------------------------------------------


def things(name: str, cfg: util.PackageConfig) -> list[str]:
    """The id of everything a section installs that a receipt can speak for."""
    method, package = cfg.get("method"), cfg.get("package", "")
    if method in (util.PackageMethod.APT, util.PackageMethod.APT_REPO):
        return [f"apt:{p}" for p in util.apt_packages(name, cfg)]
    if method in (util.PackageMethod.DEB_GITHUB, util.PackageMethod.DEB_URL):
        return [f"deb:{name}"]
    if method == util.PackageMethod.UV_TOOL:
        return [] if cfg.get("editable") else [f"uv:{util.distribution(package)}"]
    if method == util.PackageMethod.SCOOP:
        return [f"scoop:{Path(package).stem if package.endswith('.json') else package.partition('/')[2]}"]
    if method in (util.PackageMethod.ARCHIVE, util.PackageMethod.BINARY, util.PackageMethod.GIT_CLONE):
        return [f"tool:{name}"]
    if method in (util.PackageMethod.SCRIPT, util.PackageMethod.INSTALLER):
        return [f"vendor:{name}"]
    if method == util.PackageMethod.NVM:
        return [f"npm:{p}" for p in cfg.get("global_packages", [])]
    return []


def paths(name: str, cfg: util.PackageConfig) -> list[Path]:
    """Every path a downloaded tool puts on the machine."""
    method, bin_dir = cfg.get("method"), Path.home() / ".local" / "bin"
    if method == util.PackageMethod.BINARY:
        return [bin_dir / cfg.get("check_cmd", name)]
    if method == util.PackageMethod.GIT_CLONE:
        return [Path(cfg.get("dest", "")).expanduser()]
    if method != util.PackageMethod.ARCHIVE:
        return []
    if bin_pick := cfg.get("bin_pick"):
        return [bin_dir / bin_pick]
    links = [bin_dir / link["dst"] for link in cfg.get("symlinks", [])]
    return [*links, Path(cfg.get("install_dir", "")).expanduser()]


def exists(path: Path) -> bool:
    return path.exists() or path.is_symlink()


def mark(path: Path) -> str:
    """How to recognise what is at `path` now. A folder is known by its file names, not by their
    content: enough to notice a file somebody added, and cheap for a folder with thousands."""
    if path.is_symlink():
        return f"link {path.readlink().as_posix()}"
    if (path / ".git").exists():
        return CLONE
    if path.is_dir():
        names = "\n".join(sorted(p.relative_to(path).as_posix() for p in path.rglob("*") if not p.is_dir()))
        return f"tree {hashlib.sha256(names.encode()).hexdigest()}"
    with path.open("rb") as file:
        return f"file {hashlib.file_digest(file, 'sha256').hexdigest()}"


def _dpkg_owner(name: str, cfg: util.PackageConfig) -> str | None:
    """The dpkg package that owns this section's command. A .deb's own name is nowhere in setup.toml."""
    command = shutil.which(cfg.get("check_cmd", name))
    if command is None:
        return None
    for path in (command, str(Path(command).resolve())):
        said = subprocess.run(["dpkg-query", "-S", path], capture_output=True, text=True, check=False)
        owner = said.stdout.partition(":")[0].strip()
        if said.returncode == 0 and owner and "," not in owner and " " not in owner:
            return owner
    return None


def _holds(name: str, cfg: util.PackageConfig, thing: str) -> dict[str, str] | None:
    """What to write down for `thing`, or None where it can't be recognised later."""
    kind = thing.partition(":")[0]
    if kind == "deb":
        owner = _dpkg_owner(name, cfg)
        return {owner: ""} if owner else None
    if kind == "tool":
        found = [path for path in paths(name, cfg) if exists(path)]
        return {path.as_posix(): mark(path) for path in found} or None
    return {}


# ---------------------------------------------------------------------------
# Writing them
# ---------------------------------------------------------------------------


def take(name: str, cfg: util.PackageConfig, only: Iterable[str] | None = None) -> list[str]:
    """Write a receipt for each thing of this section, or for `only` those, and return their ids. For
    an installer to call on what was absent before it ran and is there now."""
    if util.DRY_RUN:
        return []
    now = datetime.now(UTC).isoformat(timespec="seconds")
    new: Receipts = {}
    for thing in things(name, cfg) if only is None else only:
        holds = _holds(name, cfg, thing)
        if holds is not None:
            new[thing] = {"package": name, "holds": holds, "at": now}
    if new:
        _write({**load(), **new})
    return list(new)


def refresh(name: str, cfg: util.PackageConfig) -> None:
    """After replacing a thing by another version: bring its receipt up to date, if it has one."""
    if known := [thing for thing in things(name, cfg) if thing in load()]:
        _ = take(name, cfg, known)


def stale(named: dict[str, util.PackageConfig]) -> Receipts:
    """The receipts of what `named`, the sections this machine's config names, no longer holds."""
    wanted = {thing for name, cfg in named.items() for thing in things(name, cfg)}
    return {thing: receipt for thing, receipt in sorted(load().items()) if thing not in wanted}
