"""Code two Herdr mods of this repo need, kept once and copied into each.

A Herdr mod cannot import outside its own folder (`../../shared/x.js` and a sibling mod's
`../other/x.js` are both refused: "resolves outside the application directory"), so code two mods
share has to sit in each of them. `config/herdr-app/shared/` holds the single source of each such
module and `config/herdr-app/shared/manifest.toml` says which mods consume it. `inv herdr.sync-shared`
writes the copies, under `mods/<mod>/shared/`, each with a header that says to edit the source; the
gate fails on a copy that differs from its source (`tests/unit/test_herdr_shared.py`).

The copies are committed, never gitignored, and the sync is its own standalone command, never part of
`quality.fix`: a generator and its output land in the same commit, and a check in the gate is what
keeps the two from parting. `shared/creature.js` is the other mechanism (deployed into three upstream
mods by `inv herdr.install-mods`) and is named in the manifest only so it is not mistaken for an
unlisted module.
"""

import tomllib
from pathlib import Path
from typing import cast

_REPO_ROOT = Path(__file__).parent.parent
APP_DIR = _REPO_ROOT / "config" / "herdr-app"
SYNC_COMMAND = "inv herdr.sync-shared"
COPY_FOLDER = "shared"
_MARK = "// Copy of shared/"


def header(name: str) -> str:
    return f"{_MARK}{name}: edit the source, then run `{SYNC_COMMAND}`\n\n"


class Manifest:
    """What `shared/manifest.toml` says: each module and the mods that hold a copy of it."""

    def __init__(self, modules: dict[str, tuple[str, ...]], elsewhere: tuple[str, ...]) -> None:
        self.modules: dict[str, tuple[str, ...]] = modules
        self.elsewhere: tuple[str, ...] = elsewhere


def read_manifest(app: Path = APP_DIR) -> Manifest:
    data = cast(dict[str, object], tomllib.loads((app / "shared" / "manifest.toml").read_text(encoding="utf-8")))
    modules = cast(dict[str, dict[str, list[str]]], data.get("modules", {}))
    elsewhere = cast(dict[str, list[str]], data.get("deployed-elsewhere", {})).get("files", [])
    return Manifest({name: tuple(entry["mods"]) for name, entry in modules.items()}, tuple(elsewhere))


def _bytes(text: str) -> bytes:
    return text.encode("utf-8")


def expected_copies(app: Path = APP_DIR) -> dict[Path, bytes]:
    """Each copy that should exist, by path, with the bytes it should hold. A manifest entry whose
    source is missing has no expected copy; `problems` reports it."""
    expected: dict[Path, bytes] = {}
    for name, mods in read_manifest(app).modules.items():
        source = app / "shared" / name
        if not source.is_file():
            continue
        text = source.read_bytes().decode("utf-8")
        for mod in mods:
            expected[app / "mods" / mod / COPY_FOLDER / name] = _bytes(header(name) + text)
    return expected


def _strays(app: Path, expected: dict[Path, bytes]) -> list[Path]:
    """Files under a mod's `shared/` folder that no manifest entry accounts for."""
    return sorted(
        path
        for folder in (app / "mods").glob(f"*/{COPY_FOLDER}")
        for path in folder.rglob("*")
        if path.is_file() and path not in expected
    )


def structure_problems(app: Path = APP_DIR) -> list[str]:
    """Where the manifest and the folders disagree, so that no copy can be made or judged."""
    manifest = read_manifest(app)
    found: list[str] = []
    listed = set(manifest.modules) | set(manifest.elsewhere)
    found += [
        f"shared/{source.name} is in no manifest entry: add it to shared/manifest.toml"
        for source in sorted((app / "shared").glob("*.js"))
        if source.name not in listed
    ]
    for name, mods in manifest.modules.items():
        if not (app / "shared" / name).is_file():
            found.append(f"shared/manifest.toml lists {name}, which has no source in shared/")
        found += [
            f"shared/manifest.toml lists {name} for {mod}, which is no mod of this repo"
            for mod in mods
            if not (app / "mods" / mod / "mod.json").is_file()
        ]
    return found


def drift_problems(app: Path = APP_DIR) -> list[str]:
    """Each copy that is missing or differs from its source, and each file in a `shared/` folder that
    no manifest entry accounts for, as a line naming the file and the command that fixes it."""
    found: list[str] = []
    expected = expected_copies(app)
    for path, text in expected.items():
        relative = path.relative_to(app).as_posix()
        if not path.is_file():
            found.append(f"{relative} is missing: run `{SYNC_COMMAND}`")
        elif path.read_bytes() != text:
            found.append(f"{relative} differs from shared/{path.name}: edit the source, then run `{SYNC_COMMAND}`")
    found += [
        f"{path.relative_to(app).as_posix()} is a copy of nothing the manifest lists: run `{SYNC_COMMAND}`"
        for path in _strays(app, expected)
    ]
    return found


def problems(app: Path = APP_DIR) -> list[str]:
    """Everything wrong with the copies; none when they are exactly what the sources say."""
    return structure_problems(app) + drift_problems(app)


def sync(app: Path = APP_DIR) -> list[Path]:
    """Write every copy the sources call for and remove a copy that nothing calls for any more.
    Returns the files written or removed. Refuses while the manifest and the sources disagree, since
    a copy of a source that is not there cannot be made."""
    expected = expected_copies(app)
    structural = structure_problems(app)
    if structural:
        raise ValueError("; ".join(structural))
    changed: list[Path] = []
    for path, text in expected.items():
        if not path.is_file() or path.read_bytes() != text:
            path.parent.mkdir(parents=True, exist_ok=True)
            _ = path.write_bytes(text)
            changed.append(path)
    for path in _strays(app, expected):
        if not path.read_text(encoding="utf-8").startswith(_MARK):
            raise ValueError(f"{path} is in a shared/ folder but is not a copy: move it out or list it in the manifest")
        path.unlink()
        changed.append(path)
    return changed
