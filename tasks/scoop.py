"""Packages installed with Scoop on native Windows: `method = "scoop"`, in a section or in its
`windows` table.

Scoop is the package manager there for everything that does not update itself (docs/updating.md,
"Install channel rule"). It installs for the user alone and needs no admin.

It is a PowerShell program, and its own `scoop.cmd` starts PowerShell with `-ex unrestricted` on every
call. This calls the same script with `RemoteSigned`, the weakest policy Scoop accepts, because
endpoint security watches for the other one.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import cast

from invoke import Context, Exit, task

from . import deploy, receipts, util, versions, windows

_INSTALLER = "https://get.scoop.sh"
_REPO_ROOT = Path(__file__).parent.parent

# Where a bucket that Scoop does not know by name comes from.
_BUCKETS = {"tilt-dev": "https://github.com/tilt-dev/scoop-bucket"}


def root() -> Path:
    configured = os.environ.get("SCOOP")
    return Path(configured) if configured else Path.home() / "scoop"


def split_package(name: str, cfg: util.PackageConfig) -> tuple[str | None, str]:
    """(bucket, app) from `package = "main/ripgrep"`. The bucket is required: without one Scoop takes
    the app from whichever bucket has it first, so adding a bucket could change what is installed.
    A path to a package file in this repo, `config/scoop/<app>.json`, has no bucket."""
    package = cfg.get("package", "")
    if package.endswith(".json"):
        return None, Path(package).stem
    bucket, slash, app = package.partition("/")
    if not (bucket and slash and app):
        raise util.missing_fields(name, 'package ("bucket/app")')
    return bucket, app


def installed(app: str) -> bool:
    # Scoop's own record of the install, not the folder, which a failed install leaves behind. Newer
    # versions of Scoop write the first name, and what older ones installed keeps the second.
    current = root() / "apps" / app / "current"
    return any((current / record).is_file() for record in ("scoop-install.json", "install.json"))


def installed_version(app: str) -> str | None:
    """The version Scoop's current install of `app` says it is, or None."""
    manifest = root() / "apps" / app / "current"
    # Scoop keeps the app's manifest beside its install record, under the same two names.
    for name in ("scoop-manifest.json", "manifest.json"):
        if (manifest / name).is_file():
            return str(cast(dict[str, object], util.load_json(manifest / name)).get("version", "")) or None
    return None


def _script() -> Path:
    return root() / "apps" / "scoop" / "current" / "bin" / "scoop.ps1"


def _powershell(script: Path, *args: str) -> None:
    # A plain subprocess, not c.run: nothing here goes through cmd.exe, which invoke would start.
    command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File", str(script), *args]
    # Ours first: Python holds its output back when it isn't a terminal, and PowerShell doesn't.
    sys.stdout.flush()
    _ = subprocess.run(command, check=False, env=util.windows_powershell_env())


def _run(*args: str) -> None:
    before = windows.user_environment()
    _powershell(_script(), *args)
    windows.adopt_changes(before, windows.user_environment())


def _ensure_scoop() -> None:
    """Install Scoop with its own installer, for this user and without admin. It takes the newest
    version there is and checks no hash, which is how Scoop is published."""
    if _script().is_file():
        return
    print("[scoop] installing Scoop itself, from get.scoop.sh")
    with tempfile.TemporaryDirectory() as folder:
        installer = Path(folder) / "install-scoop.ps1"
        # Windows' own curl, which uses Windows' certificates and never Git's copy of either.
        curl = Path(os.environ["SYSTEMROOT"]) / "System32" / "curl.exe"
        _ = subprocess.run([str(curl), "-fsSL", "-o", str(installer), _INSTALLER], check=False)
        if installer.is_file():
            _powershell(installer)
    if not _script().is_file():
        raise Exit("[scoop] Scoop did not install; its own message is above")


def use_shims() -> None:
    """Put Scoop's commands on this process's PATH. Its installer changes the user's, which only
    programs started later see, and Scoop itself needs the git it has just installed."""
    shims = str(root() / "shims")
    if shims.lower() not in os.environ["PATH"].lower().split(os.pathsep):
        os.environ["PATH"] = shims + os.pathsep + os.environ["PATH"]


def _allow_local_scripts() -> None:
    """Let this user's own PowerShell run scripts that are on this PC, which a new Windows refuses.

    Scoop's commands and our `python.ps1` shims are such scripts. Only an undecided or `Restricted`
    policy changes, and one set by an organization always wins over it.
    """
    # Each read in the shell the user will use, not one started with a policy of its own.
    query = "if ((Get-ExecutionPolicy) -eq 'Restricted') { Set-ExecutionPolicy RemoteSigned -Scope CurrentUser -Force }"
    env = {k: v for k, v in util.windows_powershell_env().items() if k.upper() != "PSEXECUTIONPOLICYPREFERENCE"}
    command = ["powershell.exe", "-NoProfile", "-Command", query]
    if subprocess.run(command, check=False, env=env).returncode:
        print("[scoop] could not allow local scripts for this user; an organization's policy may forbid it")


def _ensure_bucket(bucket: str) -> None:
    folder = root() / "buckets" / bucket
    if folder.is_dir():
        return
    source = _BUCKETS.get(bucket)
    _run("bucket", "add", bucket, *([source] if source else []))
    if not folder.is_dir():
        raise Exit(f"[scoop] adding the bucket {bucket} failed; Scoop's own message is above")


def _install(name: str, cfg: util.PackageConfig, bucket: str | None, app: str) -> None:
    if bucket is None:
        wanted = str(_REPO_ROOT / cfg.get("package", ""))
    else:
        _ensure_bucket(bucket)
        wanted = f"{bucket}/{app}"
    print(f"[{name}] installing {wanted}")
    _run("install", wanted)
    # Checked on disk: Scoop's exit code is 0 for some failed installs.
    if not installed(app):
        raise Exit(f"[{name}] Scoop did not install {wanted}; its own message is above")
    if cfg.get("hold"):
        _run("hold", app)
    _ = receipts.take(name, cfg)


def _install_locked(name: str, cfg: util.PackageConfig, bucket: str, app: str, held: str) -> None:
    """A fresh install at the lock's version. Scoop keeps the address of an app's current version only
    and builds that of an older one, which does not work for every app. So where that fails the current
    one is installed: a missing tool is worse than a newer one, and it is said."""
    try:
        _install_version(name, cfg, bucket, app, held)
    except Exit as error:
        print(f"{error}\n[{name}] Scoop has no {held} any more, so this takes its current version instead")
        _install(name, cfg, bucket, app)


def refresh_buckets() -> None:
    """Fetch the buckets' newest versions, which Scoop installs from. Moves no app."""
    _run("update")


def uninstall(app: str) -> bool:
    _run("uninstall", app)
    return not installed(app)


def _fetched(app: str, version: str) -> bool:
    return any((Path(os.environ.get("SCOOP_CACHE") or root() / "cache")).glob(f"{app}#{version}#*"))


def _install_version(name: str, cfg: util.PackageConfig, bucket: str, app: str, wanted: str) -> None:
    """Put `app` at the version overrides.toml or the lock asks for, and hold a chosen one, so that
    `scoop update *` leaves it there."""
    _ensure_bucket(bucket)
    have = installed_version(app) if installed(app) else None
    if wanted == util.LATEST:
        if have is None:
            _install(name, cfg, bucket, app)
        else:
            _run("unhold", app)
            _run("update", app)
            if cfg.get("hold"):
                _run("hold", app)
    elif have != wanted:
        spec = f"{bucket}/{app}@{wanted}"
        if have is not None:
            # Scoop won't install over another version. Fetched first, so that a version that does
            # not exist costs nothing: after the uninstall there would be no app.
            _run("download", spec)
            if not _fetched(app, wanted):
                raise Exit(f"[{name}] Scoop could not fetch {spec}; {have} is left installed")
            _run("uninstall", app)
        print(f"[{name}] installing {spec}")
        _run("install", spec)
        if installed_version(app) != wanted:
            raise Exit(f"[{name}] Scoop did not install {spec}; its own message is above")
        _run("hold", app)
        if have is None:
            _ = receipts.take(name, cfg)
    else:
        print(f"[{name}] already at {wanted}")
        _run("hold", app)
    if version := installed_version(app):
        versions.record(name, version)


def _install_declared(name: str, cfg: util.PackageConfig, bucket: str | None, app: str) -> None:
    """One package, at the version an override asks for, else the lock's where it is missing."""
    # [packages.node] is Node's version, which node.install sets, and never fnm's.
    versioned = bucket is not None and name != versions.NODE
    if versioned and (wanted := versions.asked(name)):
        _install_version(name, cfg, bucket, app, wanted)
        return
    if installed(app):
        print(f"[{name}] already installed")
        return
    if versioned and (held := versions.locked(name)):
        _install_locked(name, cfg, bucket, app, held)
    else:
        _install(name, cfg, bucket, app)
    if version := installed_version(app):
        versions.record(name, version)


@task(help={"name": "Install this one package only"})
def install_packages(c: Context, name: str | None = None):
    """Install every package declared for Scoop, on native Windows, and Scoop itself. Skips what is there."""
    if util.current_platform() != util.Platform.WINDOWS:
        raise Exit("[scoop] runs on native Windows only")
    if util.DRY_RUN:
        print(f"[scoop] {util.ok_label(_script().is_file())}  ({_script()})")
    else:
        _allow_local_scripts()
        _ensure_scoop()
        use_shims()
    packages = util.packages_by_method(util.PackageMethod.SCOOP)
    if name is not None:
        if name not in packages:
            raise Exit(f"[scoop] no package called {name} is declared for Scoop")
        packages = {name: packages[name]}
    for name, cfg in packages.items():
        bucket, app = split_package(name, cfg)
        if util.DRY_RUN:
            print(f"[{name}] {util.ok_label(installed(app))}  ({cfg.get('package')})")
            continue
        _install_declared(name, cfg, bucket, app)
        deploy.apply_config_files(name, cfg)
