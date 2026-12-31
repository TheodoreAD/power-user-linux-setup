"""setup.lock: the exact version of every package that can be held at one.

Two files, read entry by entry. The repo ships one, and a machine may have its own beside
overrides.toml, whose entries win. `inv upgrade --apply` and `inv sync` write the machine's own;
`inv versions.lock-shipped` writes the repo's. TOML, one table per platform, since a package may come
from another place on each:

    [linux]
    k9s = "0.50.6"
    "npm/skills" = "1.5.24"
"""

import json
import re
from pathlib import Path
from typing import cast

from invoke import Exit

from . import util

SHIPPED = Path(__file__).parent.parent / "setup.lock"
_FORMAT = 1
_HEADER = "# Exact versions, written by `inv upgrade --apply` and `inv sync`. docs/updating.md has how it works.\n"
_NAME = re.compile(r"[A-Za-z0-9@][A-Za-z0-9@/._-]*")

Entries = dict[str, str]


def parse(text: str, where: Path) -> dict[str, Entries]:
    """Platform -> its entries. Anything unexpected stops the run: a version ends up in a command line,
    and a lock that is read wrong installs something nobody asked for."""
    try:
        data = util.parse_toml(text)
    except ValueError as error:
        raise Exit(f"[lock] {where} is not valid TOML: {error}") from None
    if data.pop("format", None) != _FORMAT:
        raise Exit(f"[lock] {where} is not in a format this version reads (format = {_FORMAT})")
    known = {platform.value for platform in util.Platform}
    out: dict[str, Entries] = {}
    for platform, entries in data.items():
        if platform not in known or not isinstance(entries, dict):
            raise Exit(f"[lock] {where}: unknown table {platform!r}; known: {', '.join(sorted(known))}")
        for name, version in cast(dict[str, object], entries).items():
            if not _NAME.fullmatch(name) or not isinstance(version, str) or not util.is_version(version):
                raise Exit(f"[lock] {where}: [{platform}] {name} = {version!r} is not a version")
        out[platform] = cast(Entries, entries)
    return out


def read(path: Path) -> dict[str, Entries]:
    return parse(path.read_text(encoding="utf-8"), path) if path.is_file() else {}


def render(tables: dict[str, Entries]) -> str:
    text = f"{_HEADER}format = {_FORMAT}\n"
    for platform in sorted(tables):
        if tables[platform]:
            lines = (
                f"{json.dumps(name)} = {json.dumps(tables[platform][name])}\n" for name in sorted(tables[platform])
            )
            text += f"\n[{platform}]\n{''.join(lines)}"
    return text


def own() -> Entries:
    """This machine's own entries."""
    return read(util.LOCK_PATH).get(util.current_platform().value, {})


def shipped() -> Entries:
    return read(SHIPPED).get(util.current_platform().value, {})


def version(name: str) -> str | None:
    return own().get(name) or shipped().get(name)


def put(changes: dict[str, str | None], path: Path | None = None, platform: str | None = None) -> None:
    """Write entries into a lock, this machine's own by default. None takes an entry out."""
    path, platform = path or util.LOCK_PATH, platform or util.current_platform().value
    if util.DRY_RUN or not changes:
        return
    tables = read(path)
    entries = {**tables.get(platform, {}), **changes}
    tables[platform] = {name: v for name, v in entries.items() if v is not None}
    text = render(tables)
    _ = parse(text, path)
    path.parent.mkdir(parents=True, exist_ok=True)
    _ = path.write_text(text, encoding="utf-8", newline="\n")
