"""`inv versions.status`: what the config asks for beside what is installed.

Its own module because it reads every installer's answer, and the installers import versions.py.
"""

from functools import partial

from invoke import Context, task

from . import inventory, lock, newest, util, versions


def shipped(cfg: util.PackageConfig) -> str | None:
    """The version setup.toml names for this package, or None where it takes what is newest."""
    if tag := cfg.get("tag"):
        return tag
    package = cfg.get("package", "")
    if cfg.get("method") == util.PackageMethod.UV_TOOL:
        if "==" in package:
            return package.partition("==")[2]
        _, git, source = package.partition(" @ git+")
        _, at, ref = source.rpartition("@")
        return ref if git and at and "/" not in ref else None
    return cfg.get("version")


def rows() -> list[tuple[str, str, str]]:
    """(package, what the config asks for, what is installed) for every package with a version."""
    machine = inventory.look()
    out: list[tuple[str, str, str]] = []
    for name, cfg in sorted(util.enabled_packages().items()):
        override, default, held = versions.asked(name), shipped(cfg), lock.version(name)
        have = machine.version(name, cfg)
        if override is None and default is None and held is None and have is None:
            continue
        if override is not None:
            wanted = f"{override} (overrides.toml)"
        elif held is not None and not newest.pinned(cfg):
            wanted = f"{held} ({'this machine' if name in lock.own() else 'shipped'}: setup.lock)"
        elif default is not None:
            wanted = f"{default} (setup.toml)"
        else:
            wanted = "any"
        out.append((name, wanted, have or "not recorded"))
    return out


@task
def status(_c: Context):
    """Show, per package, the version the config asks for beside the one installed. Read-only."""
    table = [("package", "asked", "installed"), *rows()]
    widths = [max(len(row[i]) for row in table) for i in range(2)]
    for name, wanted, have in table:
        print(f"{name:<{widths[0]}}  {wanted:<{widths[1]}}  {have}")


@task(help={"apply": "Write it into setup.lock in this repo.", "name": "Only this package."})
@util.dev_only
def lock_shipped(_c: Context, apply: bool = False, name: str | None = None):
    """Show what upstream has beside the setup.lock this repo ships, for both platforms, and with --apply
    write it there. Installs nothing: CI's install jobs are what tests a new lock."""
    tables = lock.read(lock.SHIPPED)
    for platform in util.Platform:
        sections = util.sections(platform)
        ask = {
            package: partial(newest.version, package, cfg, platform)
            for package, cfg in sections.items()
            if newest.has_version(cfg) and newest.unlockable(cfg) is None
        }
        node_cfg = sections.get(versions.NODE, {})
        if node_cfg.get("method") == util.PackageMethod.NVM:
            ask |= {f"npm/{p}": partial(newest.npm_global, p) for p in node_cfg.get("global_packages", [])}
        old = tables.get(platform.value, {})
        found = newest.ask_all({package: ask[package] for package in sorted(ask) if name in (None, package)})
        changes: dict[str, str | None] = {}
        for package, answer in found.items():
            if isinstance(answer, newest.LookupFailed):
                print(f"[{platform}] {package}: no answer, entry left as it is: {answer}")
            elif old.get(package) != answer:
                print(f"[{platform}] {package}: {old.get(package, 'no entry')} -> {answer}")
                changes[package] = answer
        changes |= {package: None for package in old if name is None and package not in ask}
        if apply:
            lock.put(changes, lock.SHIPPED, platform.value)
    print(f"[versions] {'wrote' if apply else 'nothing was written; --apply writes'} {lock.SHIPPED}")
