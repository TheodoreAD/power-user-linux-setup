---
status: idea
updated: 2026-12-20
---

# Herdr session panel: other machines, and later ideas

## Context

The session panel is built (`config/herdr-app/mods/session-panel/`, `docs/herdr.md`; why it is
shaped this way is in `contributing/session-panel.md`). This is what was left over when its plan was
retired. None of it is needed for the panel to do its job on the machine it runs on.

[DEFERRED: working for terminals on a remote Herdr machine (the Linux controller reaching the
Windows PC and its WSL), to be built and tested in a session on the Linux machine (the user,
2026-12-20: "Later"). `exec` with `on:` runs on that machine, so the panel's mod has to be installed
there too.]

## Ideas, none asked for yet

- Open a plan from the list. Which Herdr viewer, if any, takes a Markdown file as a pane is
  unchecked.
- A view of a folder's past sessions with resume. `session_data.py history --cwd` already lists them
  and has no screen. `Lamb-Yang/herdr-sessions` does this.
- A narrow icon rail that folds the right-hand stack away, as `riyhs/herdr-tool-rail` does.
- "Recently finished" sits under every open plan, so it is far down in a repo with many.
- **Bring back a per-model avatar on each session row in the left pane, without disturbing the
  creatures.** The user (2026-12-21), who means to run four providers side by side — Claude, Gemini,
  Codex and Copilot — and wants to tell them apart at a glance in the sidebar. The creature already
  shows the session's _state_ (working, needs you, done), so the avatar has to carry a different
  thing, the _provider_, and sit beside the creature rather than replace or recolour it. Open design
  points, none decided: where on the row it fits next to name, creature and age without widening the
  pane (dropping the session connectors on 2026-12-21 freed 14 px on every session row, which is the
  natural place to try first); whether it is a small glyph or a colour (`core/colours.js` already
  has an `AVATAR_COLOURS` table and `core/agents.js` already recognises each provider's own status
  mark, so detection may exist for all four); what a session of an unrecognised provider shows; and
  whether the same mark belongs on the tab and in the session list or only in the sidebar. Check the
  history for what the earlier avatars were and why they went before drawing new ones, and judge any
  picture on a render, as the creature art was.
- [NEEDS CLARIFICATION: how were the old model avatars shown, and is a glyph beside the creature
  acceptable, or must the provider be signalled without taking any width?]

## Not yet seen

- The panel in a Linux Herdr, or on macOS. The helper's tests and `history` ran under WSL on
  2026-12-19.
- The notice Start gives for a busy agent.
- A mouse click on a timeline row in the real window: the clicks were run headless and through the
  mod's commands.
- A report written just before a question to the user was not in Claude Code's transcript at all
  (seen once, 2026-12-20), so the panel had nothing to show for it.
- A bash command in the panel, and a command block of several hundred lines opened whole: this
  machine's sessions run PowerShell, and the longest opened so far was 60 lines.

- [UNVERIFIED: regex colouring of a long command's patterns, and the stand-in icons without the Nerd
  Font]
- [UNVERIFIED: Rust and Go versions in a real project of either]
- [UNVERIFIED: naming a live tab of another agent than Claude Code, or with a local model]
- [UNVERIFIED: dragging a space onto a project header in the sidebar]
- [UNVERIFIED: the four motions of the state creatures, and a real mouse click on a forest animal
  and how it settles; their pictures, sizes and the forest habitats (owl on a branch, bird on a
  treetop, frog in a pool, snail on a stone) were seen in the app after the restart of 2026-12-20,
  as a still. The fix for the fringe an animation left behind (true left bearings in the font) was
  proved on rendered letters, not on the moving app.]
- [UNVERIFIED: the one-art-pixel lift of the state marks (two for a sleeper) against the row's text.
  Measured on screenshots after the restart, marks sat within a few pixels of level, but frames with
  raised arms and the sleepers' "z" move the measurement, so "a bit low" is judged by eye.]
- The creature pictures, the owl sheet and the habitats were judged on renders by throwaway scripts.
  More art work would want that render as an invoke task (`inv herdr.render-creatures` builds the
  font only).
- The forest places animals by `habitats.js`: a narrow sidebar shows fewer than nine. Whether that
  is acceptable, or the animals should crowd a second row, is not decided.

## Recommended direction

Do the Linux check first, in the same session as the remote-machine work, since both need that
machine. Leave the ideas until the panel is missed for one of them.

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `session-panel-remote-and-later`, whole.
