import re
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import cast

from invoke import Context, Exit, task

from . import deploy, receipts, util, versions

_REPO_ROOT = Path(__file__).parent.parent
_SETUP_TOML = _REPO_ROOT / "setup.toml"
_DEFAULT_RE = re.compile(r'(?m)^(\s*uv_python_default\s*=\s*)"[^"]*"')
_EXTRA_RE = re.compile(r"(?m)^(\s*uv_python_extra\s*=\s*)\[[^\]]*\]")

# Where `uv python pin --global` puts the machine's default. uv writes it, never this repo — the
# path is here so `inv home.list-claims` can name it and docs can point at it.
UV_GLOBAL_PIN = Path.home() / ".config" / "uv" / ".python-version"


def _interpreter(version: str) -> str:
    """What to hand `uv tool install --python`. On native Windows the Python running this, when it is
    that version: uv would download its own, which is not signed, and a locked-down PC refuses it."""
    running = f"{sys.version_info.major}.{sys.version_info.minor}"
    if util.current_platform() == util.Platform.WINDOWS and version == running:
        return f'"{Path(sys.base_prefix) / "python.exe"}"'
    return version


def _own_tool_works() -> bool:
    """Whether this repo's own tool has every command pyproject.toml declares, and starts. Its files
    being there is not enough: an install that was interrupted leaves commands that import nothing."""
    project = tomllib.loads((_REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    commands = list(cast(dict[str, dict[str, dict[str, str]]], project)["project"]["scripts"])
    if not all(util.command_exists(command) for command in commands):
        return False
    return subprocess.run([commands[0], "--version"], capture_output=True, check=False).returncode == 0


def _runs_as_uv_tool() -> bool:
    return (Path(sys.prefix) / "uv-receipt.toml").is_file()


def _skip_own_reinstall() -> bool:
    """On Windows a running program can't be replaced: uv removes half of it and stops, and `spowse`
    is broken from then on. Nothing is lost by leaving a working one alone, since it is editable."""
    if util.current_platform() != util.Platform.WINDOWS or not _runs_as_uv_tool():
        return False
    if _own_tool_works():
        return True
    again = f'& "{Path(sys.base_prefix) / "python.exe"}" "{_REPO_ROOT / "install.py"}"'
    raise Exit(f"[python] spowse can't replace itself while it runs on Windows. Finish with:\n  {again}")


def _replaces_itself(distribution: str) -> bool:
    """Whether this process runs from the uv tool about to be installed, which Windows can't replace.
    The `inv` that the repo-tasks tool brings is the case."""
    return (
        util.current_platform() == util.Platform.WINDOWS
        and _runs_as_uv_tool()
        and Path(sys.prefix).name == distribution
    )


def _flags(cfg: util.PackageConfig, default_python: str, *, fresh: bool) -> str:
    python = cfg.get("python", default_python)
    flags = f" --python {_interpreter(python)}" if python else ""
    flags += "".join(f" --with {e}" for e in cfg.get("extras", []))
    flags += "".join(f" --with-executables-from {e}" for e in cfg.get("executables_from", []))
    # Over another tool's commands, such as the bare invoke a first install may find.
    return flags + (" --force" if cfg.get("executables_from") and fresh else "")


def _left_alone(name: str, package: str, have: str | None) -> str | None:
    """Why a tool that is here is not installed again, or None to go on."""
    if _replaces_itself(util.distribution(package)):
        return "ok, and in use right now, so not installed again"
    if have and versions.locked(name) and versions.git_source(package):
        # Nothing says which of two commits is the newer one, so only `inv sync` moves it.
        return "already installed; `inv sync` moves it to the lock"
    return None


def _install_tool(c: Context, name: str, cfg: util.PackageConfig, default_python: str, before: dict[str, str]) -> None:
    """One `uv-tool` section. `before` is what uv had installed when the run started."""
    if "package" not in cfg:
        raise util.missing_fields(name, "package")
    package = cfg["package"]
    if util.DRY_RUN:
        ok = _own_tool_works() if cfg.get("editable") else util.command_exists(cfg.get("check_cmd", name))
        print(f"[{name}] {util.ok_label(ok)}  ({package})")
        return
    if cfg.get("editable") and _skip_own_reinstall():
        print(f"[{name}] ok, and in use right now, so not installed again")
        return
    have = None if cfg.get("editable") else before.get(util.distribution(package))
    if cfg.get("keep_only") and not have:
        print(f"[{name}] not installed here, so left alone")
        return
    extras = cfg.get("extras", [])
    flags = _flags(cfg, default_python, fresh=not have)
    if not cfg.get("editable"):
        if reason := _left_alone(name, package, have):
            print(f"[{name}] {reason}")
            deploy.apply_config_files(name, cfg)
            return
        package = versions.uv_requirement(name, package, have)
    if cfg.get("editable"):
        # A tool installed from a path in this repo rather than from an index, and it has to be
        # editable: the package reaches setup.toml and config/ through
        # Path(__file__).parent.parent, so a regular install anchors that at the tool's own
        # site-packages and every repo-side source silently reads as missing — exit 0, nothing
        # found. Editable keeps the anchor on the checkout, which is also what makes
        # `deploy.status` compare against a tree you can `git pull` rather than a frozen copy.
        package = str((_REPO_ROOT / package).resolve())
        flags += " --editable"
    print(f"[{name}] installing: {package}{' + ' + ', '.join(extras) if extras else ''}")
    quoted = f'"{package}"' if " " in package and not cfg.get("editable") else package
    c.run(f"uv tool install --upgrade{flags} {quoted}")
    if not cfg.get("editable") and (version := versions.uv_tools().get(util.distribution(package))):
        versions.record(name, version)
        if not have:
            _ = receipts.take(name, cfg)
    # Seeded here so a declared config lands in the packages phase with its package, which
    # `inv verify.all` at the end of that phase then requires to exist — the same call apt.py
    # and tools.py already make for every other method. This was the one installer without it,
    # and the gap stayed invisible while `act` was the only uv-tool package declaring
    # `config_files`: it is tagged `workstation`, so containers exclude it and verify never
    # looked. `python-keyring` declared one on 2026-09-05 with no tags, and every dev container
    # build since has died on `~/.config/uv/uv.toml not found`.
    deploy.apply_config_files(name, cfg)
    print(f"[{name}] ok")


@task(help={"name": "Only this [packages.*] section, e.g. apm."})
def install_tools(c: Context, name: str | None = None):
    """Install global Python CLI tools via uv tool install."""
    if not util.command_exists("uv"):
        if util.DRY_RUN:
            # On native Windows an earlier step of `inv setup` installs it, and the dry run that
            # decides whether to run the steps at all comes before that.
            print(f"[uv] {util.ok_label(False)}")
            return
        raise RuntimeError("uv not found — run ./bootstrap.sh, or on Windows `inv scoop.install-packages`, first")

    default_python = util.load_config().get("settings", {}).get("uv_python_default", "")

    declared = util.packages_by_method(util.PackageMethod.UV_TOOL)
    if name is not None and name not in declared:
        raise Exit(f"[python] no enabled uv-tool package [packages.{name}]")
    wanted = {n: c for n, c in declared.items() if name is None or n == name}
    before: dict[str, str] = {} if util.DRY_RUN else versions.uv_tools()
    for name, cfg in wanted.items():
        _install_tool(c, name, cfg, default_python, before)


@task
def clean_cache(c: Context):
    """Prune unreachable entries from uv's build/wheel cache (~/.cache/uv) — conservative, keeps
    entries still reachable from any installed environment. Opt-in, not part of `inv setup`/
    `python.install-tools` — see `inv clean.caches`. For a full wipe instead, see
    `python.clean-cache-full`.
    """
    if not util.command_exists("uv"):
        print("[python.clean-cache] uv not found — nothing to do")
        return
    if util.DRY_RUN:
        result = c.run("uv cache dir", hide=True, warn=True)
        print(f"[python.clean-cache] uv cache: {result.stdout.strip() if result.ok else 'unknown'}")
        return
    c.run("uv cache prune")
    print("[python.clean-cache] unreachable uv cache entries pruned")


@task
def clean_cache_full(c: Context):
    """Wipe uv's entire build/wheel cache (~/.cache/uv). Safe any time — uv re-populates it as
    needed; only affects install speed, not what's installed. Opt-in, not part of `inv setup`/
    `python.install-tools` — see `inv clean.all-full`.
    """
    if not util.command_exists("uv"):
        print("[python.clean-cache-full] uv not found — nothing to do")
        return
    if util.DRY_RUN:
        result = c.run("uv cache dir", hide=True, warn=True)
        print(f"[python.clean-cache-full] uv cache: {result.stdout.strip() if result.ok else 'unknown'}")
        return
    c.run("uv cache clean")
    print("[python.clean-cache-full] uv cache cleared")


@task
def pin_default(c: Context):
    """Pin the machine-wide default Python to settings.uv_python_default, with uv's own global pin.

    Replaces `export UV_PYTHON` (`[packages.uv-env]`'s zshenv snippet until 2026-09-18), which uv
    reads as an **explicit interpreter request** and therefore ranks above everything a project
    declares about itself. Measured on uv 0.11.19 — a PEP 723 script asking for `==3.11.*`, a
    project pinned `>=3.11,<3.12`, and a `uv tool install` of a package excluding 3.14 all resolved
    to 3.14.5 with the variable set, and to 3.11.15 with this pin instead. The default survives
    every unconstrained case and yields in every declared one, which is the whole of the swap.

    The `uv tool install` row is the one that cost something: it prints no warning at all, so a tool
    was simply built against an interpreter it had excluded and failed later at import, nowhere near
    this setting. See plans/2026-09-18-replace-uv-python-with-a-uv-managed-default.md.

    Idempotent, and cheap enough to run in the packages phase every time: uv rewrites one line in
    ~/.config/uv/.python-version.
    """
    if not util.command_exists("uv"):
        raise RuntimeError("uv not found — run ./bootstrap.sh first")
    version = util.load_config().get("settings", {}).get("uv_python_default", "")
    if not version:
        print("[python] settings.uv_python_default is unset — no global pin to apply")
        return
    if util.DRY_RUN:
        current = UV_GLOBAL_PIN.read_text(encoding="utf-8").strip() if UV_GLOBAL_PIN.exists() else None
        ok = current == version
        print(f"[python] global pin {version}: {util.ok_label(ok)}" + ("" if ok else f"  (currently {current})"))
        return
    _pin_global(c, version)


def _pin_global(c: Context, version: str) -> None:
    """The one place that writes the pin, so `set_default` and `pin_default` cannot disagree about
    what applying the setting means."""
    c.run(f"uv python pin --global {version}")


@task(help={"version": "Python version to make the new default, e.g. 3.14"})
def set_default(c: Context, version: str):
    """Change settings.uv_python_default in setup.toml and re-point the live python/python3
    shims at it (uv python install <version> --default, unless uv_python_set_default is false).

    Swaps the old default into uv_python_extra (so it stays installed) and re-applies the uv global
    pin (`python.pin-default`), which is what the setting actually means on this machine — both
    previously had to be edited by hand alongside uv_python_default. No new terminal needed: uv
    reads the pin file per invocation, unlike the `export UV_PYTHON` this replaced.
    """
    if not re.fullmatch(r"\d+\.\d+", version):
        raise ValueError(f"version must look like '3.14', got {version!r}")
    if not util.command_exists("uv"):
        raise RuntimeError("uv not found — run ./bootstrap.sh first")

    settings = util.load_config().get("settings", {})
    old_default = settings.get("uv_python_default")
    if version == old_default:
        print(f"[python] uv_python_default already {version} — nothing to do")
        return

    extras = [v for v in settings.get("uv_python_extra", []) if v != version]
    if old_default and old_default not in extras:
        extras.append(old_default)
    extras_literal = "[" + ", ".join(f'"{v}"' for v in extras) + "]"

    if util.DRY_RUN:
        print(f"[python] would set uv_python_default: {old_default} -> {version}")
        print(f"[python] would set uv_python_extra: {extras_literal}")
        return

    text = _SETUP_TOML.read_text(encoding="utf-8")
    if not _DEFAULT_RE.search(text):
        raise RuntimeError("uv_python_default not found in setup.toml")
    text = _DEFAULT_RE.sub(rf'\1"{version}"', text, count=1)
    text = _EXTRA_RE.sub(rf"\g<1>{extras_literal}", text, count=1)
    _SETUP_TOML.write_text(text, encoding="utf-8", newline="\n")
    print(f'[python] setup.toml: uv_python_default = "{version}", uv_python_extra = {extras_literal}')

    c.run(f"uv python install {version}")
    _pin_global(c, version)
    if settings.get("uv_python_set_default", True):
        c.run(f"uv python install {version} --default")
        print(f"[python] python / python3 now point at {version}")
    else:
        print("[python] uv_python_set_default is false — python/python3 left system-owned")
