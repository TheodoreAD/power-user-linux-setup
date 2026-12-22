"""The pixel forest at the foot of Herdr's sidebar is drawn from
config/herdr-app/mods/tsukimori-forest/scene.js, which runs under node here. Skipped where node is
absent.
"""

import itertools
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import cast

import pytest

from tasks import herdr

_MOD = herdr._REPO_ROOT / "config" / "herdr-app" / "mods" / "tsukimori-forest"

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


def test_one_width_is_painted_once_and_another_width_afresh(module):
    # A render asks three times, and Herdr ends one that takes too long.
    once, afresh, same = cast(
        list[object],
        _evaluate(module, "[m.places(90) === m.places(90), m.places(60) !== m.places(90), m.scene(90)]"),
    )

    assert once is True
    assert afresh is True
    assert same == _evaluate(module, "m.scene(90)")


def test_the_layout_gives_the_forest_exactly_its_height(module):
    layout = cast(dict[str, object], json.loads((herdr._REPO_ROOT / "config/herdr-app/layouts/estro.json").read_text()))
    sidebar = cast(list[dict[str, object]], layout["children"])[0]
    block = next(b for b in cast(list[dict[str, object]], sidebar["children"]) if b["id"] == "forest")
    pixel = int((_MOD / "main.js").read_text(encoding="utf-8").split("const PIXEL = ")[1].split(";")[0])

    assert block["content"] == {"mod": _MOD.name}
    assert block["size"] == {"px": cast(int, _evaluate(module, "m.ROWS")) * pixel}


_NAMES = ["fox", "fawn", "bird", "snail", "hedgehog", "mushroom", "frog", "sprout", "owl"]


type Homes = dict[str, dict[str, float]]
type Places = dict[str, list[dict[str, int]]]


type Spots = list[dict[str, float]]


def _forest(tmp_path: Path, cols: int, limit: int) -> tuple[Homes, Places, Spots]:
    """Where the animals stand in a forest `cols` wide, its pools, trees and stones, and its kodama."""
    for name in ("scene.js", "habitats.js"):
        shutil.copy(_MOD / name, tmp_path / name)
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    script = f"""
      import {{ places }} from {json.dumps((tmp_path / "scene.js").as_uri())};
      import {{ homes, kodamaSpots }} from {json.dumps((tmp_path / "habitats.js").as_uri())};
      const kodama = kodamaSpots({cols}, 3, {limit});
      console.log(JSON.stringify([homes({json.dumps(_NAMES)}, {cols}, 3, {limit}, kodama), places({cols}), kodama]));
    """
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    return cast(tuple[Homes, Places, Spots], tuple(cast(list[object], json.loads(out))))


def _homes(tmp_path: Path, cols: int, limit: int) -> tuple[Homes, Places]:
    homes, found, _ = _forest(tmp_path, cols, limit)
    return homes, found


def test_every_animal_has_a_place_in_the_sidebar_at_its_usual_width(tmp_path):
    homes, _ = _homes(tmp_path, 90, 233)

    assert sorted(homes) == sorted(_NAMES)
    assert all(14 <= home["x"] <= 233 - 14 for home in homes.values())


def test_each_animal_lives_where_it_would(tmp_path):
    homes, found = _homes(tmp_path, 90, 233)
    wet = [(p["x"] * 3, (p["x"] + p["length"]) * 3) for p in found["pools"]]
    on_the_floor = {name: home for name, home in homes.items() if home["feet"] >= 84}
    in_a_pool = [name for name, home in on_the_floor.items() if any(a < home["x"] < b for a, b in wet)]
    in_a_tree = [name for name, home in homes.items() if home["feet"] < 60]

    assert in_a_pool == ["frog"]  # and nobody else stands in the water
    assert sorted(in_a_tree) == ["bird", "owl"]
    assert homes["snail"]["feet"] < homes["fox"]["feet"]  # on a stone, above the floor


def test_animals_keep_clear_of_each_other(tmp_path):
    homes, _ = _homes(tmp_path, 90, 233)

    for one, other in itertools.combinations(homes, 2):
        depth = abs(homes[one]["feet"] - homes[other]["feet"])
        needed = 24 if depth < 8 else 16 if depth < 26 else 0
        assert abs(homes[one]["x"] - homes[other]["x"]) >= needed, f"{one} and {other}"


def test_a_kodama_sits_among_the_leaves_of_each_tree_clear_of_every_animal(tmp_path):
    homes, _, spots = _forest(tmp_path, 90, 233)

    assert spots
    for spot in spots:
        assert 14 <= spot["x"] <= 233 - 14
        for name, home in homes.items():
            # An animal's box reaches 30 px up from its feet; a kodama is 10 px wide and 12 tall.
            overlaps_in_height = home["feet"] - 30 < spot["y"] + 6 and spot["y"] - 6 < home["feet"]
            assert not overlaps_in_height or abs(home["x"] - spot["x"]) >= 16, f"kodama {spot} covers the {name}"


def test_fireflies_are_in_the_open_air_and_no_longer_painted_into_the_scene(module):
    found = cast(list[dict[str, int]], _evaluate(module, "m.places(90).fireflies"))
    painted = _pixels(cast(list[Run], _evaluate(module, "m.scene(90)")))

    assert found
    assert "spark" not in painted.values()
    assert len({(f["x"], f["y"]) for f in found}) == len(found)
    assert all((f["x"], f["y"]) not in painted for f in found)


def _motion(tmp_path: Path, expression: str) -> object:
    for name in ("scene.js", "motion.js"):
        shutil.copy(_MOD / name, tmp_path / name)
    (tmp_path / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    script = f"""
      import * as motion from {json.dumps((tmp_path / "motion.js").as_uri())};
      console.log(JSON.stringify({expression}));
    """
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True
    ).stdout
    return cast(object, json.loads(out))


def test_the_sprites_never_redraw_faster_than_the_sleeping_animals_step(tmp_path):
    # The forest was redrawn about 30 times a second by native loops; it is pixel art, and a slow
    # machine pays for every redraw. The sleepers' own step is the pace already accepted. animals.js
    # imports gpui-kit, which node does not have, so its text is read rather than run.
    asleep = re.search(r'word: "asleep",[^}]*\bms: (\d+)', (_MOD / "animals.js").read_text(encoding="utf-8"))

    assert asleep
    assert _motion(tmp_path, "motion.TICK_MS") == int(asleep[1])


def test_a_sprites_pose_is_fixed_by_its_index_and_the_tick_and_stays_in_bounds(tmp_path):
    poses = cast(
        list[list[dict[str, float]]],
        _motion(tmp_path, "[0, 1, 2, 3].map(i => [0, 1, 7, 100].map(t => motion.fireflyPose(i, t)))"),
    )
    again = _motion(tmp_path, "[0, 1, 2, 3].map(i => [0, 1, 7, 100].map(t => motion.fireflyPose(i, t)))")

    assert poses == again
    for per_firefly in poses:
        for pose in per_firefly:
            assert abs(pose["dx"]) <= 2
            assert abs(pose["dy"]) <= 1
            assert 0 <= pose["level"] < 4


def test_the_fireflies_and_kodama_do_move_and_not_in_step_with_each_other(tmp_path):
    fireflies = cast(
        list[list[dict[str, float]]],
        _motion(tmp_path, "[0, 1, 2, 3, 4, 5].map(i => Array.from({length: 60}, (_, t) => motion.fireflyPose(i, t)))"),
    )
    kodama = cast(
        list[list[dict[str, float]]],
        _motion(tmp_path, "[0, 1, 2].map(i => Array.from({length: 60}, (_, t) => motion.kodamaPose(i, t)))"),
    )

    for series in fireflies:
        assert len({p["level"] for p in series}) > 1  # its light rises and falls
        assert len({(p["dx"], p["dy"]) for p in series}) > 1  # and it drifts
    assert len({json.dumps(series) for series in fireflies}) == len(fireflies)  # no two alike
    for series in kodama:
        assert len({p["level"] for p in series}) > 1
        assert {p["lifted"] for p in series} == {True, False}


def test_a_narrow_sidebar_has_room_for_fewer_animals_and_keeps_them_apart(tmp_path):
    homes, _ = _homes(tmp_path, 40, 100)

    assert 0 < len(homes) < len(_NAMES)
    assert all(14 <= home["x"] <= 100 - 14 for home in homes.values())
