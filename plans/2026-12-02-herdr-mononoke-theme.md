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

**Renamed 2026-12-20:** the themes, the forest mod and its font are now called `tsukimori` (the
product is herdr-tsukimori; see `plans/2026-12-20-herdr-setup-shape-and-maintenance.md`). The
history below says "mononoke" where it describes what the user asked for then, and uses the new file
and folder names for what is on disk now.

The user's fuller statement of the theme, 2026-12-20, is quoted in
`plans/2026-12-20-herdr-setup-shape-and-maintenance.md`, "The theme, in the user's words". Later
theme work starts from that one.

What a theme can hold today (`docs/herdr.md`, "Themes"): a JSON file with `background`,
`foreground`, `selection`, `cursor` and a 16-colour `ansi` list. That covers colours only, so pixel
art needs some other carrier.

## Colours, 2026-12-20

`config/herdr-app/themes/tsukimori.json` (dark, a forest floor) and `tsukimori-mist.json` (light,
morning mist), installed by `inv herdr.install-mods` and applied on the Windows PC to the two halves
of the Estro layout's theme. Before that it was `graphite` and `paper`. Both palettes are this
repo's own. Everforest (`sainnhe/everforest`, MIT) is the closest ready-made nature palette, and no
web search turned up a Herdr theme with this mood.

- Seen in screenshots of the live window: both draw, and the dark one reads well.
- [PITFALL: a program that draws its own 24-bit colours ignores the theme. On `tsukimori-mist`,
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

[DECISION: The user: "the colors look nice, but i'm not used to the green, and the contrast with
other colors is worse. let's go back to the usual colors and let's try to introduce mononoke
elements that don't chagne the major colors." Back on graphite and paper; the two mononoke themes
stay in Settings, unused. (decided 2026-12-20)]

The question as it stood: how do the colours look? Asked 2026-12-20.

[DECISION: A strip at the foot of the sidebar, drawn by a mod. (decided 2026-12-20)]

The question as it stood: where should the pixel art sit: a faint scene behind the terminals, a
small strip in the sidebar or status bar, or neither?

## The sidebar strip, 2026-12-20

`config/herdr-app/mods/tsukimori-forest/`, a 96 px block above the sidebar's footer in the Estro
layout (`docs/herdr.md`, "Tsukimori forest"; `tests/unit/test_herdr_forest.py`). Applied to the live
layout on the Windows PC, the old copy in `$XDG_STATE_HOME/herdr-app/backups/`.

- Seen in the live window on the dark appearance: it fills the sidebar's width and draws crisp at
  zoom 1.2.
- [UNVERIFIED: the narrow sidebar rail. The light palette was seen in the app on 2026-12-20.]
- [DECISION: static, with no animation or timer, so it costs nothing while the window is idle.]

## Creatures as agent states, asked 2026-12-20

The user: "would it be possible to have the agent states be mononoke creatures being active or
asleep or idle instead of the current circle icons?" It is, read from the installed mods:

- The marks are drawn in Better Sidebar (`views/agents.js`, `status()`), Better Tabs
  (`views/tab-bar.js`) and the Estro pane header (`better-changes/views/pane-header.js`). Each needs
  a patch, as `better-sidebar-projects.patch` does.
- A mod can show another mod's picture by its path, so the creatures can be SVG files in
  `tsukimori-forest` and each patch only swaps the mark.
- Herdr has four states: working, blocked, done and idle. Motion is native `.loop` on position or
  opacity, so a creature can bob or glow; there is no frame-by-frame animation of pictures.
- The creatures are original forest spirits, none from the film.

**Preview shown 2026-12-20**, asked for before anything in Herdr changes: three designs (A a sprout
spirit, B a mushroom spirit, C an owl), each on an 11×11 grid in the four states, the body in
`graphite`'s state colour and asleep with a "z" when idle. The sheet was a throwaway render.

[DECISION: all creatures, more of them, at random, colour coded and animated. The user, 2026-12-20:
"why not all of them, randomly? the more creatures of the forest the merrier, and they are color
coded anyway. they should have animations, too." (decided 2026-12-20)]

**Built 2026-12-20** (`docs/herdr.md`, "Agent states as forest spirits"): eight creatures, a colour
font from `creatures.txt`, one `creature.js` and a patch each for Better Sidebar, Better Tabs and
Better Changes. Seen in the live window on the dark appearance: sidebar rows, tabs and a pane header
draw crisp, and successive screenshots differ.

- [DECISION: a colour font (COLR), one letter per pose. An ordinary font tinted by `text_color` was
  tried first: Windows puts ClearType's red and blue fringes on every pixel edge. The cost is that
  the state colours are baked in for the built-in themes.]
- [PITFALL: a bare number to `line_height` is a multiple of the text size, so the creatures drew
  eight rows low. Give pixels as `"22px"`.]
- [PITFALL: a patch's added line must stay out of an earlier patch's context, or that one no longer
  reads as applied and `install-mods` reports the folder as differing.]
- [UNVERIFIED: "needs you" and "done" in the live window. The light colours were seen there on
  2026-12-20, after the cream and the highlight were darkened for them.]

The first attempt's art, judged against the `ataraxia-pixel-craft` rules as the user asked: flat,
several creatures read as blobs, moth spots read as eyes, and everything flipped at one pace. The
second lights them from the upper left, redraws the shapes and times each state unevenly. Still
weak: the sleeping ones look alike, and faces are tiny at real size.

The user then picked the sleepers to redraw. Each now rests in its own shape (owl upright, sprout
under drooping leaves, frog on two eye domes, snail in its spiral, hedgehog rolled up, fox curled in
its tail, moth folded into a tent), judged on an off-screen render. Faces stay tiny at real size.

- [DECISION: no "Needs you" label beside the creature. The user, 2026-12-20: "the needs you
  signalling is now looking weird, we already have the creature that changes color, could we drop
  that?" Dropped in the sidebar and the pane header; group headings keep their words.]

## The seed spirit, 2026-12-20

The user: "create an element/creature i can click to randomize the creature types each session has,
and make that element i click somehow animate to confirm the click". Built as an original puffball
in the sidebar strip (`docs/herdr.md`, "Tsukimori forest"; `tsukimori-forest/seed.js`).

- [DECISION: 27 px tall. The user on 36 px: "it's too large compared to the trees and the
  perpsective isn't working well"; on 21 px: "now it's too small". (decided 2026-12-20)]
- It moves only when clicked, which keeps the strip's rule of costing nothing while idle.

## Fireflies and kodama, 2026-12-20

The user, after clicking the animals ("they all work, it's fun"): add the kodama and make the
fireflies glow and move, "but slowly, not frantically". Built: `fireflies.js` (each firefly three
nested `.loop`s: sideways, up and down, glow) and `kodama.js` (one per tree, a click hops and flares
it). Seen in the live window: two shots four seconds apart differ, the glow fades softly.

- [DECISION: the "static, no timer" rule above is lifted for these two. Native loops kept the window
  redrawing at about 30 fps while the forest showed; replaced the same day, see the next section.]
- [PITFALL: one flat translucent disc for a glow reads as a grey ball. Two nested rings, the inner
  brighter, fade towards the edge.]
- [UNVERIFIED: the light appearance, a narrow sidebar, and the idle cost of the redraw (not
  measured).]

## Sprites stepped, not looped, 2026-12-21

The user: the forest shouldn't need 30 fps, take it as low as needed, even 1 fps, for lower-end
machines, "it's pixel art after all", and it could match the fps the sleeping Zs need. Done:

- `motion.js` gives each firefly and kodama a pose per tick (a few opacity steps, a pixel of drift
  or lift); `sprites.js` is a view of its own holding the one `cx.timer.every(TICK_MS)`, so the
  scene, animals and seed spirit are not rebuilt for it. No `.loop` is left in the forest. The only
  `.frames` is the sleepers' own, at 550 ms.
- [DECISION: `TICK_MS` is 550, the sleeping animals' step (`MOODS[0].ms`), not 1000. A test holds
  them equal, so the forest redraws no faster than the sleepers already made it. About 1.8 redraws a
  second against about 30.]
- [PITFALL: gpui-kit's `.d.ts` writes `new(Class, props)` unquoted, which TypeScript reads as a
  construct signature, so `cx.new` was untyped. Declared as a method in `types/herdr-typed.d.ts`.]
- Seen in the live window: two shots two seconds apart differ (fireflies moved and dimmed, the
  kodama glow changed). [UNVERIFIED: the CPU cost, still not measured.]

## Recommended direction

Elements that leave the theme's major colours alone (the user's words above). Next, only if asked: a
sky by the hour, or a second small element elsewhere. For how `ataraxia` makes its pixel art, read
`skills/ataraxia-art-pipeline/SKILL.md` in that repo.

## Migrated to

Retired 2026-12-21; the colours were tried and set aside, and the elements built since.

- **Usage and rationale:** `docs/herdr.md` ("Themes", "Tsukimori forest", "Agent states as forest
  spirits"). The user's decisions are there or in code: back to the usual colours with the elements
  added on top, the strip at the foot of the sidebar, all the creatures at random and colour coded,
  no "Needs you" label, the seed spirit at 27 px, sprites stepped at 550 ms (`TICK_MS`) and not
  looped.
- **Open** (the light appearance, a narrow sidebar, the idle cost of the redraw, "needs you" and
  "done" in the live window) moved to `plans/2026-12-21-herdr-deploy-and-look.md`.
- **Facts for the skills** (`line_height` in pixels, a colour font against ClearType fringes, a glow
  as two rings, a program's own 24-bit colours ignoring the theme) are listed under "Owed to the
  skills" in `plans/2026-12-21-herdr-tests-structure-and-move.md`.
- **Not migrated:** the history of the art's iterations and the first pitfall about patch context
  (the patches are gone); the user's fuller statement of the theme is in
  `plans/2026-12-20-herdr-setup-shape-and-maintenance.md`, "The theme, in the user's words".
