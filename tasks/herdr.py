"""Herdr desktop app: the Estro layout and the mods it is built from.

`[packages.herdr-app]` installs the app and seeds its settings; this adds what the app has no
installer for, on Linux and Windows alike: the layout, icon and patches in
`config/herdr-app/`, and this repo's own mods in `config/herdr-app/mods/`. `docs/herdr.md` is the
page for a person. It all came from win-configs' `herdr/` (first copied from 4ddc4a4, 2026-11-25),
which now points here: plans/2026-11-28-herdr-moves-here-from-win-configs.md.

The mods are third-party JavaScript running with the user's access, so they come from the two
commits `docs/herdr.md` records as security-reviewed, never from a branch. Bump a pin
only after reviewing the diff, and change the README alongside it so both machines agree.

Not part of `inv setup`: the mods folder exists only once the app has started, which a setup run
cannot do for you, and a fresh install of the mods wants a person watching the first launch.
"""

import json
import re
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from invoke import Context, task
from invoke.exceptions import Exit

from . import creature_font, deploy, herdr_preview, herdr_shared, util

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
        "better-sidebar/mods/better-sidebar",
        "better-tabs/mods/better-tabs",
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

_MOD_ATTRIBUTES = "config/herdr-app/mods-gitattributes"
# Project grouping in the sidebar: the patch wires it in, and the files it imports are under
# `config/herdr-app/additions/<mod>/`, so they are readable, testable and redeployed when changed.
_SIDEBAR_PATCH = "config/herdr-app/patches/better-sidebar-projects.patch"
# Which panel each space had open, found by folder too, so it survives the new ids a reboot brings.
_PANELS_PATCH = "config/herdr-app/patches/better-tabs-panel-memory.patch"
# Added to a mod that lacks them, however long ago it was installed.
_ADDED_PATCHES = (
    ("better-sidebar", _SIDEBAR_PATCH),
    ("better-tabs", _PANELS_PATCH),
    # Agent states as forest spirits: each patch swaps the mod's marks for `shared/creature.js`.
    ("better-sidebar", "config/herdr-app/patches/better-sidebar-creatures.patch"),
    # A space's name on its colour, where upstream draws a square with its initial.
    ("better-sidebar", "config/herdr-app/patches/better-sidebar-names.patch"),
    ("better-tabs", "config/herdr-app/patches/better-tabs-creatures.patch"),
    # The sidebar lists every tab, so the Estro layout draws none in the bar (`tabs: false` in its props).
    ("better-tabs", "config/herdr-app/patches/better-tabs-no-strip.patch"),
    ("better-changes", "config/herdr-app/patches/better-changes-creatures.patch"),
)
_CREATURE_JS = "config/herdr-app/shared/creature.js"
_CREATURE_MODS = ("better-sidebar", "better-tabs", "better-changes")
# The spirits' pixel maps, and the font `render-creatures` builds from them for the mods.
_CREATURE_MAPS = "config/herdr-app/creatures.txt"
# Herdr loads a font file once: a changed font shows after it restarts.
_CREATURE_FONT = "config/herdr-app/mods/tsukimori-forest/fonts/tsukimori-spirits.ttf"
# Better Changes draws every changed file at once and Herdr interrupts a slow render, so a repo
# with a few hundred changes hangs the panel; 100 is the README's value.
_CHANGES_FILE_LIMIT = 100


def mod_names() -> list[str]:
    """Every mod folder this task installs, in install order."""
    return [Path(path).name for source in _SOURCES for path in source.mods] + [_BRANCH_PR]


_OWN_MODS_DIR = _REPO_ROOT / "config" / "herdr-app" / "mods"
# This repo's own colour themes; Settings → Look lists whatever is in Herdr's `themes/`.
_THEMES = "config/herdr-app/themes"


def own_mod_names() -> list[str]:
    """This repo's own mods (`config/herdr-app/mods/<name>/`), reviewed here rather than pinned."""
    return sorted(p.name for p in _OWN_MODS_DIR.iterdir() if (p / "mod.json").is_file())


def managed_files() -> list[deploy.Managed]:
    """The Estro layout and its Issues icon, this repo's themes, every file of its own mods, and the
    files it adds to upstream mods.

    The layout is CONFIG_FILE, so seeded rather than owned: a layout is something a person
    rearranges in the app, and an edit made there is theirs to keep, not drift to report. A machine
    that already has it therefore keeps its copy when the source changes; delete
    `layouts/estro.json` and re-run to take the new one. The themes and own mods are MANAGED_FILE:
    this repo is their source, so a changed source redeploys them, and a hand edit is shown before
    it is overwritten. Not `config_files` on the package, because a declared destination is one
    `inv verify.all` requires after every setup, and these exist only once somebody has run this
    task.
    """
    layouts = [
        deploy.Managed(
            path=APP_HOME / "layouts" / name,
            package="herdr-app",
            source=f"config/herdr-app/layouts/{name}",
            mechanism=deploy.Mechanism.CONFIG_FILE,
        )
        for name in ("estro.json", "estro-issues.svg")
    ]
    themes = [
        deploy.Managed(
            path=APP_HOME / "themes" / file.name,
            package="herdr-app",
            source=file.relative_to(_REPO_ROOT).as_posix(),
            mechanism=deploy.Mechanism.MANAGED_FILE,
        )
        for file in sorted((_REPO_ROOT / _THEMES).glob("*.json"))
    ]
    own = [
        deploy.Managed(
            path=MODS_DIR / file.relative_to(_OWN_MODS_DIR),
            package="herdr-app",
            source=file.relative_to(_REPO_ROOT).as_posix(),
            mechanism=deploy.Mechanism.MANAGED_FILE,
        )
        for name in own_mod_names()
        for file in sorted((_OWN_MODS_DIR / name).rglob("*"))
        if file.is_file() and "__pycache__" not in file.parts
    ]
    shared = [
        deploy.Managed(
            path=MODS_DIR / mod / "views" / "creature.js",
            package="herdr-app",
            source=_CREATURE_JS,
            mechanism=deploy.Mechanism.MANAGED_FILE,
        )
        for mod in _CREATURE_MODS
    ]
    additions = _REPO_ROOT / "config" / "herdr-app" / "additions"
    added = [
        deploy.Managed(
            path=MODS_DIR / file.relative_to(additions),
            package="herdr-app",
            source=file.relative_to(_REPO_ROOT).as_posix(),
            mechanism=deploy.Mechanism.MANAGED_FILE,
        )
        for file in sorted(additions.rglob("*"))
        if file.is_file()
    ]
    return layouts + themes + own + added + shared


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
    path = _REPO_ROOT / patch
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


@util.dev_only
@task
def render_creatures(c: Context):
    """Rebuild the font Herdr draws agent states with, from the creatures' pixel maps."""
    font = _REPO_ROOT / _CREATURE_FONT
    font.parent.mkdir(parents=True, exist_ok=True)
    _ = font.write_bytes(creature_font.build((_REPO_ROOT / _CREATURE_MAPS).read_text(encoding="utf-8")))
    print(f"[herdr] wrote {_CREATURE_FONT}")


# --- working on a mod of this repo's ----------------------------------------------------------


@task
@util.dev_only
def sync_shared(_c: Context):
    """Write the copies of `config/herdr-app/shared/` that each mod of this repo's holds.

    A mod cannot import outside its own folder, so code two mods need is copied into each, under
    `mods/<mod>/shared/`, as `shared/manifest.toml` lists. Edit the source, run this, and commit
    the copies with it: `tests/unit/test_herdr_shared.py` (part of `inv quality.precommit`) fails on
    a copy that differs. A standalone command, never run by the gate itself.
    """
    try:
        changed = herdr_shared.sync()
    except ValueError as error:
        raise Exit(f"[herdr] {error}") from error
    for path in changed:
        what = "wrote" if path.is_file() else "removed"
        print(f"[herdr] {what} {path.relative_to(_REPO_ROOT).as_posix()}")
    print(f"[herdr] {len(changed)} copies changed" if changed else "[herdr] every copy matches its source")


@task(help={"mod": "a folder under config/herdr-app/mods"})
@util.dev_only
def reload_mod(c: Context, mod: str = "session-panel"):
    """Put one mod of this repo's into the running Herdr and say whether it loads.

    The quick half of `install-mods`: no upstream clones. Herdr reloads a mod as its files are
    written. Prints the check's answer and the window's errors.
    """
    files = [m for m in managed_files() if m.path.is_relative_to(MODS_DIR / mod)]
    if not files:
        raise Exit(f"[herdr] no mod of this repo's is called {mod}")
    for managed in files:
        managed.path.parent.mkdir(parents=True, exist_ok=True)
        deploy.deploy(managed)
    checked = c.run(f"herdr-app check {MODS_DIR / mod}", hide=True, warn=True)
    status = c.run("herdr-app status", hide=True, warn=True)
    print(f"[herdr] check: {(checked.stdout + checked.stderr).strip() or checked.exited}")
    print(f"[herdr] errors: {json.loads(status.stdout)['errors'] if status.ok else status.stderr.strip()}")


@task(
    iterable=["click"],
    help={
        "transcript": "a Claude Code transcript; the newest one of this checkout when left out",
        "click": "the id of something to click, or its start; repeatable, in order",
        "status": "the agent's state: working, blocked, done or idle",
        "ids": "show what can be clicked, by id",
    },
)
@util.dev_only
def outline(_c: Context, transcript: str = "", click: list[str] | None = None, status: str = "idle", ids: bool = False):
    """Print what the session panel shows for a real session, as text, without a Herdr window."""
    if not transcript:
        folder = Path.home() / ".claude" / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(_REPO_ROOT))
        found = max(folder.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, default=None)
        if found is None:
            raise Exit(f"[herdr] no transcript under {folder}; give --transcript")
        transcript = str(found)
    steps: list[herdr_preview.Step] = [{"click": each} for each in click or []]
    with TemporaryDirectory(prefix="pulse-herdr-") as tmp:
        screen = herdr_preview.render(
            Path(tmp), Path(transcript), [*steps, {"outline": True}], status=status, hide_ids=not ids
        )
    sys.stdout.buffer.write((screen["outlines"][0] + "\n").encode("utf-8"))
    print(f"[herdr] {screen['elements']} elements; unknown methods: {screen['unknown'] or 'none'}")
    if screen["missing"]:
        print(f"[herdr] nothing to click at: {', '.join(screen['missing'])}")


@task(
    help={
        "region": "window, panel, sidebar, forest, or left,top,right,bottom as fractions",
        "width": "scale down to this many pixels wide",
        "out": "where to write the picture",
    }
)
@util.dev_only
def shot(c: Context, region: str = "panel", width: int = 900, out: str = "herdr-shot.png"):
    """Picture one part of the running Herdr window, small enough to look at cheaply."""
    target = Path(out).resolve()
    with TemporaryDirectory(prefix="pulse-herdr-") as tmp:
        whole = Path(tmp) / "window.png"
        c.run(f'herdr-app shot "{whole}"', hide=True)
        script = _REPO_ROOT / "tasks" / "herdr_crop.py"
        c.run(f'uv run --no-project --with pillow python "{script}" "{whole}" "{target}" {region} {width}')


@task
def install_mods(c: Context):
    """Install the Estro layout, its mods and this repo's themes into Herdr.

    Upstream mods come from the reviewed commits. Start Herdr once first, so it creates its config
    folder. Never replaces an upstream mod that is
    already there: delete that mod's folder to reinstall it. Better Sidebar gets the project grouping
    and Better Tabs the panel memory by folder, and both with Better Changes show agent states as
    forest spirits, each patched in if not there yet. This repo's own mods
    (`config/herdr-app/mods/`) are updated on every run. Afterwards, switch to the layout with
    `herdr-app do layout.switch '{"name":"estro"}'`.
    """
    if not MODS_DIR.is_dir():
        raise Exit(f"[herdr] {MODS_DIR} does not exist — start Herdr once so it creates it, then re-run")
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
    # After the deploy: the patched sidebar imports the added files, and Herdr reloads on each write.
    _add_patches(c)
    for name in [*mod_names(), *own_mod_names()]:
        c.run(f"herdr-app check {MODS_DIR / name}")
    print("""[herdr] done — switch to it with: herdr-app do layout.switch '{"name":"estro"}'""")
