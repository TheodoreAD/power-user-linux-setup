---
status: in-progress
updated: 2026-12-20
---

# Herdr status sidebar and replies

## Context

The user, 2026-12-20, in one message: "show the earlier replies folded under the last one"; "what is
the slim progress bar showing?"; "we should have all the info we have today in the status line in
the session timeline window as well, in some way that's pleasing to the eye. the directory is
already in the spaces, which reminds me, i don't like the colored square with the initial, i'd like
the entire directory name to replace that, perhaps with the same styling, but with more muted
colors. the projects could keep the larger font, but should be slimmer and perhaps without rounded
edges, so they look more like dividers, and also try something with top and bottom lines as borders
with no background fill instead of the box and see if it makes sense."; "in the session teimline the
mononoke turn image should be aligned with the text, its bottom is too low."

Then: "the git changes red and green bars in the files in the session timeline should reflect the
magnitude of the change, find an appropriate scale that shows differences up to 1k lines", and "in
the script deconstruction, the flow change elements like && || | should be indented to reflect which
command they are a part of, such that the first level of indentation is always one shell command".

Then: "the mononoke turn icons for the session timeline should have some size/importance metaphor
attached to show how large a turn has been in terms of tokens/cost used. we also could measure
cached tokens. i'm not sure what the best indication of "how much of the 5h/7d window this consumed"
is, and use that to assign more and more fierce spirits/creatures/flora/fauna etc".

Then, on the status strip: "the context, cache cost and time could all have glyphs", "and they could
be in line with the rest with model and git and pythong", and "you can also drop the approximate
sign, it doesn't add any value". All three are done.

## Open questions

- [NEEDS CLARIFICATION: limits (5h, 7d), the exact cost, API time and context percentage reach only
  the status line script. `config/statusline-command.sh` (Linux) saves its input for the panel; on
  Windows the script is `win-configs/claude/status-line-max.ps1`, another repo. May a session add
  the same few lines there, saving to `~/.cache/claude-status/<session>.json`?]

## Recommended direction

- [x] Earlier replies folded under the last one
- [x] A tooltip on the token bar; the sprig level with its time
- [x] Flow operators indented under their statement
- [x] File change bars on one scale, full at 1,000 lines
- [x] Sidebar: the folder name in a muted chip instead of the letter square
- [x] Sidebar: project headers as slim dividers with top and bottom lines
- [x] Turn creatures that grow with what the turn cost
- [x] Status line facts in the timeline; limits on Windows wait for the open question
- [ ] Close out: ask the user what to change, then retire this plan

The turn's share of the 5 hour window is stood in for by its cost at list prices. A closer measure
would be how far the status line's `used_percentage` moved during the turn, which needs the saved
input above, counts other sessions' use too, and moves in whole percents.
