"""`inv overrides.absorb`: take a user's own files out of a git repo of theirs.

The repo keeps them in one folder at its root, so it can hold anything else beside it:

    power-user-linux-setup/
      overrides.toml                    -> ~/.config/power-user-linux-setup/overrides.toml
      setup.lock                        -> ~/.config/power-user-linux-setup/setup.lock
      home/.config/wezterm/wezterm.lua  -> the version of that file this machine gets

All of them are optional. `home/` mirrors the home directory, and only a file that setup.toml seeds
through `config_files` is taken from it: this replaces the content of files PULSE already places, it is
not a way to place others. Such a file is kept under ~/.config/power-user-linux-setup/home/, from where
deploy.py seeds it instead of the repo's own, with the same care for one that was edited since.

The files are copied, and nothing remembers where from. Which repo it is, only the person knows, so it
is an argument every time and never a default.
"""

import difflib
import subprocess
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from invoke import Context, Exit, task

from . import deploy, lock, scoop, util

FOLDER = "power-user-linux-setup"


@dataclass(frozen=True)
class File:
    """One file of the source, and where it goes."""

    source: Path
    dest: Path


@contextmanager
def _checkout(source: str) -> Generator[Path]:
    """The source as a folder: itself, or a clone that is gone afterwards."""
    folder = Path(source).expanduser()
    if folder.is_dir():
        yield folder
        return
    if "://" not in source and "@" not in source:
        raise Exit(f"[overrides] {source} is neither a folder nor the address of a git repository")
    if util.current_platform() == util.Platform.WINDOWS:
        # On a new PC Scoop has just installed git, and this process's PATH is older than that.
        scoop.use_shims()
    with TemporaryDirectory(prefix="pulse-overrides-", ignore_cleanup_errors=True) as tmp:
        clone = Path(tmp) / "clone"
        # `--`, so that an address can never be read as an option.
        command = ["git", "clone", "--quiet", "--depth", "1", "--", source, str(clone)]
        if subprocess.run(command, check=False, stdin=subprocess.DEVNULL).returncode:
            raise Exit("[overrides] git could not clone it; its own message is above")
        yield clone


def _seeded() -> dict[Path, str]:
    """Every file setup.toml seeds on this machine -> its package."""
    return {m.path: name for name, cfg in util.named_packages().items() for m in deploy.config_file_entries(name, cfg)}


@contextmanager
def _as_if_taken(incoming: Path) -> Generator[None]:
    """Read the config as it will be with the source's overrides.toml in place, where it has one: that
    file can be what enables a package whose config file comes with it."""
    if not incoming.is_file() or incoming.is_symlink():
        yield
        return
    _check(File(incoming, util.OVERRIDES_PATH))
    own = util.OVERRIDES_PATH
    util.OVERRIDES_PATH = incoming
    util.load_overrides.cache_clear()
    try:
        yield
    finally:
        util.OVERRIDES_PATH = own
        util.load_overrides.cache_clear()


def _find(root: Path) -> tuple[list[File], list[str]]:
    """(the files to take, a line for each one that is not)."""
    base = root / FOLDER
    if not base.is_dir():
        raise Exit(f"[overrides] there is no {FOLDER}/ folder at the root of it; docs/configuration.md has the layout")
    single = {"overrides.toml": util.OVERRIDES_PATH, "setup.lock": util.LOCK_PATH}
    files: list[File] = []
    left: list[str] = []
    with _as_if_taken(base / "overrides.toml"):
        seeded = _seeded()
    for path in sorted(p for p in base.rglob("*") if p.is_file() or p.is_symlink()):
        inside = path.relative_to(base)
        name = inside.as_posix()
        # A link could point at anything on this machine, and its content would be copied.
        if not path.resolve().is_relative_to(base.resolve()) or path.is_symlink():
            left.append(f"{name}: a link, not a file")
        elif name in single:
            files.append(File(path, single[name]))
        elif inside.parts[0] == "home" and Path.home().joinpath(*inside.parts[1:]) in seeded:
            files.append(File(path, util.OWN_FILES.joinpath(*inside.parts[1:])))
        elif inside.parts[0] == "home":
            left.append(f"{name}: setup.toml seeds no such file on this machine")
        else:
            left.append(f"{name}: not one of the agreed places")
    return files, left


def _check(file: File) -> None:
    """Refuse a file that would break every later run, before anything is written."""
    text = file.source.read_bytes()
    if file.dest == util.LOCK_PATH:
        _ = lock.parse(text.decode("utf-8"), file.source)
    elif file.dest == util.OVERRIDES_PATH:
        try:
            _ = util.parse_toml(text.decode("utf-8"))
        except ValueError as error:
            raise Exit(f"[overrides] overrides.toml there is not valid TOML: {error}") from None


def _content(path: Path) -> bytes:
    # A checkout on Windows may have CRLF, which is no difference anybody made.
    return path.read_bytes().replace(b"\r\n", b"\n")


def _difference(file: File) -> str:
    try:
        old, new = (_content(p).decode("utf-8").splitlines(keepends=True) for p in (file.dest, file.source))
    except UnicodeDecodeError:
        return "  (not text, so the difference is not shown)"
    lines = difflib.unified_diff(old, new, fromfile=str(file.dest), tofile="the repo's")
    return "\n".join(f"  {line.rstrip()}" for line in lines)


def _take(file: File, *, yes: bool) -> bool:
    """Copy one file in, its difference shown first where one is there. False where it was kept."""
    if file.dest.is_file():
        if _content(file.dest) == _content(file.source):
            print(f"[overrides] {file.dest}: the same already")
            return True
        print(f"[overrides] {file.dest} differs:\n{_difference(file)}")
        if util.DRY_RUN:
            return True
        if not yes and not util.confirm(f"Replace {file.dest}?", default=False):
            print(f"[overrides] {file.dest}: kept as it is")
            return False
    if util.DRY_RUN:
        print(f"[overrides] would write {file.dest}")
        return True
    file.dest.parent.mkdir(parents=True, exist_ok=True)
    _ = file.dest.write_bytes(_content(file.source))
    print(f"[overrides] wrote {file.dest}")
    return True


def take_from(source: str, *, yes: bool = False) -> None:
    """Copy the agreed files in, and seed the config files among them. Stops the run where one was kept:
    going on would set the machine up from a mix nobody asked for."""
    yes = yes or util.ASSUME_YES
    with _checkout(source) as root:
        files, left = _find(root)
        for line in left:
            print(f"[overrides] left out: {line}")
        if not files:
            raise Exit(f"[overrides] {FOLDER}/ there has none of the agreed files")
        for file in files:
            _check(file)
        kept = [file.dest for file in files if not _take(file, yes=yes)]
    # Read once per run, and what they hold was just replaced.
    util.load_overrides.cache_clear()
    util.load_version_overrides.cache_clear()
    if kept:
        raise Exit(f"[overrides] {len(kept)} file(s) kept, so nothing further was done. --yes takes the repo's")
    if util.DRY_RUN:
        return
    enabled = util.enabled_packages()
    for path, name in _seeded().items():
        # Only a file whose folder or program is here: setup seeds the others with their package.
        if name in enabled and path.is_file() and deploy.own_file(path).is_file():
            for managed in deploy.config_file_entries(name, enabled[name]):
                if managed.path == path:
                    _ = deploy.deploy(managed)


@task(
    help={
        "source": "A folder, or the address of a git repository, with a power-user-linux-setup/ folder at its root.",
        "yes": "Replace files that differ without asking. The difference is still shown.",
    }
)
def absorb(_c: Context, source: str, yes: bool = False):
    """Take your own overrides.toml, setup.lock and config files from a git repo of yours, each at an agreed
    place in it (docs/configuration.md). Installs nothing: `inv sync` does, and
    `inv setup --overrides-from` does both on a new machine. PULSE_DRY_RUN=1 only shows.
    """
    take_from(source, yes=yes)
    print("[overrides] done. `inv sync` brings the machine in line with them")
