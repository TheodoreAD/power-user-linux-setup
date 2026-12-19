"""The forest spirits' pixel maps and the colour font built from them."""

from tasks import creature_font, herdr

_MAPS = (herdr._REPO_ROOT / herdr._CREATURE_MAPS).read_text(encoding="utf-8")
_FONT = herdr._REPO_ROOT / herdr._CREATURE_FONT


def test_the_committed_font_is_what_the_maps_build():
    assert _FONT.read_bytes() == creature_font.build(_MAPS), "run `inv herdr.render-creatures`"


def test_every_creature_has_every_state_and_both_frames_differ():
    poses = creature_font.parse(_MAPS)

    for creature in creature_font.creatures(poses):
        for state in creature_font.STATES:
            first, second = creature_font.frames(poses, creature, state)
            assert first != second, f"{creature} {state} does not move"
