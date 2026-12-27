# pyright: reportImportCycles=false
# This package imports every submodule to build the invoke Collection below, and those submodules
# do `from . import <sibling>` — a cycle only in the checker's graph (Python resolves it at
# runtime), and the exact pattern the shared pyrightconfig.json documents. Suppressed here, in the
# one file that structurally trips it, so `failOnWarnings` can stay on and the rule stays live for
# every other file. See repo-tasks' contributing/type-checking.md.

from types import ModuleType

from invoke import Collection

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
    net,
    node,
    nvidia,
    proxy,
    python,
    scoop,
    screenshot,
    secret,
    selfupdate,
    setup,
    ssh,
    system,
    tailscale,
    tools,
    upgrade,
    usage,
    util,
    verify,
    vm,
    windows,
    wsl,
    wsl_distro,
    zsh,
)

_NO_MODULES = (None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None)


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
        return _NO_MODULES
    try:
        from repo_tasks import (  # noqa: PLC0415
            agents,
            ci,
            configs,
            deps,
            dev_env,
            docs,
            doctor,
            gitflow,
            protect,
            quality,
            release,
            semver,
            tasklist,
            testing,
            typecheck,
            version,
        )
    except ImportError:
        return _NO_MODULES
    return (
        agents,
        ci,
        configs,
        deps,
        dev_env,
        docs,
        doctor,
        gitflow,
        protect,
        quality,
        release,
        semver,
        tasklist,
        testing,
        typecheck,
        version,
    )


(
    agents,
    ci,
    configs,
    deps,
    dev_env,
    docs,
    doctor,
    gitflow,
    protect,
    quality,
    release,
    semver,
    tasklist,
    testing,
    typecheck,
    version,
) = _import_repo_tasks_modules()


def _configure_runner(ns: Collection, simulate_missing: bool = False) -> bool:
    """Install repo_tasks' runner on this namespace, and say whether agent output mode is on.

    With REPO_TASKS_RUN_REPORT set (which [packages.claude-code]'s zshenv snippet exports for agent
    shells and nothing else) every command folds to one line, output is replayed whole on failure,
    and a verdict line closes the run. With it unset the runner is still installed, as repo_tasks'
    failure note: the last line of a failed `echo=True` command says which command failed and its
    exit code, where stock invoke ends in a traceback and no verdict.

    Calling it is NOT optional, which is the whole reason this exists: repo_tasks swaps the runner
    on its own `ns`, and this repo never uses that Collection — it builds the one below. So every
    consumer with its own namespace repeats this call or silently stays on stock invoke. Observed
    2026-09-05: with the export live and this call absent, the gate printed stock output and
    nothing anywhere said the mode was off. `inv doctor` now checks for exactly that.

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
    return runner.configure(ns)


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
    Collection.from_module(net),
    Collection.from_module(nvidia),
    Collection.from_module(proxy),
    Collection.from_module(python),
    Collection.from_module(scoop),
    Collection.from_module(screenshot),
    Collection.from_module(secret, name="secrets"),
    # Published as `self` rather than `selfupdate`, so the command reads the way every other
    # user-wide tool's does — `uv self update`, `rustup self update`. The module is not named
    # `self.py` for the reason its own docstring gives; this is the same rename-on-publication the
    # borrowed `testing` -> `test` collection below uses.
    Collection.from_module(selfupdate, name="self"),
    Collection.from_module(ssh),
    Collection.from_module(system),
    Collection.from_module(tailscale),
    Collection.from_module(tools),
    Collection.from_module(node),
    Collection.from_module(usage),
    Collection.from_module(verify),
    Collection.from_module(vm),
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


if quality is not None:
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
    # — `actions/checkout@v4` carried one for eleven months while every run passed. It answers
    # about `master`, the releases, unless it is told `--branch develop`.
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
# How this repo releases: CONTRIBUTING.md, "Releasing". They act on this repo and not on a machine, and
# being borrowed keeps them out of `spowse`.
for release_module in (gitflow, protect, release, semver, version):
    if release_module is not None:
        _add_borrowed(release_module)

if doctor is not None:
    # `inv doctor`: what is wrong with this checkout, with the fix beside each finding. It reports on
    # the dev checkout (the venv, the lock, the layered configs, the runner wiring above), so it is
    # marked dev-only and stays out of the `spowse` shim, which has no repo to examine. The mark is a
    # plain attribute on the function, set here because the function is repo_tasks', not ours.
    namespace.add_task(doctor.doctor)
    _ = util.dev_only(doctor.doctor.body)
if tasklist is not None:
    # `inv help`, and what a bare `inv` runs: the daily commands first, then every area in whole
    # sentences (`--all` for everything). It is repo_tasks' own `default=True` task, so adding it
    # to the root here is what makes the bare command useful in a repo that builds its own
    # Collection. Dev-only for the same reason as `doctor`: the daily commands it names are this
    # checkout's gate, and the `spowse` shim has no checkout.
    namespace.add_task(tasklist.show)
    _ = util.dev_only(tasklist.show.body)

_configure_runner(namespace)
