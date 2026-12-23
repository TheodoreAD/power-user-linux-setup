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
from pathlib import Path

from invoke import Context, Exit, task

from . import deploy, util

# Where a bucket that Scoop does not know by name comes from.
_BUCKETS = {"tilt-dev": "https://github.com/tilt-dev/scoop-bucket"}


def root() -> Path:
    configured = os.environ.get("SCOOP")
    return Path(configured) if configured else Path.home() / "scoop"


def split_package(name: str, cfg: util.PackageConfig) -> tuple[str, str]:
    """(bucket, app) from `package = "main/ripgrep"`. The bucket is required: without one Scoop takes
    the app from whichever bucket has it first, so adding a bucket could change what is installed."""
    bucket, slash, app = cfg.get("package", "").partition("/")
    if not (bucket and slash and app):
        raise util.missing_fields(name, 'package ("bucket/app")')
    return bucket, app


def installed(app: str) -> bool:
    # Scoop's own record of the install, not the folder, which a failed install leaves behind. Newer
    # versions of Scoop write the first name, and what older ones installed keeps the second.
    current = root() / "apps" / app / "current"
    return any((current / record).is_file() for record in ("scoop-install.json", "install.json"))


def _run(*args: str) -> None:
    script = root() / "apps" / "scoop" / "current" / "bin" / "scoop.ps1"
    if not script.is_file():
        raise Exit(f"[scoop] Scoop is not installed: {script} does not exist")
    # A plain subprocess, not c.run: nothing here goes through cmd.exe, which invoke would start.
    command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File", str(script), *args]
    _ = subprocess.run(command, check=False, env=util.windows_powershell_env())


def _ensure_bucket(bucket: str) -> None:
    folder = root() / "buckets" / bucket
    if folder.is_dir():
        return
    source = _BUCKETS.get(bucket)
    _run("bucket", "add", bucket, *([source] if source else []))
    if not folder.is_dir():
        raise Exit(f"[scoop] adding the bucket {bucket} failed; Scoop's own message is above")


@task
def install_packages(c: Context):
    """Install every package declared for Scoop, on native Windows. Skips what is installed."""
    if util.current_platform() != util.Platform.WINDOWS:
        raise Exit("[scoop] runs on native Windows only")
    for name, cfg in util.packages_by_method(util.PackageMethod.SCOOP).items():
        bucket, app = split_package(name, cfg)
        if util.DRY_RUN:
            print(f"[{name}] {util.ok_label(installed(app))}  ({bucket}/{app})")
            continue
        if installed(app):
            print(f"[{name}] already installed")
        else:
            _ensure_bucket(bucket)
            print(f"[{name}] installing {bucket}/{app}")
            _run("install", f"{bucket}/{app}")
            # Checked on disk: Scoop's exit code is 0 for some failed installs.
            if not installed(app):
                raise Exit(f"[{name}] Scoop did not install {bucket}/{app}; its own message is above")
        deploy.apply_config_files(name, cfg)
