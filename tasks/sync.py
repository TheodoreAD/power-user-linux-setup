"""`inv sync`: make this machine match the config and setup.lock, and move nothing beyond them.

It is what to run after editing overrides.toml, or after a pull that changed setup.toml or setup.lock.
It adds what is missing and moves up what is behind the lock. What takes something away
it does only after a yes: removing a package, or replacing it by a version that is older or may be.

**It removes only what this repo itself installed** (receipts.py) and no section names any more, and it
looks at each thing again before it does: one that changed since stays, with the reason. `uv sync` may
remove whatever it does not know, because it owns its environment. Nobody owns a home directory that way.
"""

import shutil
import subprocess
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from invoke import Context, Exit, UnexpectedExit, task

from . import deploy, inventory, lock, newest, node, receipts, scoop, tools, util, versions, wsl
from .inventory import Inventory


class Kind(StrEnum):
    REMOVE = "remove"
    BACK = "take back"
    SWITCH = "switch"  # to a commit or a name, where nothing says which of the two is newer
    MOVE = "move"
    ADD = "add"


_ASK_FIRST = (Kind.REMOVE, Kind.BACK, Kind.SWITCH)


@dataclass(frozen=True)
class Change:
    kind: Kind
    name: str  # the section, `npm/<package>`, or for a removal the receipt's id
    have: str = ""
    want: str = ""

    def line(self) -> str:
        if self.kind == Kind.REMOVE:
            return f"  {self.kind:<9}  {self.name}  ({self.have})"
        versions_ = f"{self.have} -> {self.want}" if self.have else self.want
        return f"  {self.kind:<9}  {self.name}  {versions_}".rstrip()


@dataclass(frozen=True)
class Plan:
    changes: list[Change]
    notes: list[str]

    def of(self, *kinds: Kind) -> list[Change]:
        return [change for change in self.changes if change.kind in kinds]


# ---------------------------------------------------------------------------
# What to do
# ---------------------------------------------------------------------------


def _wanted(name: str, cfg: util.PackageConfig) -> str | None:
    """The exact version this package should be at, or None where nothing names one."""
    if versions.asked(name) == util.LATEST:
        return None
    return versions.chosen(name) or (newest.pinned(cfg) if util.takes_a_version(cfg) else None)


def _same(have: str, want: str) -> bool:
    return have.removeprefix("v") == want.removeprefix("v")


def _version_change(name: str, have: str | None, want: str | None) -> tuple[Change | None, str | None]:
    """(the move this package needs, or a note on why it gets none)."""
    if want is None:
        return None, None
    if have is None:
        return (
            None,
            f"{name}: installed, but nothing says at which version; `inv upgrade --apply --name {name}` settles it",
        )
    if _same(have, want):
        return None, None
    # Asked for in overrides.toml, so downwards is what the owner wants.
    up = True if versions.asked(name) else versions.older(have, than=want)
    return Change(Kind.SWITCH if up is None else Kind.MOVE if up else Kind.BACK, name, have, want), None


def _package_changes(machine: Inventory) -> Plan:
    changes: list[Change] = []
    notes: list[str] = []
    for name, cfg in sorted(util.enabled_packages().items()):
        there = machine.present(name, cfg)
        if there is None:
            continue
        want = _wanted(name, cfg)
        if there:
            change, note = _version_change(name, machine.version(name, cfg), want)
            changes += [change] if change else []
            notes += [note] if note else []
        elif not cfg.get("keep_only"):
            changes.append(Change(Kind.ADD, name, want=want or versions.asked(name) or ""))
    return Plan(changes, notes)


def _npm_changes(c: Context) -> Plan:
    cfg = util.enabled_packages().get(versions.NODE, {})
    changes: list[Change] = []
    for package in cfg.get("global_packages", []) if cfg.get("method") == util.PackageMethod.NVM else []:
        name = f"npm/{package}"
        have = node.global_version(c, package)
        if have is None:
            changes.append(Change(Kind.ADD, name, want=versions.chosen(name) or ""))
        elif (change := _version_change(name, have, versions.chosen(name))[0]) is not None:
            changes.append(change)
    return Plan(changes, [])


def _removals() -> Plan:
    changes: list[Change] = []
    notes: list[str] = []
    stale = receipts.stale(util.named_packages())
    ours = {pkg for thing, receipt in stale.items() for pkg in _dpkg_names(thing, receipt)}
    for thing, receipt in stale.items():
        if reason := _why_kept(thing, receipt, ours):
            notes.append(f"{thing}: no longer in the config, but it stays: {reason}")
        else:
            changes.append(Change(Kind.REMOVE, thing, f"installed for {receipt['package']}, {receipt['at'][:10]}"))
    left_out = util.named_packages().keys() - util.enabled_packages().keys()
    for path, entry in deploy.orphans():
        # Left out by this shell's PULSE_EXCLUDE_TAGS alone, edited, or already gone: nothing to remove.
        if entry["package"] in left_out or not deploy.untouched(path, entry):
            continue
        changes.append(Change(Kind.REMOVE, f"file:{path}", f"written for {entry['package']}"))
    return Plan(changes, notes)


def make_plan(c: Context, machine: Inventory) -> Plan:
    parts = (_removals(), _package_changes(machine), _npm_changes(c))
    order = list(Kind)
    changes = sorted((x for part in parts for x in part.changes), key=lambda x: (order.index(x.kind), x.name))
    return Plan(changes, [note for part in parts for note in part.notes])


# ---------------------------------------------------------------------------
# Removing
# ---------------------------------------------------------------------------


def _dpkg_names(thing: str, receipt: receipts.Receipt) -> list[str]:
    kind, _, what = thing.partition(":")
    names = [what] if kind == "apt" else list(receipt["holds"]) if kind == "deb" else []
    return [name for name in names if util.apt_installed(name)]


def _also_removed(names: Iterable[str]) -> set[str] | None:
    """Everything apt would remove along with `names`, by its own simulation, or None if it can't say."""
    command = ["env", "LC_ALL=C", "apt-get", "-s", "remove", *names]
    said = subprocess.run(command, capture_output=True, text=True, check=False)
    if said.returncode:
        return None
    return {line.split()[1].partition(":")[0] for line in said.stdout.splitlines() if line.startswith("Remv ")}


def _local_work(clone: Path) -> bool:
    """Whether a clone holds anything its origin does not."""
    for args in (
        ["status", "--porcelain"],
        ["log", "--oneline", "--branches", "--not", "--remotes"],
        ["stash", "list"],
    ):
        said = subprocess.run(["git", "-C", str(clone), *args], capture_output=True, text=True, check=False)
        if said.returncode or said.stdout.strip():
            return True
    return False


def _path_changed(path: Path, mark: str) -> str | None:
    if not path.is_relative_to(Path.home()) or path == Path.home():
        return f"{path} is not inside your home directory"
    if not receipts.exists(path):
        return None
    if receipts.mark(path) != mark:
        return f"{path} is not what was installed any more"
    if mark == receipts.CLONE and _local_work(path):
        return f"{path} has changes of its own"
    return None


def _why_kept(thing: str, receipt: receipts.Receipt, ours: set[str]) -> str | None:
    """Why this thing must not be removed, or None. `ours` is every dpkg package that may go."""
    kind = thing.partition(":")[0]
    if kind == "vendor":
        return "its vendor's installer put it there, and only that can take it out"
    if kind == "tool":
        reasons = (_path_changed(Path(path), mark) for path, mark in receipt["holds"].items())
        return next((reason for reason in reasons if reason), None)
    if kind in ("apt", "deb"):
        names = _dpkg_names(thing, receipt)
        gone = _also_removed(names) if names else set[str]()
        if gone is None:
            return "apt could not say what else its removal would take"
        if others := gone - ours:
            return f"apt would remove {', '.join(sorted(others))} with it"
    return None


def _delete(path: Path) -> None:
    if path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)
    else:
        path.unlink(missing_ok=True)


def _remove(c: Context, thing: str) -> None:
    """Remove one thing the plan listed. Everything was checked when it was listed; a file is looked at
    once more, since somebody read the list in between."""
    kind, _, what = thing.partition(":")
    if kind == "file":
        deploy.prune(c, path=what, yes=True)
        return
    receipt = receipts.load()[thing]
    if kind == "uv":
        c.run(f"uv tool uninstall {what}")
    elif kind == "npm":
        node.uninstall_global(c, what)
    elif kind == "scoop":
        if not scoop.uninstall(what):
            raise Exit(f"[{thing}] Scoop did not uninstall it; its own message is above")
    elif kind in ("apt", "deb"):
        if names := _dpkg_names(thing, receipt):
            util.ensure_sudo()
            # `remove`, which leaves configuration in /etc, and no autoremove, which would go on to
            # packages this repo never installed.
            c.run(util.apt_command(f"remove -y {' '.join(names)}"))
    elif reason := _why_kept(thing, receipt, set()):
        raise Exit(f"[{thing}] stays: {reason}")
    else:
        for path in receipt["holds"]:
            _delete(Path(path))
    receipts.forget(thing)


# ---------------------------------------------------------------------------
# Doing it
# ---------------------------------------------------------------------------


def attempt(what: str, step: Callable[[], object], failed: list[str]) -> bool:
    """Run one step. A failure is one package's, and the rest still gets its turn."""
    try:
        _ = step()
    except (Exit, UnexpectedExit, RuntimeError, OSError) as error:
        print(f"[{what}] FAILED: {str(error).strip().splitlines()[0] if str(error).strip() else type(error).__name__}")
        failed.append(what)
        return False
    return True


def install(c: Context, changes: list[Change], failed: list[str]) -> None:
    """Add or move these packages, each to the version its change names, through its own installer."""
    wanted = {change.name: change.want for change in changes if change.want}
    packages = util.enabled_packages()
    done: set[str] = set()
    with versions.asking(wanted):
        # Node first: a global package goes into whichever Node is the default when it is installed.
        for change in sorted(changes, key=lambda x: x.name != versions.NODE):
            package = change.name.removeprefix("npm/")
            if package != change.name:
                _ = attempt(change.name, lambda p=package, ch=change: _install_npm(c, p, ch), failed)
                continue
            method = util.PackageMethod(packages[change.name].get("method", ""))
            # apt's tasks go through all their packages at once, and leave alone what nobody asked for.
            whole = "deb" if method in tools.DEB_METHODS else method if method in tools.APT_METHODS else change.name
            if whole not in done:
                done.add(whole)
                _ = attempt(whole, lambda n=change.name, m=method: tools.install_one(c, n, m), failed)
    if versions.NODE in done:
        _globals_after_node(c, {change.name for change in changes}, failed)


def _globals_after_node(c: Context, listed: set[str], failed: list[str]) -> None:
    """nvm keeps global packages per Node version, so what was true under the old default may not be
    under the new one. Adds and moves up only: going back waits for the next run's question."""
    for change in _npm_changes(c).changes:
        if change.name not in listed and change.kind in (Kind.ADD, Kind.MOVE):
            print(f"[sync] under the new Node:{change.line()}")
            package = change.name.removeprefix("npm/")
            _ = attempt(change.name, lambda p=package, ch=change: _install_npm(c, p, ch), failed)


def _install_npm(c: Context, package: str, change: Change) -> None:
    node.install_global(c, package, change.want or None)
    if change.kind == Kind.ADD:
        _ = receipts.take(versions.NODE, util.enabled_packages()[versions.NODE], [f"npm:{package}"])


def not_there(c: Context, changes: list[Change]) -> list[str]:
    """What is still not as its change wanted it. An installer can skip a package and exit 0: Windows
    can't replace a program that is running, for one."""
    now, packages = inventory.look(), util.enabled_packages()
    out: list[str] = []
    for change in changes:
        npm = change.name.removeprefix("npm/")
        if npm != change.name:
            have, there = node.global_version(c, npm), node.global_version(c, npm) is not None
        else:
            cfg = packages[change.name]
            have, there = now.version(change.name, cfg), bool(now.present(change.name, cfg))
        exact = change.want not in ("", util.LATEST)
        if not there or (exact and have is not None and not _same(have, change.want)):
            out.append(f"{change.name} is {have or 'missing'}, not {change.want or 'installed'}")
    return out


def _lock_the_rest(changes: list[Change]) -> None:
    """Give a package that is here and in no lock an entry, as `uv sync` does for a new dependency, and
    drop this machine's entries for packages the config no longer names."""
    now, enabled, named = inventory.look(), util.enabled_packages(), util.named_packages()
    added = {change.name for change in changes if change.kind == Kind.ADD}
    new: dict[str, str | None] = {}
    for name in added & set(enabled):
        cfg = enabled[name]
        if newest.unlockable(cfg) or versions.asked(name) or lock.version(name) or not newest.has_version(cfg):
            continue
        have = now.version(name, cfg)
        if have and util.is_version(have) and (versions.git_source(cfg.get("package", "")) is None or len(have) == 40):
            new[name] = have
    gone = [name for name in lock.own() if name not in named and not name.startswith("npm/")]
    if new:
        print(f"[sync] locked at what was installed: {', '.join(f'{n} {v}' for n, v in sorted(new.items()))}")
    lock.put({**new, **dict.fromkeys(gone)})


def _adopt(names: str) -> None:
    """Write receipts on the owner's word, for packages installed before there were any."""
    machine, packages = inventory.look(), util.enabled_packages()
    for name in (part.strip() for part in names.split(",")):
        cfg = packages.get(name)
        if cfg is None or not machine.present(name, cfg):
            raise Exit(f"[sync] {name} is not a package that the config names and this machine has")
        if util.DRY_RUN:
            print(f"[sync] would take {name} as installed by this repo")
            continue
        taken = receipts.take(name, cfg)
        print(f"[sync] {name}: {'now counts as installed by this repo' if taken else 'has nothing a receipt can hold'}")


def _agreed(plan: Plan, *, yes: bool) -> bool:
    """The one question a sync asks, about everything on the list that takes something away."""
    careful = len(plan.of(*_ASK_FIRST))
    if not careful or yes or util.ASSUME_YES:
        return True
    if util.confirm(f"Remove, take back or switch the {careful} above?", default=False):
        return True
    print(f"[sync] left as they are, {careful} to remove, take back or switch: that needs a yes, or --yes")
    return False


def _carry_out(c: Context, plan: Plan, *, yes: bool) -> None:
    failed: list[str] = []
    agreed = _agreed(plan, yes=yes)
    # Before the installs: a package that changed its method puts its command in the same place again.
    for change in plan.of(Kind.REMOVE) if agreed else []:
        if attempt(change.name, lambda thing=change.name: _remove(c, thing), failed):
            print(f"[sync] removed {change.name}")
    todo = plan.of(Kind.MOVE, Kind.ADD, *([Kind.BACK, Kind.SWITCH] if agreed else []))
    install(c, todo, failed)
    _lock_the_rest(todo)
    if wrong := [line for line in not_there(c, todo) if line.split()[0] not in failed]:
        print("\n".join(["[sync] not as the list says:", *(f"  {line}" for line in wrong)]))
    if failed or wrong:
        raise Exit(f"[sync] {len(failed) + len(wrong)} did not work; what is above says why", code=1)
    print("[sync] done")


@task(
    help={
        "yes": "Also remove and take back what the list says, without asking.",
        "dry-run": "Only show the list. PULSE_DRY_RUN=1 does the same.",
        "adopt": "Count these packages (comma-separated) as installed by this repo, so that sync may remove "
        "them once the config no longer names them. For a machine set up before that was recorded. Does nothing else.",
    }
)
def sync(c: Context, yes: bool = False, dry_run: bool = False, adopt: str | None = None):
    """Make this machine match the config and setup.lock: add what is missing, move up what is behind the
    lock, and, after a yes, take back or remove. Upgrades nothing beyond the lock: that is `inv upgrade`.

    Removes only what this repo itself installed and the config no longer names; anything else stays.
    Skills, shell blocks, GNOME extensions and dotfiles have their own: `inv ai.install-skills`,
    `inv zsh.configure`, `inv gnome.install-extensions`, `inv deploy.all`.
    """
    if adopt:
        _adopt(adopt)
        return
    wsl.exclude_default_tags()
    plan = make_plan(c, inventory.look())
    for note in plan.notes:
        print(f"[sync] {note}")
    if not plan.changes:
        print("[sync] this machine matches the config and the lock")
        return
    print("\n".join(["[sync] to match the config and the lock:", *(change.line() for change in plan.changes)]))
    if dry_run or util.DRY_RUN:
        print("[sync] nothing was changed (dry run)")
        return

    _carry_out(c, plan, yes=yes)
