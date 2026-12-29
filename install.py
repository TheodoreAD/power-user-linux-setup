"""Set up a Windows PC with PULSE, without admin. The counterpart of install.sh, which is for Linux.

Paste into PowerShell. It needs only what Windows brings (curl.exe and tar.exe) and python.org's
signed Python, unpacked into your own folder:

    cd $HOME
    mkdir -Force .local\\share\\python\\3.14
    curl.exe -fsSLO https://www.python.org/ftp/python/3.14.10/python-3.14.10-amd64.zip
    tar.exe -xf python-3.14.10-amd64.zip -C .local\\share\\python\\3.14
    curl.exe -fsSLO https://raw.githubusercontent.com/TheodoreAD/power-user-linux-setup/stable/install.py
    .local\\share\\python\\3.14\\python.exe install.py

It installs Scoop and Git, clones this repo to ~/.local/share/power-user-linux-setup and runs
`inv setup` there. Keep both folders: the installed tools run on that Python, and `spowse` reads
that clone.

Standard library only, and it imports nothing from this repo: it runs before there is a clone.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import TypedDict, cast

REPO = "https://github.com/TheodoreAD/power-user-linux-setup"
CLONE = Path.home() / ".local" / "share" / "power-user-linux-setup"
INVOKE_INDEX = "https://pypi.org/pypi/invoke/json"


class _File(TypedDict):
    packagetype: str
    url: str
    digests: dict[str, str]


class _Index(TypedDict):
    urls: list[_File]


def download(url: str, dest: Path) -> None:
    # Windows' own curl: it uses Windows' certificates and proxy, which Python's urllib may not.
    curl = Path(os.environ["SYSTEMROOT"]) / "System32" / "curl.exe"
    if subprocess.run([str(curl), "-fsSL", "--retry", "3", "-o", str(dest), url], check=False).returncode:
        sys.exit(f"install.py: downloading {url} failed; curl's own message is above")


def fetch_invoke(folder: Path) -> Path:
    """Unpack invoke, which runs this repo's tasks, and return the folder to put on PYTHONPATH."""
    index_file = folder / "invoke.json"
    download(INVOKE_INDEX, index_file)
    index = cast(_Index, json.loads(index_file.read_text(encoding="utf-8")))
    wheel = next(f for f in index["urls"] if f["packagetype"] == "bdist_wheel")
    archive = folder / "invoke.whl"
    download(wheel["url"], archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != wheel["digests"]["sha256"]:
        sys.exit("install.py: the invoke package failed its checksum; run this again")
    unpacked = folder / "invoke"
    with zipfile.ZipFile(archive) as z:
        z.extractall(unpacked)
    return unpacked


def fetch_source(ref: str, folder: Path) -> Path:
    """This repo as a plain archive, for the steps that come before there is a git to clone with."""
    archive = folder / "source.zip"
    download(f"{REPO}/archive/{ref}.zip", archive)
    unpacked = folder / "source"
    with zipfile.ZipFile(archive) as z:
        z.extractall(unpacked)
    (root,) = unpacked.iterdir()
    return root


def is_checkout(folder: Path) -> bool:
    return (folder / ".git").is_dir() and (folder / "setup.toml").is_file()


def invoke(task: list[str], cwd: Path, environment: dict[str, str]) -> None:
    done = subprocess.run([sys.executable, "-m", "invoke", *task], cwd=cwd, env=environment, check=False)
    if done.returncode:
        sys.exit(f"install.py: `inv {' '.join(task)}` failed; run this again once the cause above is fixed")


def main() -> None:
    parser = argparse.ArgumentParser(description="Set up a Windows PC with PULSE, without admin.")
    _ = parser.add_argument("--ref", default="stable", help="tag or branch to install (default: stable)")
    _ = parser.add_argument("--repo", default=REPO, help="clone from somewhere else, a git bundle included")
    _ = parser.add_argument("--source", type=Path, help="an unpacked copy of this repo to install Git from")
    _ = parser.add_argument(
        "--overrides-from",
        help="a folder or git repository of yours with a power-user-linux-setup/ folder: your overrides.toml, "
        "setup.lock and config files are taken from there first",
    )
    _ = parser.add_argument("--yes", action="store_true", help="don't ask before starting")
    args = parser.parse_args()
    ref, repo = cast(str, args.ref), cast(str, args.repo)
    source, yes = cast("Path | None", args.source), cast(bool, args.yes)
    own = cast("str | None", args.overrides_from)
    # A folder as an absolute path, since setup runs in the clone.
    setup = ["setup", f"--overrides-from={Path(own).resolve() if Path(own).is_dir() else own}"] if own else ["setup"]

    if sys.platform != "win32":
        sys.exit("install.py: this is for Windows; on Linux use install.sh")
    if CLONE.exists() and not is_checkout(CLONE):
        sys.exit(f"install.py: {CLONE} exists and is not a clone of this repo; move it away first")
    if not yes:
        print("This installs Scoop, command-line tools and dotfiles into your own folders. No admin is needed.")
        try:
            answer = input("Go on? [Y/n] ")
        except EOFError:
            sys.exit("\ninstall.py: there is nobody to ask; pass --yes")
        if answer.strip().lower().startswith("n"):
            return

    # Output of the programs started here would otherwise come before ours in a log.
    # UTF-8, because the tasks print characters the machine's own code page may not have.
    environment = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1"}
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as scratch:
        folder = Path(scratch)
        environment["PYTHONPATH"] = str(fetch_invoke(folder))
        if CLONE.exists():
            print(f"Using the clone already at {CLONE}, as it is.", flush=True)
        else:
            invoke(["scoop.install-packages", "--name", "git"], source or fetch_source(ref, folder), environment)
            git = Path(os.environ.get("SCOOP", Path.home() / "scoop")) / "shims" / "git.exe"
            CLONE.parent.mkdir(parents=True, exist_ok=True)
            clone = [str(git), "clone", "--branch", ref, "--depth", "1", repo, str(CLONE)]
            if subprocess.run(clone, check=False).returncode:
                sys.exit("install.py: cloning failed; git's own message is above")
        invoke(setup, CLONE, environment)
    print("\nDone. Open a new terminal: `spowse --list` shows what this can do from now on.")


if __name__ == "__main__":
    main()
