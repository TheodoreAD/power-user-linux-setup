"""The pixel forest at the foot of Herdr's sidebar is drawn from
config/herdr-app/mods/mononoke-forest/scene.js, which runs under node here. Skipped where node is
absent.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import cast

import pytest

from tasks import herdr

_MOD = herdr._REPO_ROOT / "config" / "herdr-app" / "mods" / "mononoke-forest"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

type Run = tuple[int, int, int, str]


@pytest.fixture
def module(tmp_path) -> Path:
    # A copy named .mjs, so node reads it as a module on every version CI may have.
    copy = tmp_path / "scene.mjs"
    shutil.copy(_MOD / "scene.js", copy)
    return copy


def _evaluate(module: Path, expression: str) -> object:
    script = f"const m = await import({json.dumps(module.as_uri())});console.log(JSON.stringify({expression}));"
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    return cast(object, json.loads(out))


def _pixels(runs: list[Run]) -> dict[tuple[int, int], str]:
    return {(x + i, y): key for x, y, width, key in runs for i in range(width)}


def test_every_run_is_inside_the_scene_and_both_palettes_can_colour_it(module):
    rows = cast(int, _evaluate(module, "m.ROWS"))
    palettes = cast(dict[str, dict[str, str]], _evaluate(module, "m.PALETTE"))
    runs = cast(list[Run], _evaluate(module, "m.scene(90)"))

    assert palettes["dark"].keys() == palettes["light"].keys()
    for x, y, width, key in runs:
        assert width > 0
        assert 0 <= x <= x + width <= 90
        assert 0 <= y < rows
        assert key in palettes["dark"]


def test_a_wider_sidebar_adds_forest_and_keeps_what_was_there(module):
    narrow = _pixels(cast(list[Run], _evaluate(module, "m.scene(60)")))
    wide = _pixels(cast(list[Run], _evaluate(module, "m.scene(120)")))

    # The last columns of a narrow scene can still gain the edge of a tree standing just outside it.
    kept = {at: key for at, key in wide.items() if at[0] < 40}
    assert kept == {at: key for at, key in narrow.items() if at[0] < 40}
    assert max(x for x, _y in wide) == 119


def test_no_width_draws_nothing(module):
    assert _evaluate(module, "m.scene(0)") == []


def test_the_layout_gives_the_forest_exactly_its_height(module):
    layout = cast(dict[str, object], json.loads((herdr._REPO_ROOT / "config/herdr-app/layouts/estro.json").read_text()))
    sidebar = cast(list[dict[str, object]], layout["children"])[0]
    block = next(b for b in cast(list[dict[str, object]], sidebar["children"]) if b["id"] == "forest")
    pixel = int((_MOD / "main.js").read_text(encoding="utf-8").split("const PIXEL = ")[1].split(";")[0])

    assert block["content"] == {"mod": _MOD.name}
    assert block["size"] == {"px": cast(int, _evaluate(module, "m.ROWS")) * pixel}
