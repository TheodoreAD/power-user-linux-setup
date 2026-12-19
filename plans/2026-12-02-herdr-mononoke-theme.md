---
status: idea
updated: 2026-12-19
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

## Open questions

[NEEDS CLARIFICATION: what carries the pixel art in Herdr: a mod, layout icons, or something else?
Not researched yet.]

**A lead, 2026-12-19, not followed up.** The gallery's art-heavy entries (Fallout, Factory Floor,
Maid Café ADV, Herdr Pets by name) are **layouts**, not themes, each with a preview image, and
`herdrdev/herdr-app` carries `defaults/frame/` (35 files) and `defaults/icons/` (128 files). A
layout that bundles a theme, frame and icons is the likelier carrier. The research library holds
`herdr-app` at `repos/github.com--herdrdev--herdr-app`; start with those two folders.

## Recommended direction

Start with the colours and judge those on their own, then add small pixel-art accents. For how
`ataraxia` makes its pixel art, read `skills/ataraxia-art-pipeline/SKILL.md` in that repo.
