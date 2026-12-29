"""`inv versions.status`: what the config asks for beside what is installed.

Its own module because it reads every installer's answer, and the installers import versions.py.
"""

import shutil
import subprocess

from invoke import Context, task

from . import herdr, scoop, util, versions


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


def _said_by(command: list[str]) -> str | None:
    """What a program prints as its version, or None. A tag keeps its `v`, Node's loses it, so that
    both read like the value one would ask for."""
    if shutil.which(command[0]) is None:
        return None
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    said = result.stdout.strip()
    if result.returncode or not said:
        return None
    return said.removeprefix("v") if "node" in command else said


def _installed(name: str, cfg: util.PackageConfig, tools: dict[str, str]) -> str | None:
    """What is on this machine now: read from the thing itself where it says, else from the record."""
    method = cfg.get("method")
    if name == versions.NODE:
        # fnm's own Node on Windows is not on the PATH of a shell started before fnm was.
        fnm = _said_by(["fnm", "exec", "--using", "default", "node", "--version"])
        return _said_by(["node", "--version"]) or fnm or versions.recorded(name)
    # An install from before there was a record still says what it is.
    if name == "herdr-tsukimori" and herdr.TSUKIMORI.is_dir():
        return _said_by(["git", "-C", str(herdr.TSUKIMORI), "describe", "--tags", "--exact-match"])
    if method == util.PackageMethod.UV_TOOL and not cfg.get("editable"):
        return tools.get(versions.distribution(cfg.get("package", name)))
    if method == util.PackageMethod.SCOOP:
        _, app = scoop.split_package(name, cfg)
        return scoop.installed_version(app)
    return versions.recorded(name)


def rows() -> list[tuple[str, str, str]]:
    """(package, what the config asks for, what is installed) for every package with a version."""
    tools = versions.uv_tools()
    out: list[tuple[str, str, str]] = []
    for name, cfg in sorted(util.enabled_packages().items()):
        override, default = versions.asked(name), shipped(cfg)
        have = _installed(name, cfg, tools)
        if override is None and default is None and have is None:
            continue
        if override is not None:
            wanted = f"{override} (overrides.toml)"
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
