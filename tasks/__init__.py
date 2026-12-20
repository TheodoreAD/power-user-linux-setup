# pyright: reportImportCycles=false
# This package imports every submodule to build the invoke Collection below, and those submodules
# do `from . import <sibling>` — a cycle only in the checker's graph (Python resolves it at
# runtime), and the exact pattern the shared pyrightconfig.json documents. Suppressed here, in the
# one file that structurally trips it, so `failOnWarnings` can stay on and the rule stays live for
# every other file. See repo-tasks' contributing/type-checking.md.

from collections.abc import Callable
from types import ModuleType
from typing import cast

from invoke import Collection, Task

from . import (
    ai,
    allowlist,
    apt,
    catalog,
    certs,
    chrome,
    clean,
    deploy,
    devcontainer,
    docker,
    fonts,
    git,
    gnome,
    herdr,
    home,
    ide,
    identity,
    js,
    net,
    node,
    proxy,
    python,
    screenshot,
    selfupdate,
    setup,
    ssh,
    system,
    tools,
    upgrade,
    verify,
    windows,
    wsl,
    wsl_distro,
    zsh,
)


def _import_repo_tasks_modules(simulate_missing: bool = False):
    """repo_tasks (github.com/TheodoreAD/repo-tasks) is a dev-only dependency, resolved through
    this project's own venv. bootstrap.sh's zero-install path (a bare `uv tool install invoke`,
    no `uv sync` — see docker/Dockerfile, which never installs this project's own dependencies
    either) has nothing for it to resolve against, so this returns all-Nones rather than taking
    down every other `inv` command with an import error. The real `from repo_tasks import ...`
    statement stays a literal import (so pyright keeps real module types instead of `Any`, unlike
    an `importlib.import_module` indirection); `simulate_missing` exercises the degraded branch
    directly and testably instead, with no need to fake an import failure via sys.modules
    patching."""
    if simulate_missing:
        return None, None, None, None, None, None, None, None, None
    try:
        from repo_tasks import agents, ci, configs, deps, dev_env, docs, quality, testing, typecheck  # noqa: PLC0415
    except ImportError:
        return None, None, None, None, None, None, None, None, None
    return agents, ci, configs, deps, dev_env, docs, quality, testing, typecheck


agents, ci, configs, deps, dev_env, docs, quality, testing, typecheck = _import_repo_tasks_modules()


def _configure_report_mode(ns: Collection, simulate_missing: bool = False) -> bool:
    """Turn on repo_tasks' agent output mode — one folded line per command, output replayed whole on
    failure, a verdict line at the end — when REPO_TASKS_RUN_REPORT is set, which
    [packages.claude-code]'s zshenv snippet exports for agent shells and nothing else.

    Exporting the variable is NOT sufficient on its own, which is the whole reason this exists:
    repo_tasks swaps the runner on its own `ns`, and this repo never uses that Collection — it builds
    the one below. So every consumer with its own namespace repeats this line or silently stays on
    stock invoke. Observed 2026-09-05: with the export live and this call absent, the gate printed
    stock output and nothing anywhere said the mode was off.

    Imported here rather than in `_import_repo_tasks_modules` above so the module keeps its real
    type: that helper's Nones-or-modules return widens to Any under basedpyright, which is harmless
    for `Collection.from_module` but not for reading two attributes off it. `simulate_missing`
    exercises the degraded branch the same way that helper does.
    """
    if simulate_missing:
        return False
    try:
        from repo_tasks import runner  # noqa: PLC0415
    except ImportError:
        return False
    if not runner.enabled():
        return False
    ns.configure({"runners": {"local": runner.ReportingLocal}})
    return True


namespace = Collection(
    setup.setup,
    upgrade.upgrade,
    Collection.from_module(ai),
    Collection.from_module(allowlist),
    Collection.from_module(apt),
    Collection.from_module(catalog),
    Collection.from_module(certs),
    Collection.from_module(chrome),
    Collection.from_module(clean),
    Collection.from_module(deploy),
    Collection.from_module(devcontainer),
    Collection.from_module(docker),
    Collection.from_module(fonts),
    Collection.from_module(git),
    Collection.from_module(gnome),
    Collection.from_module(herdr),
    Collection.from_module(home),
    Collection.from_module(identity),
    Collection.from_module(ide),
    Collection.from_module(js),
    Collection.from_module(net),
    Collection.from_module(proxy),
    Collection.from_module(python),
    Collection.from_module(screenshot),
    # Published as `self` rather than `selfupdate`, so the command reads the way every other
    # user-wide tool's does — `uv self update`, `rustup self update`. The module is not named
    # `self.py` for the reason its own docstring gives; this is the same rename-on-publication the
    # borrowed `testing` -> `test` collection below uses.
    Collection.from_module(selfupdate, name="self"),
    Collection.from_module(ssh),
    Collection.from_module(system),
    Collection.from_module(tools),
    Collection.from_module(node),
    Collection.from_module(verify),
    Collection.from_module(windows),
    Collection.from_module(wsl),
    Collection.from_module(wsl_distro, name="wsl-distro"),
    Collection.from_module(zsh),
)
# Which top-level collections came from repo_tasks rather than from this repo, recorded as they
# are added rather than listed somewhere. tasks/cli.py subtracts these to build the shim's
# namespace, and a hand-written list would be wrong the first time a collection is published here
# and nobody remembers to update it — silently, and in the direction that ships this repo's own dev
# loop to every machine.
BORROWED_COLLECTIONS: set[str] = set()


def _add_borrowed(module: ModuleType, name: str | None = None) -> None:
    collection = Collection.from_module(module)
    namespace.add_collection(collection, name=name)
    BORROWED_COLLECTIONS.add(name or str(collection.name))


def _extend_quality_gate(quality_module: ModuleType) -> None:
    """Make `quality.fix`, `quality.check` and `quality.precommit` cover the JavaScript too.

    repo_tasks' gate is Python, shell, workflows and Dockerfiles; the JavaScript under
    config/herdr-app has its own tasks (tasks/js.py). They join the existing tasks' `pre` lists here
    rather than becoming a second command to remember, because the gate is what CI runs and what
    "About to commit" says to run: a step outside it is a step that gets skipped.

    This belongs in repo-tasks, where a gate that no-ops on a repo with no JavaScript would serve
    the whole family (its `shell_check` does that for `*.sh`). Until it is there, this is the one
    place that knows. `precommit` holds its own copy of the check list, so it is extended too, after
    the formatters have run.
    """
    for name, extra in (("fix", js.fix), ("check", js.check), ("precommit", js.check)):
        gate = cast(Task[Callable[..., object]], getattr(quality_module, name))  # pyright: ignore[reportAny]
        gate.pre.append(extra)  # pyright: ignore[reportUnknownMemberType]


if quality is not None:
    # Before _add_borrowed: the collection it builds holds its own copies of the tasks, so an
    # extension made after it never reaches inv quality.*.
    _extend_quality_gate(quality)
    _add_borrowed(quality)
if testing is not None:
    # repo_tasks keeps the module named `testing` (a `test.py` inside an installed package would
    # sit next to CPython's own stdlib `test`) and publishes it as `test` on the CLI — same name
    # every consumer in the family uses (`inv test.unit`, `inv test.integration`, ...).
    _add_borrowed(testing, name="test")
if dev_env is not None:
    _add_borrowed(dev_env, name="dev-env")
if agents is not None:
    # Wired explicitly: repo_tasks' dev_env.py imports agents' tasks for its pre= chain, and since
    # that leak was fixed upstream nothing else publishes the `agents` namespace here
    # (`inv agents.install-skills`). Its former wire-claude-hook was removed in repo-tasks v0.8.0
    # in favour of [packages.claude-direnv-hook].
    _add_borrowed(agents)
if docs is not None:
    _add_borrowed(docs)
if ci is not None:
    # `inv ci.status` before a push, `inv ci.check-actions` when a workflow is edited. Both are
    # network+`gh` tasks and neither is in `quality.check`, which stays offline.
    #
    # Wired 2026-09-04, after doing a whole CI sweep with raw `gh api` calls because the namespace
    # was not published here. `ci.status` is the one that matters: it prints the latest run's
    # warning annotations, and an annotation on a *green* run is the only signal for a deprecation
    # — `actions/checkout@v4` carried one for eleven months while every run passed. `--branch
    # master`, since its default is `main` and this repo is not.
    _add_borrowed(ci)
if deps is not None:
    # `deps.check` (lock drift) is a member of `quality.check`'s pre-chain, so the gate ran it
    # while `inv deps.check` did not exist here — a failing check nobody could re-run on its own
    # to see what it objected to. The rest of the namespace (`lock`, `audit`, `list`, `tree`,
    # `export`) comes with it, the same way every other repo_tasks collection is published whole.
    _add_borrowed(deps)
if configs is not None:
    # Not repo_tasks' bare top-level `configure` — this repo already has its own top-level
    # entrypoints (`inv setup` for full machine bootstrap, `inv dev-env.setup` for the dev loop);
    # only the nested `inv configs.pull`/`inv configs.diff` are relevant here.
    _add_borrowed(configs)
if typecheck is not None:
    # `inv typecheck.check-config` is what `quality.type-check` runs first on a pyrefly repo, so it
    # has to be runnable on its own here too.
    _add_borrowed(typecheck)

_configure_report_mode(namespace)
