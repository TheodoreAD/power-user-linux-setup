"""Run a Herdr mod of this repo headless, to see and test what it draws without a Herdr window.

The mod's folder is copied beside stand-ins for Herdr's modules (`tests/herdr_panel/`), then node
renders it, clicks the ids asked for and returns the screen as text. The mod's own Python helper
runs for real, over the transcript given. `inv herdr.outline` prints that for a real session, and
`tests/unit/test_session_panel_ui.py` drives it over made-up ones.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import TypedDict, cast

_REPO_ROOT = Path(__file__).parent.parent
_MODS = _REPO_ROOT / "config" / "herdr-app" / "mods"
_CREATURE_JS = _REPO_ROOT / "config" / "herdr-app" / "shared" / "creature.js"
_HARNESS = _REPO_ROOT / "tests" / "herdr_panel"
# Herdr writes its types on every start, so they are the running app's own.
TYPE_FILE = Path.home() / ".config" / "herdr-app" / "gpui-kit.d.ts"
# A builder method as the type file declares it: `    name(` or `    name<Self extends Element>(`.
_METHOD = re.compile(r"^ {4}(\w+)(?:<Self extends \w+>)?\(", re.MULTILINE)

# `{"click": id}`, `{"command": name}`, `{"timers": True}` or `{"outline": True}`.
Step = dict[str, str | bool]


class Screen(TypedDict):
    outlines: list[str]
    missing: list[str]  # ids asked to be clicked that nothing carries
    elements: int
    ids: list[str]
    unknown: list[str]  # builder methods Herdr doesn't have
    clipboard: str | None
    overlays: list[dict[str, object]]
    shared: dict[str, str]
    views: list[dict[str, dict[str, list[object]]]]  # per outline, each element's styles by id


def declared_methods(type_file: Path = TYPE_FILE) -> list[str] | None:
    """The method names Herdr's elements have, or None where no Herdr is installed."""
    if not type_file.is_file():
        return None
    return sorted(set(_METHOD.findall(type_file.read_text(encoding="utf-8"))))


def prepare(root: Path, mod: str) -> Path:
    """Lay the mod out under `root` as Herdr would hold it, and return its main.js."""
    mods = root / "mods"
    for name in {mod, "herdr-sessions", "session-panel"}:  # session-panel's helper loads that mod's
        _ = shutil.copytree(_MODS / name, mods / name, ignore=shutil.ignore_patterns("__pycache__"))
    views = mods / "session-panel" / "views"
    views.mkdir(exist_ok=True)
    _ = shutil.copyfile(_CREATURE_JS, views / "creature.js")
    for module in ("gpui-kit", "gpui-base", "herdr"):
        folder = root / "node_modules" / module
        folder.mkdir(parents=True)
        _ = (folder / "package.json").write_text('{"type": "module", "main": "index.js"}', encoding="utf-8")
        # Every name from one file, so the three modules share what they record.
        _ = (folder / "index.js").write_text('export * from "../../stubs.js";\n', encoding="utf-8")
    _ = shutil.copyfile(_HARNESS / "stubs.mjs", root / "stubs.js")
    _ = (root / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    return mods / mod / "main.js"


def render(
    root: Path,
    transcript: Path,
    steps: list[Step],
    *,
    mod: str = "session-panel",
    status: str = "idle",
    hide_ids: bool = False,
    props: dict[str, str] | None = None,
    env: dict[str, str] | None = None,
    fonts: list[str] | None = None,
) -> Screen:
    """Take `steps` on the mod showing `transcript`, or opened with `props`."""
    main = prepare(root, mod)
    scenario = {
        "root": root.as_posix(),
        "home": root.as_posix(),
        "main": main.as_posix(),
        "python": sys.executable,
        "transcript": str(transcript),
        "cwd": str(_REPO_ROOT),
        "status": status,
        "props": props,
        "steps": steps,
        "hideIds": hide_ids,
        "methods": declared_methods(),
        "fonts": fonts or [],
    }
    file = root / "scenario.json"
    _ = file.write_text(json.dumps(scenario), encoding="utf-8")
    done = subprocess.run(
        ["node", str(_HARNESS / "harness.mjs"), str(file)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})},
    )
    if done.returncode:
        raise RuntimeError(done.stderr.strip() or f"node exited {done.returncode}")
    return cast(Screen, json.loads(done.stdout))
