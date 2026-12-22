"""Herdr desktop app: the Estro layout and the mods it is built from.

`[packages.herdr-app]` installs the app and seeds its settings; this adds what the app has no
installer for, on Linux and Windows alike: the layout, the themes and the tsukimori mods, from a
release of https://github.com/TheodoreAD/herdr-tsukimori, and the upstream mods the layout names,
from the commits `docs/herdr.md` records as security-reviewed. `docs/herdr.md` is the page for a
person. The mods themselves are written, tested and released in herdr-tsukimori, never here.

A mod is JavaScript that runs with the user's access, so every source is pinned to a commit, never a
branch. Bump a pin only after reviewing the diff, and change the page alongside it.

Not part of `inv setup`: the mods folder exists only once the app has started, which a setup run
cannot do for you, and a fresh install of the mods wants a person watching the first launch.
"""

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from typing import cast

from invoke import Context, task
from invoke.exceptions import Exit

from . import deploy

_REPO_ROOT = Path(__file__).parent.parent
APP_HOME = Path.home() / ".config" / "herdr-app"
MODS_DIR = APP_HOME / "mods"


@dataclass(frozen=True)
class _Source:
    repo: str
    commit: str
    mods: tuple[str, ...]  # each a path inside the repo whose last part is the mod's folder name


_MUNZA = _Source(
    repo="https://github.com/munza/herdr-mods",
    commit="35425e69d48523e8d90cfb7611524b0af8827e24",
    mods=(
        "better-icons/mods/better-icons",
        "better-files/mods/better-files",
        "better-changes/mods/better-changes",
        "better-config/mods/better-config",
    ),
)
_ISSUES = _Source(
    repo="https://github.com/jankeesvw/herdr-issues",
    commit="15ffaad00d37efe17ef952109a3198fe299ecb67",
    mods=("mods/issues",),
)
_SOURCES = (_MUNZA, _ISSUES)

# Branch PR is the one mod with a build step: its own Go program compiles a helper and installs the
# mod folder itself, refusing if one is already there. It uses no third-party Go modules.
_BRANCH_PR = "branch-pr"
_BRANCH_PR_HELPER = "branch-pr/helper"

_TSUKIMORI_REPO = "https://github.com/TheodoreAD/herdr-tsukimori"
_TSUKIMORI_TAG = "v0.1.0"
_TSUKIMORI_COMMIT = "7ec04b3b9e3280070fbf664b0ac1ef5251177de9"
# Kept, not a temporary clone: `deploy.status`, `home.list-claims` and `deploy.prune` compare the
# deployed files to it, so they need it between two installs.
TSUKIMORI = Path.home() / ".local" / "share" / "herdr-tsukimori"

# How the clones and patches below write lines, whatever this machine's git is set to.
_MOD_ATTRIBUTES = "config/herdr-app/mods-gitattributes"

# From here on, paths inside the checkout of herdr-tsukimori.
_APP_FILES = "config/herdr-app"
# Added to a mod that lacks them, however long ago it was installed.
_ADDED_PATCHES = (
    # Agent states as forest spirits: the patch swaps the mod's marks for `shared/creature.js`.
    ("better-changes", f"{_APP_FILES}/patches/better-changes-creatures.patch"),
)
# Where `shared/creature.js` is copied to as `views/creature.js` on deploy: a mod that is patched to
# import it, and the tsukimori sidebar, which imports it as written.
_CREATURE_JS = f"{_APP_FILES}/shared/creature.js"
_CREATURE_MODS = ("better-changes", "tsukimori-sidebar")
# Better Changes draws every changed file at once and Herdr interrupts a slow render, so a repo
# with a few hundred changes hangs the panel; 100 is the README's value.
_CHANGES_FILE_LIMIT = 100
_CHECK_SECONDS = 30
_CHECK_ATTEMPTS = 3


def mod_names() -> list[str]:
    """Every mod folder this task installs, in install order."""
    return [Path(path).name for source in _SOURCES for path in source.mods] + [_BRANCH_PR]


def tsukimori_mod_names() -> list[str]:
    """The mods the installed release of herdr-tsukimori has; none before the first install."""
    return sorted(p.parent.name for p in (TSUKIMORI / _APP_FILES / "mods").glob("*/mod.json"))


def _managed(path: Path, source: Path, mechanism: deploy.Mechanism = deploy.Mechanism.MANAGED_FILE) -> deploy.Managed:
    return deploy.Managed(path=path, package="herdr-app", source=str(source), mechanism=mechanism)


def managed_files() -> list[deploy.Managed]:
    """The Estro layout and its Issues icon, the themes, every file of the tsukimori mods, and the
    shared spirit copied into each mod that draws one, all from the checkout of the pinned release.

    The layout is CONFIG_FILE, so seeded rather than owned: a layout is something a person
    rearranges in the app, and an edit made there is theirs to keep, not drift to report. A machine
    that already has it therefore keeps its copy when the source changes; delete
    `layouts/estro.json` and re-run to take the new one. The themes and mods are MANAGED_FILE: a new
    release redeploys them, and a hand edit is shown before it is overwritten. Not `config_files` on
    the package, because a declared destination is one `inv verify.all` requires after every setup,
    and these exist only once somebody has run this task.

    Without the checkout the answer is what the last install recorded, not nothing: `deploy.prune`
    deletes a recorded file nobody declares, and a machine that installed the mods while they were
    still part of this repo has no checkout until `install-mods` runs again.
    """
    files = TSUKIMORI / _APP_FILES
    if not files.is_dir():
        return _recorded_files()
    layouts = [
        _managed(APP_HOME / "layouts" / name, files / "layouts" / name, deploy.Mechanism.CONFIG_FILE)
        for name in ("estro.json", "estro-issues.svg")
    ]
    themes = [_managed(APP_HOME / "themes" / f.name, f) for f in sorted((files / "themes").glob("*.json"))]
    mods = [
        _managed(MODS_DIR / file.relative_to(files / "mods"), file)
        for name in tsukimori_mod_names()
        for file in sorted((files / "mods" / name).rglob("*"))
        if file.is_file()
    ]
    shared = [_managed(MODS_DIR / mod / "views" / "creature.js", TSUKIMORI / _CREATURE_JS) for mod in _CREATURE_MODS]
    return layouts + themes + mods + shared


def _recorded_files() -> list[deploy.Managed]:
    folders = [APP_HOME / name for name in ("layouts", "themes", "mods")]
    return [
        deploy.Managed(
            path=Path(path),
            package="herdr-app",
            source=entry["source"],
            mechanism=deploy.Mechanism(entry["mechanism"]),
        )
        for path, entry in deploy.load_manifest().items()
        if entry["package"] == "herdr-app" and any(Path(path).is_relative_to(folder) for folder in folders)
    ]


def _limit_changes(mod_json: Path) -> None:
    manifest = cast(dict[str, object], json.loads(mod_json.read_text(encoding="utf-8")))
    settings = cast(dict[str, object], manifest.setdefault("settings", {}))
    limits = cast(dict[str, object], settings.setdefault("limits", {}))
    limits["files"] = _CHANGES_FILE_LIMIT
    _ = mod_json.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


def _git() -> str:
    """`git` for cloning and patching upstream mods, with this repo's line-ending attributes."""
    return f"git -c core.attributesFile={_REPO_ROOT / _MOD_ATTRIBUTES}"


def _add_patch(c: Context, mod: str, patch: str) -> None:
    """Apply `patch` to an installed mod unless it already carries it, fresh copy or not, so a patch
    added here reaches a machine that has the mod. A folder the patch does not fit is left alone."""
    git = f"{_git()} -C {MODS_DIR / mod} apply"
    path = TSUKIMORI / patch
    env = {"GIT_CEILING_DIRECTORIES": str(MODS_DIR)}

    def fits(options: str) -> bool:
        result = c.run(f"{git} {options} --check {path}", env=env, warn=True, hide=True)
        return bool(result and result.ok)

    if fits("--reverse"):
        return
    if fits(""):
        c.run(f"{git} {path}", env=env)
    else:
        print(f"[herdr] {mod}: differs from the reviewed copy, so {Path(patch).name} is not applied —")
        print(f"[herdr]   delete {MODS_DIR / mod} and re-run to add it")


def _add_patches(c: Context) -> None:
    for mod, patch in _ADDED_PATCHES:
        _add_patch(c, mod, patch)


def _check(mod: Path) -> None:
    """Ask `herdr-app check` whether a mod loads, which takes it about a second.

    On Windows a check now and then says nothing and does not end, whichever mod it was given (seen four
    times on 2026-12-22; the cause was not found, and the same check answers when started again). Even
    killed, such a process can take minutes to go. So it is started again, and its output goes to a file:
    a pipe would be held open until the dead one is gone. A mod that got no answer is named, not refused,
    because it is in place and Herdr says itself what it cannot load.

    `interrupted` is asked for again too: Herdr cuts a render off at about 50 ms of wall clock, which a
    busy machine does to any mod. One that is too slow by itself is cut off every time."""
    for attempt in range(1, _CHECK_ATTEMPTS + 1):
        # Not a `with`: the folder cannot be removed while a killed check still holds its file.
        said = Path(mkdtemp(prefix="pulse-herdr-check-")) / "said.txt"
        with said.open("wb") as sink:
            process = subprocess.Popen(["herdr-app", "check", str(mod)], stdout=sink, stderr=sink)
        try:
            code = process.wait(timeout=_CHECK_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            continue
        answer = said.read_text(encoding="utf-8", errors="replace").strip()
        shutil.rmtree(said.parent, ignore_errors=True)
        if code != 0 and answer.startswith("interrupted") and attempt < _CHECK_ATTEMPTS:
            continue
        if code != 0:
            raise Exit(f"[herdr] {mod.name}: herdr-app check refuses it\n{answer}")
        print(f"[herdr] {mod.name}: checked")
        return
    print(f"[herdr] {mod.name}: installed, but herdr-app check gave no answer; see `herdr-app status`")


def _take_release(c: Context) -> None:
    """Put the checkout of herdr-tsukimori at the pinned release, cloning it the first time.

    The commit is what is installed; the tag is its readable name, and one that points elsewhere is a
    release somebody moved, which is refused rather than installed."""
    if not TSUKIMORI.exists():
        TSUKIMORI.parent.mkdir(parents=True, exist_ok=True)
        c.run(f"git clone --quiet --no-checkout {_TSUKIMORI_REPO} {TSUKIMORI}")
    git = f"git -C {TSUKIMORI}"
    origin = c.run(f"{git} remote get-url origin", hide=True, warn=True)
    if not origin or origin.stdout.strip() != _TSUKIMORI_REPO:
        raise Exit(f"[herdr] {TSUKIMORI} is not a clone of {_TSUKIMORI_REPO}; move it away and re-run")
    c.run(f"{git} fetch --quiet origin tag {_TSUKIMORI_TAG}")
    tagged = c.run(f"{git} rev-list -n 1 {_TSUKIMORI_TAG}", hide=True).stdout.strip()
    if tagged != _TSUKIMORI_COMMIT:
        raise Exit(f"[herdr] {_TSUKIMORI_TAG} is {tagged}, not the reviewed {_TSUKIMORI_COMMIT}; nothing installed")
    # Fails, and changes nothing, on a checkout somebody edited.
    c.run(f"{git} -c advice.detachedHead=false checkout --quiet --detach {_TSUKIMORI_COMMIT}")


@task
def install_mods(c: Context):
    """Install the Estro layout, its mods and the tsukimori themes into Herdr.

    The layout, the themes and the tsukimori mods come from the pinned release of herdr-tsukimori and
    are updated on every run, with the spirit copied in beside the views that draw it. Upstream mods
    come from the reviewed commits. Start Herdr once first, so it creates its config
    folder. Never replaces an upstream mod that is already there: delete that mod's folder to
    reinstall it. Better Changes shows agent states as forest spirits, patched in if not there yet.
    Afterwards, switch to the layout with `herdr-app do layout.switch '{"name":"estro"}'`.
    """
    if not MODS_DIR.is_dir():
        raise Exit(f"[herdr] {MODS_DIR} does not exist — start Herdr once so it creates it, then re-run")
    _take_release(c)
    fresh: list[str] = []
    with TemporaryDirectory(prefix="pulse-herdr-") as tmp:
        for source in _SOURCES:
            clone = Path(tmp) / source.repo.rsplit("/", 1)[-1]
            c.run(f"{_git()} clone --quiet {source.repo} {clone}")
            c.run(f"{_git()} -C {clone} checkout --quiet {source.commit}")
            for path in source.mods:
                dst = MODS_DIR / Path(path).name
                if dst.exists():
                    print(f"[herdr] {dst.name}: already installed, left alone")
                    continue
                shutil.copytree(clone / path, dst, symlinks=True)
                fresh.append(dst.name)
                print(f"[herdr] {dst.name}: installed")
        if (MODS_DIR / _BRANCH_PR).exists():
            print(f"[herdr] {_BRANCH_PR}: already installed, left alone")
        else:
            # GOTOOLCHAIN=local: never let `go` download a toolchain other than the installed one.
            c.run(f"go -C {Path(tmp) / 'herdr-mods' / _BRANCH_PR_HELPER} run ./install", env={"GOTOOLCHAIN": "local"})
            fresh.append(_BRANCH_PR)

    # Only on a copy made just now: a folder left alone may already carry a person's own limit.
    if "better-changes" in fresh:
        _limit_changes(MODS_DIR / "better-changes" / "mod.json")

    for managed in managed_files():
        managed.path.parent.mkdir(parents=True, exist_ok=True)
        deploy.deploy(managed)
    # After the deploy: the patched mod imports the spirit deployed above, and Herdr reloads on each write.
    _add_patches(c)
    for name in [*mod_names(), *tsukimori_mod_names()]:
        _check(MODS_DIR / name)
    print("""[herdr] done — switch to it with: herdr-app do layout.switch '{"name":"estro"}'""")
