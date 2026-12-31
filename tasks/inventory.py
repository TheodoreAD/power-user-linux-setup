"""What is on this machine now, read from the things themselves where they say it."""

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from . import herdr, receipts, scoop, util, versions
from . import node as nvm

_APT = (util.PackageMethod.APT, util.PackageMethod.APT_REPO)
_BY_COMMAND = (
    util.PackageMethod.DEB_GITHUB,
    util.PackageMethod.DEB_URL,
    util.PackageMethod.SCRIPT,
    util.PackageMethod.INSTALLER,
    util.PackageMethod.BINARY,
    util.PackageMethod.ARCHIVE,
    util.PackageMethod.UV_TOOL,  # this repo's own, which uv lists under another name
)


def said_by(command: list[str]) -> str | None:
    """What a program prints as its version, or None. A tag keeps its `v`, Node's loses it, so that
    both read like the value one would ask for."""
    if shutil.which(command[0]) is None:
        return None
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    said = result.stdout.strip()
    if result.returncode or not said:
        return None
    return said.removeprefix("v") if "node" in command else said


def _command_there(name: str, cfg: util.PackageConfig) -> bool:
    if check_path := cfg.get("check_path"):
        return Path(check_path).expanduser().exists()
    return util.command_exists(cfg.get("check_cmd", name))


@dataclass(frozen=True)
class Inventory:
    """One look at the machine. uv lists all its tools at once, so that is asked a single time."""

    uv_tools: dict[str, str]
    uv_commits: dict[str, str]

    def present(self, name: str, cfg: util.PackageConfig) -> bool | None:
        """Whether a package is here, or None for one whose own task has to say, such as an extension."""
        method = cfg.get("method")
        if method in _APT:
            return all(util.apt_installed(package) for package in util.apt_packages(name, cfg))
        if method == util.PackageMethod.UV_TOOL and not cfg.get("editable"):
            return util.distribution(cfg.get("package", name)) in self.uv_tools
        if method == util.PackageMethod.SCOOP:
            return scoop.installed(scoop.split_package(name, cfg)[1])
        if method == util.PackageMethod.GIT_CLONE:
            return receipts.exists(receipts.paths(name, cfg)[0])
        if method == util.PackageMethod.WRAPPER_SCRIPT:
            return Path(cfg.get("dest", "")).expanduser().exists()
        if method == util.PackageMethod.NVM:
            return self.node() is not None
        return _command_there(name, cfg) if method in _BY_COMMAND else None

    @staticmethod
    def node() -> str | None:
        if default := nvm.default_version():
            return default
        # fnm's own Node on Windows is not on the PATH of a shell started before fnm was.
        fnm = said_by(["fnm", "exec", "--using", "default", "node", "--version"])
        return said_by(["node", "--version"]) or fnm or versions.recorded(versions.NODE)

    def version(self, name: str, cfg: util.PackageConfig) -> str | None:
        """The installed version, or the commit of a uv tool installed at one. None where nothing says
        it: a download from before there was a record."""
        method = cfg.get("method")
        if name == versions.NODE:
            return self.node()
        # An install from before there was a record still says what it is.
        if name == "herdr-tsukimori" and herdr.TSUKIMORI.is_dir():
            return said_by(["git", "-C", str(herdr.TSUKIMORI), "describe", "--tags", "--exact-match"])
        if method == util.PackageMethod.UV_TOOL and not cfg.get("editable"):
            dist = util.distribution(cfg.get("package", name))
            return self.uv_commits.get(dist) or self.uv_tools.get(dist)
        if method == util.PackageMethod.SCOOP:
            return scoop.installed_version(scoop.split_package(name, cfg)[1])
        return versions.recorded(name)


def look() -> Inventory:
    return Inventory(versions.uv_tools(), versions.uv_commits())
