---
status: landed
updated: 2026-12-28
source_repo: personal/herdr-tsukimori
source_session: 19c93ef0-7326-4e2a-9826-d76a594a40f1.jsonl
source_moment: 2026-12-22T21:27:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Clearing needs creature js at install

## Context

herdr-tsukimori #72 adds the mod `tsukimori-clearing`, whose `views/clearing.js` imports
`./creature.js`. That file is copied in at install, from `config/herdr-app/shared/creature.js`. The
list of mods that get it is `_CREATURE_MODS` in this repo's `tasks/herdr.py` (line 83 on
2026-12-22): `better-changes` and `tsukimori-sidebar`. With a release that has #72,
`inv herdr.install-mods` would install the clearing without the file, and the mod would not load.

**As of 2026-12-25 the breakage this describes is gone**: the pin is at v0.4.0, `_CREATURE_MODS` has
`tsukimori-clearing`, and `tasks/herdr.py` applies no patch. Still open is only the better way
below, taking the list of mods from the release itself.

## Recommended direction

Before the pin moves to a release with #72: add `"tsukimori-clearing"` to `_CREATURE_MODS`, and the
test that goes with it. Better, so that it cannot be missed again: take the mods from the release
itself, as every mod of it whose `views/` imports `./creature.js`, plus the patched
`better-changes`. herdr-tsukimori's own `test_every_mod_that_imports_the_spirits_gets_the_module`
finds them that way.

## Also, from herdr-tsukimori #78 (2026-12-23)

The line over each pane is now drawn by `tsukimori-sidebar`, so the file
`patches/better-changes-creatures.patch` is no longer in that repository. Moving the pin to a
release with #78 therefore needs, in this repo's `tasks/herdr.py`:

- `_ADDED_PATCHES` (line 76) without `better-changes`, or the install stops at a missing file
- `_CREATURE_MODS` (line 83) as `tsukimori-clearing` and `tsukimori-sidebar`

## Migrated to

- `tasks/herdr.py`, `_CREATURE_MODS`. Not built: reading the list of mods from the release itself.
