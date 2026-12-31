"""`inv upgrade`: show what upstream has that is newer than what is here, and with `--apply` take it.

**Why it is not part of `inv setup`.** Setup and `inv sync` reproduce what setup.toml and setup.lock
say. An upgrade takes whatever upstream released since, which is a change nobody reviewed, so it is its
own command, shows first, and changes nothing until told to. `inv self.update` offers it.

**What it covers.** Everything setup.lock can hold, and the skills, which APM's own lock holds. What no
lock can hold is named with the reason rather than left out. The .deb packages are shown and wait for
`--with-debs`: they need sudo, and this command runs without a password otherwise (decided 2026-11-25).

An entry is written into this machine's setup.lock only after its install worked.
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

from invoke import Context, Exit, task

from . import ai, apm_skills, inventory, lock, newest, node, scoop, sync, tools, util, versions, wsl

SKILLS = "skills"


@dataclass(frozen=True)
class Row:
    """One package a lock can hold, and what upstream has."""

    name: str
    have: str
    newest: str
    moves: bool
    note: str = ""

    def line(self) -> str:
        return f"  {self.name}  {self.have} -> {self.newest}{f'  ({self.note})' if self.note else ''}"


@dataclass(frozen=True)
class Report:
    rows: list[Row]
    held: dict[str, list[str]]  # why a lock can't hold it, or doesn't move it -> the packages

    def moving(self) -> list[Row]:
        return [row for row in self.rows if row.moves]


def _short(version: str) -> str:
    return version[:12] if len(version) == 40 else version


def _newer(have: str, there: str) -> bool:
    """Whether to move. Where nothing says which of the two is newer, upstream's own is taken."""
    return have.removeprefix("v") != there.removeprefix("v") and versions.older(have, than=there) is not False


def _questions(c: Context, only: str | None) -> tuple[dict[str, str | None], dict[str, Callable[[], str]], Report]:
    """(what is installed, what to ask upstream, what is not asked about and why)."""
    machine = inventory.look()
    have: dict[str, str | None] = {}
    ask: dict[str, Callable[[], str]] = {}
    held: dict[str, list[str]] = {}
    for name, cfg in sorted(util.enabled_packages().items()):
        if (only and name != only) or not newest.has_version(cfg) or not machine.present(name, cfg):
            continue
        asked = versions.asked(name)
        if reason := newest.unlockable(cfg):
            held.setdefault(reason, []).append(name)
        elif asked and asked != util.LATEST:
            held.setdefault("overrides.toml names its version", []).append(f"{name} {asked}")
        else:
            have[name] = machine.version(name, cfg)
            ask[name] = partial(newest.version, name, cfg)
    node_cfg = util.enabled_packages().get(versions.NODE, {})
    if node_cfg.get("method") == util.PackageMethod.NVM:
        for package in node_cfg.get("global_packages", []):
            name = f"npm/{package}"
            if (only is None or name == only) and (there := node.global_version(c, package)) is not None:
                have[name], ask[name] = there or None, partial(newest.npm_global, package)
    if only in (None, SKILLS) and apm_skills.active():
        for source, (address, commit) in newest.skill_sources().items():
            have[f"{SKILLS}/{source}"], ask[f"{SKILLS}/{source}"] = commit, partial(newest.head, address)
    return have, ask, Report([], held)


def make_report(c: Context, only: str | None = None) -> Report:
    have, ask, report = _questions(c, only)
    for name, answer in newest.ask_all(ask).items():
        installed = have[name]
        if isinstance(answer, newest.LookupFailed):
            report.held.setdefault(f"upstream did not answer: {answer}", []).append(name)
        elif installed is None and only is None:
            report.held.setdefault(
                "installed at a version nothing recorded; `inv upgrade --apply --name <package>` settles it", []
            ).append(name)
        else:
            note = "overrides.toml asks for the newest, so it is not locked" if versions.asked(name) else ""
            moves = installed is None or _newer(installed, answer)
            report.rows.append(Row(name, _short(installed or "unknown"), answer, moves, note))
    return report


def _show(report: Report) -> None:
    moving = report.moving()
    if moving:
        lines = [Row(r.name, r.have, _short(r.newest), r.moves, r.note).line() for r in moving]
        print("\n".join(["[upgrade] newer upstream:", *lines]))
    else:
        print("[upgrade] nothing newer upstream")
    current = len(report.rows) - len(moving)
    print(f"[upgrade] {current} already at the newest")
    if report.held:
        print("[upgrade] not moved by this command:")
        for reason, names in sorted(report.held.items()):
            print(f"  {', '.join(names)}: {reason}")


def _is_deb(name: str) -> bool:
    return util.enabled_packages().get(name, {}).get("method") in tools.DEB_METHODS


def _apply(c: Context, rows: list[Row]) -> None:
    packages = util.enabled_packages()
    failed: list[str] = []
    skills = [row for row in rows if row.name.startswith(f"{SKILLS}/")]
    # `latest` stays the installer's own word, or a git tool would go to a branch's commit.
    changes = [
        sync.Change(sync.Kind.MOVE, row.name, row.have, versions.asked(row.name) or row.newest)
        for row in rows
        if row not in skills
    ]
    if any(packages.get(change.name, {}).get("method") == util.PackageMethod.SCOOP for change in changes):
        scoop.refresh_buckets()
    sync.install(c, changes, failed)
    wrong = sync.not_there(c, changes)
    unmoved = {line.split()[0] for line in wrong}
    # A run over all .deb packages fails as one, so each package's own state decides, not that.
    lock.put({x.name: x.want for x in changes if x.name not in unmoved and x.want != util.LATEST})
    if skills:
        _ = sync.attempt(SKILLS, lambda: ai.update_skills(c), failed)
    if wrong:
        print("\n".join(["[upgrade] not moved, and not in the lock:", *(f"  {line}" for line in wrong)]))
    if wrong or failed:
        raise Exit("[upgrade] not everything worked; what is above says why", code=1)
    print(f"[upgrade] moved {len(rows)}; this machine's versions are in {util.LOCK_PATH}")


@task(
    help={
        "apply": "Install what is shown and write it into this machine's setup.lock.",
        "name": "Only this package, or `skills`.",
        "with-debs": "With --apply: also the .deb packages, which need sudo.",
    }
)
def upgrade(c: Context, apply: bool = False, name: str | None = None, with_debs: bool = False) -> bool:
    """Show which packages have a newer version upstream, and change nothing. With --apply, install those
    and write them into this machine's setup.lock. Never part of `inv setup`; `inv self.update` offers it.

    Returns whether something is left that `--apply` would move, for `inv self.update`.
    """
    wsl.exclude_default_tags()
    report = make_report(c, name)
    if name and not report.rows and not report.held:
        raise Exit(f"[upgrade] {name} is not a package with a version that is installed here")
    _show(report)
    moving = report.moving()
    if not moving:
        return False
    waiting = [row.name for row in moving if _is_deb(row.name) and not with_debs]
    if waiting:
        print(f"[upgrade] needs sudo, so only with --with-debs: {', '.join(waiting)}")
    if not apply or util.DRY_RUN:
        print("[upgrade] nothing was changed. `inv upgrade --apply` installs these")
        return len(moving) > len(waiting)
    if rows := [row for row in moving if row.name not in waiting]:
        _apply(c, rows)
    return False
