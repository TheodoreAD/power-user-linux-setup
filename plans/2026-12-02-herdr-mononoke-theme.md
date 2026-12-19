---
status: in-progress
updated: 2026-12-20
---

# Herdr theme prototype: mononoke

## Context

The user wants to try a Herdr theme prototype named **mononoke**, after the Studio Ghibli film
_Princess Mononoke_ (requested 2026-12-02):

- **Mood** — the film's lovely nature things and its quiet harmony. Not the conflict part.
- **Pixel art** — like the pixel art in the `ataraxia` repo, but not as the main focus.

What a theme can hold today (`docs/herdr.md`, "Themes"): a JSON file with `background`,
`foreground`, `selection`, `cursor` and a 16-colour `ansi` list. That covers colours only, so pixel
art needs some other carrier.

## Colours, 2026-12-20

`config/herdr-app/themes/mononoke.json` (dark, a forest floor) and `mononoke-mist.json` (light,
morning mist), installed by `inv herdr.install-mods` and applied on the Windows PC to the two halves
of the Estro layout's theme. Before that it was `graphite` and `paper`. Both palettes are this
repo's own. Everforest (`sainnhe/everforest`, MIT) is the closest ready-made nature palette, and no
web search turned up a Herdr theme with this mood.

- Seen in screenshots of the live window: both draw, and the dark one reads well.
- [PITFALL: a program that draws its own 24-bit colours ignores the theme. On `mononoke-mist`,
  Claude Code on its dark theme shows pale bullets, washed-out dim text and a dark diff block.]

## What can carry the pixel art

Read on 2026-12-20, nothing built. A theme file holds colours only. Two carriers work:

- **A layout's background image**: `"background": {"image": ..., "fit": "cover"}` on a node, with
  `terminal_opacity` below 1 so it shows behind the terminal text (`~/.config/herdr-app/AGENTS.md`,
  "Layouts"). It needs an edit to the Estro layout, which is seeded, so other machines keep their
  copy.
- **A mod that draws it**: `jparkerweb/herdr-layout--code-garden` (research library, `a355032`)
  writes each sprite as rows of characters and turns them into rectangles, with no image files
  (`mods/garden-agents/plant.js`), and draws a grass strip and a sky by the hour
  (`mods/garden-chrome/sky.js`). It also ships a forest-green theme.

The art is original: the film gives the mood only, with none of its characters or designs.

## Open questions

[NEEDS CLARIFICATION: how do the colours look? Asked 2026-12-20.]

[NEEDS CLARIFICATION: where should the pixel art sit: a faint scene behind the terminals, a small
strip in the sidebar or status bar, or neither?]

## Recommended direction

Judge the colours first, then add a small accent drawn by a mod, which leaves the text's background
alone. For how `ataraxia` makes its pixel art, read `skills/ataraxia-art-pipeline/SKILL.md` in that
repo.
