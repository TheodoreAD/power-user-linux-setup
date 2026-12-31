"""Skills installed by APM (github.com/microsoft/apm), from setup.toml's `skills` lists.

PULSE writes `~/.apm/apm.yml`; APM owns its lock file and every file it installs, one copy in
`~/.agents/skills/` and one in `~/.claude/skills/`. `[packages.apm]` pins the version, and disabling
it (in setup.toml, or for one machine in overrides.toml) is the way back to the `skills` CLI.

Three things APM does not do by itself, which are why this module is more than one command:

- **It does not take over the `skills` CLI's install.** On Linux it exits 0 and owns nothing, so the
  old copies and links are moved into a backup first, and moved back if the install fails.
- **One hand-edited file makes `apm update` fail and roll back every skill.** The lock records a
  SHA-256 per file, so this module finds the edit itself and names the file.
- **`--force` is never passed.** It overwrites edits *and* installs a package APM's hidden-character
  scan blocked. That scan is the only check a skill gets, somebody else's included.

Design and trial: plans/2026-12-20-replace-npx-skills-with-apm.md.
"""

import contextlib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import cast

from invoke import Context, Exit

from . import deploy, ui, util

if sys.platform == "win32":
    import _winapi  # junctions need no Developer Mode, symlinks do

PACKAGE = "apm"
# Neither is optional. APM asks questions when it thinks somebody is there, and Windows calls the
# null device a terminal, so a run with nobody at the keyboard waited for input until killed.
ENV = {"APM_NON_INTERACTIVE": "1"}
TARGETS = ("claude", "agent-skills")


@dataclass(frozen=True)
class Source:
    """One APM dependency: a GitHub repo or a local folder, and the skills wanted from it."""

    where: str
    local: bool
    names: tuple[str, ...] | None  # None: every skill the source publishes


@dataclass(frozen=True)
class Layout:
    """The paths involved, derived from the home directory at the moment of use."""

    home: Path

    @property
    def manifest(self) -> Path:
        return self.home / ".apm" / "apm.yml"

    @property
    def lock(self) -> Path:
        return self.home / ".apm" / "apm.lock.yaml"

    @property
    def cli_lock(self) -> Path:
        """The `skills` CLI's record of what it installed, where the CLI itself looks for it."""
        if state := os.environ.get("XDG_STATE_HOME"):
            return Path(state) / "skills" / ".skill-lock.json"
        return self.home / ".agents" / ".skill-lock.json"

    @property
    def agents(self) -> Path:
        return self.home / ".agents" / "skills"

    @property
    def claude(self) -> Path:
        return self.home / ".claude" / "skills"

    @property
    def backups(self) -> Path:
        return self.home / ".local" / "state" / "power-user-linux-setup" / "skills-backup"

    @property
    def version_stamp(self) -> Path:
        """APM asks api.github.com for a newer release before the first command of a day, and has no
        switch for it. A fresh file here is what stops it. Its own paths, not XDG ones."""
        if sys.platform == "win32":
            return self.home / "AppData" / "Local" / "apm" / "cache" / "last_version_check"
        return self.home / ".cache" / "apm" / "last_version_check"


def layout() -> Layout:
    return Layout(Path.home())


def active() -> bool:
    """Whether APM installs this machine's skills, rather than the `skills` CLI."""
    return PACKAGE in util.enabled_packages()


# ---------------------------------------------------------------------------
# Manifest
# ---------------------------------------------------------------------------


def sources(entries: list[tuple[str, util.SkillEntry]], repo_root: Path) -> list[Source]:
    """One Source per repo or folder, the entries naming the same one merged."""
    merged: dict[tuple[str, bool], set[str] | None] = {}
    for label, entry in entries:
        kind = entry.get("source")
        if "agents" in entry:
            raise Exit(f"[{label}] skills[].agents works with the `skills` CLI only; APM's targets are {TARGETS}")
        if kind == "local":
            if "path" not in entry:
                raise util.missing_fields(label, 'skills[].path (source = "local")')
            key = ((repo_root / entry["path"]).resolve().as_posix(), True)
        elif kind == "npx":
            if "repo" not in entry:
                raise util.missing_fields(label, 'skills[].repo (source = "npx")')
            key = (entry["repo"], False)
        else:
            ui.warn(f"[{label}] skills entry has unknown source {kind!r} — skipping")
            continue
        names = entry.get("names")
        known = merged.get(key, set())
        merged[key] = None if names is None or known is None else known | set(names)
    return [
        Source(where, local, None if names is None else tuple(sorted(names)))
        for (where, local), names in merged.items()
    ]


def manifest_text(wanted: list[Source]) -> str:
    """apm.yml's content. JSON, which YAML reads, so nothing needs a YAML writer."""
    dependencies: list[object] = []
    for source in wanted:
        if not source.local and source.names is None:
            dependencies.append(source.where)
            continue
        entry: dict[str, object] = {"path" if source.local else "git": source.where}
        if source.names is not None:
            entry["skills"] = list(source.names)
        dependencies.append(entry)
    body = {"name": "home", "version": "1.0.0", "targets": list(TARGETS), "dependencies": {"apm": dependencies}}
    header = "# Written by `inv ai.install-skills` from setup.toml. Change setup.toml, not this file.\n"
    return header + json.dumps(body, indent=2) + "\n"


def _managed_manifest(where: Layout, text: str) -> deploy.Managed:
    return deploy.Managed(
        path=where.manifest, package=PACKAGE, source="setup.toml", mechanism=deploy.Mechanism.GENERATED, content=text
    )


# ---------------------------------------------------------------------------
# What APM installed, and what was edited since
# ---------------------------------------------------------------------------

_LOCKED_FILE = re.compile(
    r"""^\s+['"]?(?P<path>\.(?:agents|claude)/skills/[^'"\n]+?)['"]?: sha256:(?P<digest>[0-9a-f]{64})\s*$""",
    re.MULTILINE,
)


def locked_files(lock_text: str) -> dict[str, str]:
    """Home-relative path -> SHA-256 of every file the lock says APM installed."""
    return {m["path"]: m["digest"] for m in _LOCKED_FILE.finditer(lock_text)}


def edited_files(where: Layout) -> list[str]:
    """Installed files whose content is no longer what APM wrote. A missing file is not one: the
    next install puts it back."""
    if not where.lock.is_file():
        return []
    return [
        path
        for path, digest in locked_files(where.lock.read_text(encoding="utf-8")).items()
        if (file := where.home / path).is_file() and hashlib.sha256(file.read_bytes()).hexdigest() != digest
    ]


def installed_names(where: Layout) -> set[str]:
    if not where.lock.is_file():
        return set()
    return {PurePosixPath(p).parts[2] for p in locked_files(where.lock.read_text(encoding="utf-8"))}


def _backup_dir(where: Layout) -> Path:
    return where.backups / datetime.now(UTC).strftime("%Y-%m-%dT%H%M%S%fZ")


def _edit_report(where: Layout, edited: list[str]) -> str:
    lines = "".join(f"\n  {where.home / p}" for p in edited)
    return (
        f"{len(edited)} installed skill file(s) were edited by hand:{lines}\n"
        "Move a change worth keeping into the skill's own repo. `inv ai.install-skills --replace-edited` "
        "moves your version into a backup folder and installs the published one."
    )


def set_aside(where: Layout, edited: list[str]) -> Path:
    """Move each edited file into a backup, so the next install writes the published one."""
    backup = _backup_dir(where)
    for path in edited:
        target = backup / path
        target.parent.mkdir(parents=True, exist_ok=True)
        _ = shutil.move(where.home / path, target)
        print(f"[ai.install-skills] moved your {where.home / path} to {target}")
    return backup


# ---------------------------------------------------------------------------
# Taking over from the `skills` CLI
# ---------------------------------------------------------------------------


def _same_source(record: dict[str, str], source: Source) -> bool:
    if record.get("sourceType") == "local":
        return source.local and Path(record.get("sourceUrl", "")).resolve().is_relative_to(Path(source.where))
    return not source.local and record.get("source", "").lower() == source.where.lower()


def _read_cli_lock(path: Path) -> dict[str, dict[str, dict[str, str]]]:
    return cast(dict[str, dict[str, dict[str, str]]], json.loads(path.read_text(encoding="utf-8")))


def _write_cli_lock(where: Layout, data: object) -> None:
    _ = where.cli_lock.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def _cli_skills(where: Layout) -> dict[str, dict[str, str]]:
    return _read_cli_lock(where.cli_lock).get("skills", {}) if where.cli_lock.is_file() else {}


def legacy_names(where: Layout, wanted: list[Source]) -> list[str]:
    """Skills the `skills` CLI installed from a source APM is about to install. Anything else it
    installed, or that somebody put there by hand, is not this mechanism's to touch."""
    return sorted(
        name
        for name, record in _cli_skills(where).items()
        if any(_same_source(record, source) and (source.names is None or name in source.names) for source in wanted)
    )


def _is_link(path: Path) -> bool:
    return path.is_symlink() or path.is_junction()


def _unlink(path: Path) -> None:
    """Remove a symlink or junction, never what it points at."""
    if path.is_junction():
        path.rmdir()
    else:
        path.unlink()


def _link(target: Path, link: Path) -> None:
    if sys.platform == "win32":
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(os.path.relpath(target, link.parent), target_is_directory=True)


def _prune(folder: Path) -> None:
    """Remove `folder` and what is in it, as far as it is empty. A folder some program is running
    from stays: Windows won't remove one, and it takes new files as any other does."""
    for path in [*sorted(folder.rglob("*"), reverse=True), folder]:
        if path.is_dir() and not any(path.iterdir()):
            with contextlib.suppress(OSError):
                path.rmdir()


def _move_tree(source: Path, target: Path) -> None:
    """Move a skill's folder by renaming, never by copying and deleting: `shutil.move` falls back to
    that when a rename is refused, and stops half way through the delete. Where the folder itself is
    held, its files are renamed one by one."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with contextlib.suppress(PermissionError):
            _ = source.rename(target)
            return
    for file in [p for p in source.rglob("*") if not p.is_dir()]:
        new = target / file.relative_to(source)
        new.parent.mkdir(parents=True, exist_ok=True)
        _ = file.replace(new)
    _prune(source)


def _delete_files(folder: Path) -> None:
    for file in [p for p in folder.rglob("*") if not p.is_dir()]:
        file.unlink()
    _prune(folder)


@dataclass(frozen=True)
class Takeover:
    """What was moved out of the way, enough to put it back."""

    where: Layout
    backup: Path
    names: list[str]
    links: list[str]  # names whose .claude/skills entry was a link

    def restore(self, only: set[str] | None = None, *, installed: bool = True) -> None:
        """Put every moved skill back, or those in `only`."""
        names = [n for n in self.names if only is None or n in only]
        for name in names:
            for root, kind in ((self.where.agents, "agents"), (self.where.claude, "claude")):
                current = root / name
                if _is_link(current):
                    _unlink(current)
                elif installed and current.is_dir() and (self.backup / kind / name).is_dir():
                    _delete_files(current)
                if (old := self.backup / kind / name).is_dir():
                    _move_tree(old, current)
            if name in self.links and not _is_link(self.where.claude / name):
                _link(self.where.agents / name, self.where.claude / name)
        before = _read_cli_lock(self.backup / self.where.cli_lock.name)
        now = _read_cli_lock(self.where.cli_lock)
        now["skills"].update({n: before["skills"][n] for n in names if n in before["skills"]})
        _write_cli_lock(self.where, now)

    def differences(self) -> list[str]:
        """Files of the old install that the new one does not reproduce: a hand edit, a file added by
        hand, or a change published since. Line endings and Python's caches don't count."""
        found: list[str] = []
        for kind, root in (("agents", self.where.agents), ("claude", self.where.claude)):
            for old in sorted((self.backup / kind).rglob("*")):
                if not old.is_file() or "__pycache__" in old.parts:
                    continue
                new = root / old.relative_to(self.backup / kind)
                if not new.is_file() or old.read_bytes().replace(b"\r\n", b"\n") != new.read_bytes().replace(
                    b"\r\n", b"\n"
                ):
                    found.append(str(old))
        return found


def move_old_installs(where: Layout, names: list[str]) -> Takeover:
    """Move the `skills` CLI's copies of `names` into a backup and drop them from its lock."""
    backup = _backup_dir(where)
    backup.mkdir(parents=True)
    _ = shutil.copy2(where.cli_lock, backup / where.cli_lock.name)
    links: list[str] = []
    done = Takeover(where, backup, [], links)
    try:
        for name in names:
            done.names.append(name)
            claude = where.claude / name
            if _is_link(claude):
                _unlink(claude)
                links.append(name)
            elif claude.is_dir():
                _move_tree(claude, backup / "claude" / name)
            if (where.agents / name).is_dir():
                _move_tree(where.agents / name, backup / "agents" / name)
        data = _read_cli_lock(where.cli_lock)
        for name in names:
            _ = data["skills"].pop(name, None)
        _write_cli_lock(where, data)
    except OSError:
        # A file held open by a running program stops the move; put back what was moved, and leave
        # alone what was not.
        done.restore(installed=False)
        raise
    return done


# ---------------------------------------------------------------------------
# Running APM
# ---------------------------------------------------------------------------


def executable(where: Layout) -> str | None:
    """`apm`, or where `uv tool install` put it when this process's PATH predates the install."""
    name = "apm.exe" if sys.platform == "win32" else "apm"
    local = where.home / ".local" / "bin" / name
    return shutil.which("apm") or (str(local) if local.is_file() else None)


def _run(c: Context, where: Layout, *args: str) -> bool:
    apm = executable(where)
    if apm is None:
        raise Exit("[ai.install-skills] `apm` is not installed; run `inv python.install-tools` first")
    where.version_stamp.parent.mkdir(parents=True, exist_ok=True)
    where.version_stamp.touch()
    cmd = [apm, *args]
    windows = util.current_platform() == util.Platform.WINDOWS
    line = subprocess.list2cmdline(cmd) if windows else shlex.join(cmd)
    return c.run(line, env=ENV, warn=True).ok


def _dry_run(where: Layout, wanted: list[Source]) -> None:
    text = manifest_text(wanted)
    current = where.manifest.is_file() and where.manifest.read_text(encoding="utf-8") == text
    ok = current and where.lock.is_file() and not legacy_names(where, wanted)
    print(f"[ai.install-skills] skills (APM): {util.ok_label(ok)}")


def _takeover_agreed(legacy: list[str], *, yes: bool) -> bool:
    print(
        f"[ai.install-skills] the `skills` CLI installed {len(legacy)} of these skills; APM takes them over: "
        f"{', '.join(legacy)}"
    )
    return yes or ui.ask("Move the old copies to a backup and install with APM?")


def _keep_or_set_aside(where: Layout, *, replace_edited: bool) -> None:
    if not (edited := edited_files(where)):
        return
    if replace_edited:
        _ = set_aside(where, edited)
    else:
        ui.warn(_edit_report(where, edited), "They are kept as they are.")


def _install(c: Context, where: Layout, legacy: list[str]) -> Takeover | None:
    """`apm install`, with the `skills` CLI's copies out of its way and back again if it fails."""
    moved = move_old_installs(where, legacy) if legacy else None
    try:
        ok = _run(c, where, "install", "-g")
    except BaseException:
        if moved:
            moved.restore()
        raise
    if not ok:
        if moved:
            moved.restore()
            print(f"[ai.install-skills] the old installs are back where they were (backup: {moved.backup})")
        raise Exit("[ai.install-skills] APM could not install the skills; see its output above")
    return moved


def _finish_takeover(moved: Takeover) -> None:
    # APM refuses a skill it cannot write (and, over links it did not make, all of them) and still
    # exits 0 in some cases. Whatever it does not own goes back, so no skill disappears.
    if missing := set(moved.names) - installed_names(moved.where):
        moved.restore(missing)
        ui.warn(
            "APM did not install these, so the old copies are back in place, still the `skills` CLI's:",
            f"  {', '.join(sorted(missing))}",
        )
    print(f"[ai.install-skills] the old copies are in {moved.backup}")
    if different := moved.differences():
        ui.warn(
            "These old files differ from what APM installed (a hand edit, or a change published since). "
            "Nothing was lost:",
            *(f"  {p}" for p in different),
        )


def sync(c: Context, wanted: list[Source], *, yes: bool, replace_edited: bool) -> None:
    """Install what `wanted` lists and remove what APM installed that it no longer does. Never
    moves an installed skill to a newer version: that is `update`."""
    where = layout()
    if util.DRY_RUN:
        _dry_run(where, wanted)
        return
    if executable(where) is None:
        ui.warn(
            "[ai.install-skills] skills skipped: `apm` is not installed yet. Run `inv python.install-tools`, "
            "then `inv ai.install-skills`."
        )
        return
    legacy = legacy_names(where, wanted)
    if legacy and not _takeover_agreed(legacy, yes=yes):
        print("[ai.install-skills] skills left as they are")
        return
    _keep_or_set_aside(where, replace_edited=replace_edited)
    if deploy.deploy(_managed_manifest(where, manifest_text(wanted))) == deploy.Action.LEFT_ALONE:
        raise Exit(f"[ai.install-skills] {where.manifest} was edited by hand, so nothing was installed")
    if moved := _install(c, where, legacy):
        _finish_takeover(moved)
    if others := sorted(set(_cli_skills(where)) - installed_names(where)):
        print(f"[ai.install-skills] still installed by the `skills` CLI, and left to it: {', '.join(others)}")


def update(c: Context, packages: list[str], *, replace_edited: bool = False) -> None:
    """Move installed skills to their sources' latest: every source, or `packages`."""
    where = layout()
    edited = edited_files(where)
    if edited and replace_edited:
        _ = set_aside(where, edited)
        if not _run(c, where, "install", "-g"):
            raise Exit("[ai.update-skills] APM could not restore the published files")
        edited = list[str]()
    if not _run(c, where, "update", "-g", "--yes", *packages):
        if edited:
            raise Exit(f"[ai.update-skills] no skill was updated. {_edit_report(where, edited)}")
        raise Exit("[ai.update-skills] APM could not update the skills; see its output above")


def remove_all(c: Context, *, replace_edited: bool) -> None:
    """Take out everything APM installed: the first half of the way back to the `skills` CLI."""
    where = layout()
    if not installed_names(where):
        return
    if edited := edited_files(where):
        if not replace_edited:
            raise Exit(f"[ai.install-skills] {_edit_report(where, edited)}")
        _ = set_aside(where, edited)
    if deploy.deploy(_managed_manifest(where, manifest_text([]))) == deploy.Action.LEFT_ALONE:
        raise Exit(f"[ai.install-skills] {where.manifest} was edited by hand, so APM's skills stay")
    if not _run(c, where, "install", "-g"):
        raise Exit("[ai.install-skills] APM could not remove its skills; see its output above")
