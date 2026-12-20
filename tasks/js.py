"""The JavaScript quality gate for `config/herdr-app/`: Biome for format and lint, `tsc --checkJs` for types.

Python has `inv quality.*` (repo-tasks); this is its counterpart for the one place this repo keeps
JavaScript, wired into `quality.fix`, `quality.check` and `quality.precommit` in `tasks/__init__.py`
so the one gate covers both. Everything here acts on this checkout, so every task is `dev_only`.

The two tools are npm packages, declared in `config/herdr-app/package.json` and pinned exactly by its
lockfile, the way `pyproject.toml` and `uv.lock` pin the Python gate's. `inv js.install` puts them in
`config/herdr-app/node_modules/` (ignored by git). Nothing is installed globally.

Two type passes, because most of the code is not annotated yet: `tsconfig.json` checks every file with
`noImplicitAny` off, and `tsconfig.strict.json` lists the files whose parameters are all annotated and
checks those with it on. Annotate a file, then add it to the strict list; nothing may leave it.
"""

import shutil
from pathlib import Path

from invoke import Context, Exit, task

from . import util

_REPO_ROOT = Path(__file__).parent.parent
APP_DIR = _REPO_ROOT / "config" / "herdr-app"
_TYPES = APP_DIR / "types"
# Herdr writes both on every start, so the installed copies are the running app's own.
_APP_TYPE_FILES = ("gpui-kit.d.ts", "herdr.d.ts")
_TSCONFIGS = ("tsconfig.json", "tsconfig.strict.json")


def _installed() -> bool:
    return (APP_DIR / "node_modules" / ".bin").is_dir()


def _require_tools() -> None:
    if shutil.which("node") is None or shutil.which("npx") is None:
        raise Exit(
            "[js] node and npx are not on PATH; install Node.js (`inv node.install` on Linux), then `inv js.install`"
        )
    if not _installed():
        raise Exit("[js] Biome and TypeScript are not installed here; run `inv js.install`")


def _npx(c: Context, args: str) -> None:
    # --no-install: a missing tool is an error, never a silent download of whatever the registry has.
    with c.cd(str(APP_DIR)):
        c.run(f"npx --no-install {args}", echo=True, in_stream=False)


@task
@util.dev_only
def install(c: Context):
    """Install Biome and TypeScript from `config/herdr-app/package-lock.json` into `node_modules/`.

    `npm ci`, so the lockfile decides the versions and a `package.json` it does not match is an error
    rather than a quiet upgrade. `--ignore-scripts`: neither tool needs an install script, and a
    package that wants one is a reason to look first. Needs the network; the rest of `js.*` does not.
    """
    if shutil.which("npm") is None:
        raise Exit("[js] npm is not on PATH; install Node.js (`inv node.install` on Linux)")
    with c.cd(str(APP_DIR)):
        c.run("npm ci --ignore-scripts --no-audit --no-fund", echo=True)


@task(name="pull-types")
@util.dev_only
def pull_types(_c: Context):
    """Copy Herdr's two type files from the installed app into `config/herdr-app/types/`.

    A deliberate, standalone command, never part of the gate: the files are the app's own and change
    with its version, so taking a new copy is reviewed and committed like any other regeneration.
    `types/herdr-typed.d.ts` is ours and is not touched.
    """
    source = Path.home() / ".config" / "herdr-app"
    missing = [name for name in _APP_TYPE_FILES if not (source / name).is_file()]
    if missing:
        raise Exit(f"[js] {', '.join(missing)} not found in {source}; start Herdr once so it writes them")
    _TYPES.mkdir(parents=True, exist_ok=True)
    for name in _APP_TYPE_FILES:
        _ = shutil.copyfile(source / name, _TYPES / name)
        print(f"[js] copied {name}")


@task
@util.dev_only
def lint(c: Context):
    """Biome's lint and format check over `config/herdr-app` (reads only)."""
    _require_tools()
    _npx(c, "biome check .")


@task
@util.dev_only
def fix(c: Context):
    """Format `config/herdr-app` with Biome and apply its safe lint fixes and import sorting."""
    _require_tools()
    _npx(c, "biome check --write .")


@task
@util.dev_only
def types(c: Context):
    """Type-check the JavaScript with `tsc --checkJs`: the lenient pass, then the strict one."""
    _require_tools()
    for config in _TSCONFIGS:
        _npx(c, f"tsc -p {config}")


@task(pre=[lint, types])
@util.dev_only
def check(_c: Context):
    """Everything the JavaScript gate checks, without changing a file: `js.lint` and `js.types`."""
    print("[js] clean")
