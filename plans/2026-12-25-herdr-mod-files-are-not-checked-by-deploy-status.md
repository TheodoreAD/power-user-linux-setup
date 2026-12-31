---
status: landed
updated: 2026-12-31
---

# Herdr mod files are not checked by deploy status

## Context

`docs/herdr.md` and the comment above `TSUKIMORI` in `tasks/herdr.py` say `inv deploy.status`
compares the machine to the herdr-tsukimori checkout. It does not: `status` in `tasks/deploy.py`
reads `managed_paths()`, and `herdr.managed_files()` is only in `home.runtime_managed()`, which
`prune` reads.

Seen on Windows on 2026-12-25, while moving the pin to v0.4.0 (commit `9e25696`):

- `inv deploy.status --name herdr-app` listed `settings.json` alone.
- `inv deploy.status --path <a mod file>` answered "not deployed by PULSE".
- The checkout in `~/.local/share/herdr-tsukimori` was at v0.1.0, so the last
  `inv herdr.install-mods` ran at that pin. Newer files had reached the mods folder by another
  route.
- Against v0.4.0, 8 of 370 files differed: two fonts missing, and `sprites.js`, `draw.js`,
  `animals.js` and three copies of `creature.js` from before herdr-tsukimori #114. `deploy.classify`
  gives three of them DIRTY and three UNKNOWN, so `install-mods` shows a diff and asks, and a run
  with no terminal leaves them as they are.

Later that day `PULSE_ASSUME_YES=1 inv herdr.install-mods` brought all 370 files and the checkout to
v0.4.0, so the difference above is gone; the gap in `status` is not. That run printed "overwrote"
for 99 files, and only six had a diff to show. The other 93, the layout among them, matched the
release once CRLF was read as LF, so `classify` had flagged line endings. A run without the yes
would have asked about each.

## Open questions

- Should `deploy.status` cover the runtime-declared files, or should the two texts stop saying it
  does?

## Recommended direction

Have `status` cover `home.runtime_managed()` too, since `AGENTS.md` sends people to it first. Check
`inv home.list-claims` for the same claim before editing the texts.

## Migrated to

- `tasks/deploy.py`, `_run_time_entries`, with its tests: built in #27.
- `docs/configuration.md` and `AGENTS.md`: what `deploy.status` covers. `docs/herdr.md` was right
  already.
