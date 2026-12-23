"""Native Windows host settings that a package needs and no other mechanism here writes: the user PATH
entries declared by `windows_path` (first user: [packages.venv-shims]), and Python's UTF-8 mode.

The user PATH lives in the registry (HKCU\\Environment, value `Path`), not in a file, so the deploy
manifest cannot track it. `configure-path` puts each declared directory first, in declaration
order, and leaves every other entry where it was; `check-path` reports without changing anything.
Entries are written as `%USERPROFILE%\\...` in a REG_EXPAND_SZ value, so no username is spelled out.

Programs read the environment when they start, so a terminal, VS Code or Claude Code that was
already running keeps the old PATH until it is restarted.
"""

# pyrefly: ignore-errors[missing-attribute, unbound-name]
# Structural: this module is Windows-only and pyrefly, unlike basedpyright's default platform "All", checks one
# platform per run (linux, set in pyrefly.toml), so winreg and ctypes.windll do not exist to it. It does not
# treat code after if sys.platform != "win32": return as unreachable either.

import ntpath
import os
import shutil
import sys
from pathlib import Path
from typing import cast

from invoke import Context, Exit, task

from . import util

_ENV_KEY = "Environment"


def _require_windows() -> None:
    if sys.platform != "win32":
        raise Exit("[windows] runs on native Windows only")


def declared_dirs() -> list[str]:
    """Every enabled package's `windows_path` entries, as `%USERPROFILE%`-relative strings."""
    dirs: list[str] = []
    for cfg in util.enabled_packages().values():
        for entry in cfg.get("windows_path", []):
            spelled = entry.replace("/", "\\")
            if spelled.startswith("~\\"):
                spelled = "%USERPROFILE%" + spelled[1:]
            if spelled not in dirs:
                dirs.append(spelled)
    return dirs


def _same(a: str, b: str, expand: dict[str, str]) -> bool:
    def norm(p: str) -> str:
        for var, value in expand.items():
            p = p.replace(f"%{var}%", value)
        return ntpath.normcase(ntpath.normpath(p)).rstrip("\\")

    return norm(a) == norm(b)


def with_dirs_first(entries: list[str], dirs: list[str], expand: dict[str, str]) -> list[str]:
    """`entries` with `dirs` moved or added to the front, in order; everything else keeps its order.

    `expand` maps variable names to values for comparison only, so an entry already present as an
    absolute path and declared as `%USERPROFILE%\\...` is recognised as the same directory.
    """
    rest = [e for e in entries if e and not any(_same(e, d, expand) for d in dirs)]
    return [*dirs, *rest]


def _read_user(variable: str) -> str:
    """One of the user's own environment variables as the registry has it, or empty."""
    if sys.platform != "win32":
        return ""
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ENV_KEY) as key:
        try:
            value = cast(object, winreg.QueryValueEx(key, variable)[0])
        except FileNotFoundError:
            return ""
    return value if isinstance(value, str) else ""


def user_environment() -> dict[str, str]:
    """All of the user's own environment variables, as the next program they start will get them."""
    if sys.platform != "win32":
        return {}
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ENV_KEY) as key:
        values = [winreg.EnumValue(key, i) for i in range(winreg.QueryInfoKey(key)[1])]
    return {name: cast(str, value) for name, value, kind in values if kind in (winreg.REG_SZ, winreg.REG_EXPAND_SZ)}


def adopt_changes(before: dict[str, str], after: dict[str, str]) -> None:
    """Give this process what an installer changed in the user's environment between two readings.

    A new terminal would have it and this one doesn't. Without it, uv put its tools in one folder
    during `inv setup` and looked for them in another ever after.
    """
    for name, value in after.items():
        if before.get(name) == value:
            continue
        if name.upper() == "PATH":  # the registry spells it Path
            old = before.get(name, "").split(";")
            new = [os.path.expandvars(entry) for entry in value.split(";") if entry and entry not in old]
            os.environ["PATH"] = ";".join(with_dirs_first(os.environ["PATH"].split(";"), new, _expansions()))
        else:
            os.environ[name] = os.path.expandvars(value)


def adopt_user_path() -> None:
    """Add what the user's PATH has by now and this process doesn't: a terminal keeps the one it started
    with, and a program installed since would look missing."""
    had = os.environ["PATH"].split(";")
    now = [os.path.expandvars(entry) for entry in _read_user("Path").split(";") if entry]
    os.environ["PATH"] = ";".join([*had, *(e for e in now if not any(_same(e, h, _expansions()) for h in had))])


def set_user_variable(name: str, value: str) -> bool:
    """Set one of the user's own environment variables, for this process too. False if it was so."""
    os.environ[name] = value
    if _read_user(name) == value:
        return False
    _write_user(name, value)
    return True


def _write_user(variable: str, value: str) -> None:
    if sys.platform != "win32":
        return
    import ctypes  # noqa: PLC0415 — the broadcast below exists on Windows only
    import winreg  # noqa: PLC0415 — Windows-only module, imported after the platform check

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _ENV_KEY, 0, winreg.KEY_SET_VALUE) as key:
        winreg.SetValueEx(key, variable, 0, winreg.REG_EXPAND_SZ, value)
    # Tell running programs (Explorer, and so anything started from it) that the environment changed.
    hwnd_broadcast, wm_settingchange, smto_abortifhung = 0xFFFF, 0x001A, 0x0002
    ctypes.windll.user32.SendMessageTimeoutW(
        hwnd_broadcast, wm_settingchange, 0, "Environment", smto_abortifhung, 5000, None
    )


def _expansions() -> dict[str, str]:
    return {"USERPROFILE": os.environ.get("USERPROFILE", str(Path.home()))}


@task
def check_path(c: Context):
    """Report whether every declared `windows_path` directory is first on the user PATH. Read-only."""
    _require_windows()
    dirs = declared_dirs()
    entries = _read_user("Path").split(";")
    wanted = with_dirs_first(entries, dirs, _expansions())
    ok = [e for e in entries if e] == wanted
    print(f"[windows] user PATH: {'ok' if ok else 'needs `inv windows.configure-path`'} ({len(dirs)} declared)")
    for d in dirs:
        print(f"[windows]   {d}")
    if not ok:
        raise Exit(code=1)


@task
def configure_path(c: Context):
    """Put every declared `windows_path` directory first on the user PATH (HKCU), in order.

    Every other entry keeps its place. Restart terminals, editors and Claude Code afterwards: a
    running program keeps the PATH it started with. This one gets them at once, so that later steps
    of `inv setup` find what they install there.
    """
    _require_windows()
    dirs = declared_dirs()
    if not util.DRY_RUN:
        expanded = [os.path.expandvars(d) for d in dirs]
        os.environ["PATH"] = ";".join(with_dirs_first(os.environ["PATH"].split(";"), expanded, _expansions()))
    entries = _read_user("Path").split(";")
    wanted = with_dirs_first(entries, dirs, _expansions())
    if [e for e in entries if e] == wanted:
        print(f"[windows] user PATH already starts with the {len(dirs)} declared director(y/ies)")
        return
    if util.DRY_RUN:
        print(f"[windows] user PATH: {util.ok_label(False)}  (would start with: {'; '.join(dirs)})")
        return
    _write_user("Path", ";".join(wanted))
    print(f"[windows] user PATH now starts with: {'; '.join(dirs)} (restart programs to pick it up)")


_VC_RUNTIME = ("vcruntime140.dll", "vcruntime140_1.dll")


@task
def configure_vc_runtime(c: Context):
    """Give programs the Visual C++ runtime where Windows has none, without admin. Herdr doesn't start without it.

    A new Windows lacks it and Microsoft's installer needs admin. Python comes with Microsoft's own signed
    files, so they are copied to a folder that is last on the user PATH, where Windows looks for them too.
    """
    _require_windows()
    system = Path(os.environ["SYSTEMROOT"]) / "System32"
    ours = Path.home() / ".local" / "share" / "vc-runtime"
    if (system / _VC_RUNTIME[0]).is_file():
        print("[windows] Visual C++ runtime: ok  (Windows has it)")
        return
    entries = [entry for entry in _read_user("Path").split(";") if entry]
    listed = any(_same(entry, str(ours), _expansions()) for entry in entries)
    if util.DRY_RUN or (listed and all((ours / name).is_file() for name in _VC_RUNTIME)):
        print(f"[windows] Visual C++ runtime: {util.ok_label(listed)}  ({ours})")
        return
    ours.mkdir(parents=True, exist_ok=True)
    for name in _VC_RUNTIME:
        source = Path(sys.base_prefix) / name
        if not source.is_file():
            raise Exit(f"[windows] this Python has no {name}, so the Visual C++ runtime is missing")
        _ = shutil.copy2(source, ours / name)
    if not listed:
        _write_user("Path", ";".join([*entries, r"%USERPROFILE%\.local\share\vc-runtime"]))
    os.environ["PATH"] += f";{ours}"
    print(f"[windows] Visual C++ runtime: Python's copy, in {ours} (restart programs to pick it up)")


@task
def configure_python_utf8(c: Context):
    """Make every Python the user runs read and write UTF-8 (PYTHONUTF8=1), unless they chose otherwise.

    Without it Python on Windows uses the machine's old code page for files, and for output that
    goes to a file or another program: a character that page lacks is an error, not a question mark.
    """
    _require_windows()
    current = _read_user("PYTHONUTF8")
    if current:
        print(f"[windows] PYTHONUTF8: ok  (already {current})")
        return
    if util.DRY_RUN:
        print(f"[windows] PYTHONUTF8: {util.ok_label(False)}")
        return
    _ = set_user_variable("PYTHONUTF8", "1")
    print("[windows] PYTHONUTF8=1 set for this user (restart programs to pick it up)")
