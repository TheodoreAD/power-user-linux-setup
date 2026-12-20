"""Agent states as forest spirits: the pixel maps, the colour font built from them and
config/herdr-app/shared/creature.js, which picks letters from that font. The last runs under node,
skipped where node is absent.
"""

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
"""


def test_the_committed_font_is_what_the_maps_build():
    assert _FONT.read_bytes() == creature_font.build(_MAPS), "run `inv herdr.render-creatures`"


def test_every_creature_has_every_state_and_both_frames_differ():
    poses = creature_font.parse(_MAPS)

    for creature in creature_font.creatures(poses):
        for state in creature_font.STATES:
            first, second = creature_font.frames(poses, creature, state)
            assert first != second, f"{creature} {state} does not move"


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

    assert set(cast(list[int], asked["letters"])) == set(font.getBestCmap() or {})
    assert asked["families"] == [font["name"].getDebugName(1)]
    assert asked["none"] is None


def test_every_mod_that_imports_the_spirits_gets_the_module():
    patched = {
        mod
        for mod, patch in herdr._ADDED_PATCHES
        if 'from "./creature.js"' in (herdr._REPO_ROOT / patch).read_text(encoding="utf-8")
    }
    deployed = {m.path.parent.parent.name for m in herdr.managed_files() if m.path.name == "creature.js"}

    assert patched == set(herdr._CREATURE_MODS)
    assert deployed == patched | set(herdr._OWN_CREATURE_MODS)
