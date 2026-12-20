"""What is specific to the JavaScript under `config/herdr-app/`; the gate itself is repo-tasks'.

Biome and `tsc --checkJs` run through repo-tasks' `quality.js-check` and `quality.js-apply`, which are
in `quality.fix`, `quality.check` and `quality.precommit`; `inv javascript.install` puts the tools in
`config/herdr-app/node_modules/`. This repo only declares the root (`repo-tasks.toml`'s
`[javascript] roots`). The one task left here copies Herdr's own type files, which nothing outside
this repo has any use for, so it is `dev_only`.

Two type passes, because the code is annotated file by file: `tsconfig.json` checks every file with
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
