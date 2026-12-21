"""Agent states as forest spirits: the pixel maps, the colour font built from them and
config/herdr-app/shared/creature.js, which picks letters from that font. The last runs under node,
skipped where node is absent.
"""

import itertools
import json
import shutil
import subprocess
from io import BytesIO
from typing import cast

import pytest
from fontTools.ttLib import TTFont

from tasks import creature_font, herdr

_MAPS = (herdr._REPO_ROOT / herdr._CREATURE_MAPS).read_text(encoding="utf-8")
_FONT = herdr._REPO_ROOT / herdr._CREATURE_FONT

# Stands in for gpui-kit and herdr: an element records each call made on it.
_STUBS = """
export function div() {
  const calls = {};
  const element = new Proxy(calls, {
    get: (_, name) => name === "calls" ? calls : (...args) => { calls[name] = args; return element; },
  });
  return element;
}
export let dark = true;
export const settings = () => ({ zoom: 1.2, dark });
export const appearance = (value) => { dark = value; };
export const store = new Map();
export const shared = (key) => store.get(key);
"""


def test_the_committed_font_is_what_the_maps_build():
    assert _FONT.read_bytes() == creature_font.build(_MAPS), "run `inv herdr.render-creatures`"


def test_each_letter_states_the_left_bearing_its_outline_starts_at():
    """A renderer slides an outline to its stated bearing, so a 0 over an outline that starts a pixel in
    pulls the letter left, and a frame that moved sideways is put back where it was."""
    font = TTFont(BytesIO(_FONT.read_bytes()))
    outlines, metrics = font["glyf"], font["hmtx"]

    for name in font.getGlyphOrder():
        assert metrics[name][1] == getattr(outlines[name], "xMin", 0), name


def _filled(canvas):
    return {(x, y) for y, row in enumerate(canvas) for x, char in enumerate(row) if char not in ".D"}


def test_every_state_of_every_creature_moves_in_its_own_way():
    poses = creature_font.parse(_MAPS)

    for creature in creature_font.creatures(poses):
        for state in creature_font.STATES:
            drawn = creature_font.frames(poses, creature, state)
            assert len(drawn) == creature_font.FRAMES
            assert len({tuple(frame) for frame in drawn}) > 1, f"{creature} {state} does not move"


def test_no_two_creatures_have_nearly_the_same_outline():
    """What tells them apart at a glance: the pixels one fills and the other doesn't."""
    poses = creature_font.parse(_MAPS)
    names = creature_font.creatures(poses)

    for state in creature_font.STATES:
        outlines = {name: _filled(creature_font.frames(poses, name, state)[0]) for name in names}
        for one, other in itertools.combinations(names, 2):
            assert len(outlines[one] ^ outlines[other]) >= 20, f"{one} and {other} {state}"


def _letters_the_forest_asks_for(tmp_path) -> set[int]:
    """The code points the forest's animals draw, at every mood, for every animal, in both looks."""
    source = (herdr._REPO_ROOT / "config/herdr-app/mods/tsukimori-forest/animals.js").read_text(encoding="utf-8")
    for module in ('"gpui-kit"', '"herdr"'):
        source = source.replace(f"from {module};", 'from "./stubs.mjs";')
    (tmp_path / "animals.mjs").write_text(source, encoding="utf-8")
    (tmp_path / "stubs.mjs").write_text(_STUBS, encoding="utf-8")
    script = """
      import { animal, MOODS, NAMES } from "./animals.mjs";
      const letters = new Set();
      for (const dark of [true, false])
        for (let who = 0; who < NAMES.length; who++)
          for (let mood = 0; mood < MOODS.length; mood++)
            for (const letter of animal(who, mood, dark).calls.frames[0]) letters.add(letter.codePointAt(0));
      console.log(JSON.stringify([...letters]));
    """
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    return set(cast(list[int], json.loads(out)))


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_mods_ask_for_exactly_the_letters_the_font_has(tmp_path):
    source = (herdr._REPO_ROOT / herdr._CREATURE_JS).read_text(encoding="utf-8")
    for module in ('"gpui-kit"', '"herdr"'):
        source = source.replace(f"from {module};", 'from "./stubs.mjs";')
    (tmp_path / "creature.mjs").write_text(source, encoding="utf-8")
    (tmp_path / "stubs.mjs").write_text(_STUBS, encoding="utf-8")
    script = """
      import { creature } from "./creature.mjs";
      import { appearance } from "./stubs.mjs";
      const letters = new Set(), families = new Set();
      for (const dark of [true, false]) {
        appearance(dark);
        for (const status of ["working", "blocked", "done", "idle"])
          for (let i = 0; i < 400; i++) {
            const { calls } = creature(`t${i}`, status);
            families.add(calls.font_family[0]);
            for (const letter of calls.frames[0]) letters.add(letter.codePointAt(0));
          }
      }
      console.log(JSON.stringify({ letters: [...letters], families: [...families], none: creature("t1", "unknown") }));
    """
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    asked = cast(dict[str, object], json.loads(out))
    font = TTFont(BytesIO(_FONT.read_bytes()))
    forest = _letters_the_forest_asks_for(tmp_path)

    assert set(cast(list[int], asked["letters"])) | forest == set(font.getBestCmap() or {})
    assert forest.isdisjoint(cast(list[int], asked["letters"]))
    assert asked["families"] == [font["name"].getDebugName(1)]
    assert asked["none"] is None


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_each_shake_of_the_seed_spirit_deals_the_creatures_anew(tmp_path):
    source = (herdr._REPO_ROOT / herdr._CREATURE_JS).read_text(encoding="utf-8")
    for module in ('"gpui-kit"', '"herdr"'):
        source = source.replace(f"from {module};", 'from "./stubs.mjs";')
    (tmp_path / "creature.mjs").write_text(source, encoding="utf-8")
    (tmp_path / "stubs.mjs").write_text(_STUBS, encoding="utf-8")
    script = """
      import { creature } from "./creature.mjs";
      import { store } from "./stubs.mjs";
      // Each agent's creature, as the run of letters its animation starts from.
      const cast = () => Array.from({ length: 12 }, (_, i) => {
        const first = Math.min(...creature(`t${i}`, "idle").calls.frames[0].map((c) => c.codePointAt(0)));
        return Math.floor((first - 0xe000) / 16);
      });
      const casts = [cast()];
      for (let n = 0; n < 200; n++) {
        store.set("tsukimori.spirit-salt", (1797767000000 + n * 997).toString(36));
        casts.push(cast());
      }
      console.log(JSON.stringify(casts));
    """
    out = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    ).stdout
    casts = cast(list[list[int]], json.loads(out))

    assert len({tuple(each) for each in casts}) == len(casts)
    assert {creature for each in casts for creature in each} == set(range(9))


def test_every_mod_that_imports_the_spirits_gets_the_module():
    """A patched upstream mod imports it by its patch, one of this repo's own mods as written."""
    patched = {
        mod
        for mod, patch in herdr._ADDED_PATCHES
        if 'from "./creature.js"' in (herdr._REPO_ROOT / patch).read_text(encoding="utf-8")
    }
    own = {
        mod.name
        for mod in herdr._OWN_MODS_DIR.iterdir()
        if any('from "./creature.js"' in view.read_text(encoding="utf-8") for view in (mod / "views").glob("*.js"))
    }
    deployed = {m.path.parent.parent.name for m in herdr.managed_files() if m.path.name == "creature.js"}

    assert patched | own == set(herdr._CREATURE_MODS)
    assert deployed == patched | own
