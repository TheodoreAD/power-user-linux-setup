---
status: in-progress
updated: 2026-12-20
---

# Herdr session timeline explorer

## Context

Three asks, 2026-12-20, in the user's words.

- "evolve the session timeline pane to be more readable. more glyphs perhaps, less words for the
  stats, think of visual elements, the commands should be expandable, and viewable somehow, it
  should have an explorer feel. each turn should be delimited in a visually pleasing way.
  experiment. bring in the mononoke theme if you think that's possible, but only as a nice to have."
- "the commands/files/explored lists could have a some element, like an ellipsis, to expand when
  many are visible and should be expanded with truncation by default."
- "also, for the mononoke theme, create an element/creature i can click to randomize the creature
  types each session has, and make that element i click somehow animate to confirm the click"

The pane is the Timeline tab of `config/herdr-app/mods/session-panel/`. The mononoke limit still
stands: elements that leave the theme's major colours alone
(`plans/2026-12-02-herdr-mononoke-theme.md`).

## Design

- **Turns** are cards, separated by a small pixel sprig, the time, a rule and the idle time since
  the turn before.
- **Stats** are icons and numbers; the words are tooltips.
- **Activity strip**: one segment per run of same-kind tool calls, coloured by kind; a click opens
  the call.
- **Explorer**: an open turn is a tree (commands, explored, files by folder, subagents, other,
  reply). Every row opens: a command to its full text and output, a file to its diff. A dialog shows
  the whole output with selection and copy.
- **Data**: the timeline carries one short entry per call; `session_data.py call` reads one call's
  full detail from the transcript when its row is opened.
- **Seed spirit**: an original puffball in the sidebar forest. A click scatters its seeds and sets a
  shared salt that `shared/creature.js` mixes into each agent's creature.

## Steps

- [x] Helper: calls per turn, `call` detail, tests
- [x] Panel: cards, stats, strip, tree, viewer
- [x] Forest: seed spirit, shared salt, tests
- [x] Deploy, screenshot, iterate: seen in the live window on the dark appearance, at 733 and 300 px
- [x] Test loop, asked mid-way: "make sure to have a good test loop, so implement anything you need
      as meta/test tooling when you hit situations where you spend a lot of tokens to get answers"
      (`inv herdr.outline`, `reload-mod`, `shot`)
- [x] Docs, gate, commit, push
- [x] Lists open and shortened, `⋯ N more` for the rest; an opened row always shows
- [x] Light appearance, chosen by the user as the next step: seen live and restored to dark. The
      creatures' cream and highlight and the seed spirit's halo are darker there
- [ ] Close out: ask the user what to change, then retire this plan

## Open questions

[UNVERIFIED: a session with subagents; and the darker light creatures in the app, which loads the
font at its next start (they were judged on an off-screen render).]

## Recommended direction

Wait for the user's verdict on the look; the panel and the spirit are live on the Windows PC.
