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

## Open questions

- [NEEDS CLARIFICATION: limits (5h, 7d), cost, API time and context percentage reach only the status
  line script. May this session add a few lines to `win-configs/claude/status-line-max.ps1` that
  save that input to `~/.cache/claude-status/<session>.json` for the panel to read?]

## Recommended direction

- [x] Earlier replies folded under the last one
- [x] A tooltip on the token bar; the sprig level with its time
- [ ] Flow operators indented under their statement
- [ ] File change bars on one scale, full at 1,000 lines
- [ ] Sidebar: the folder name in a muted chip instead of the letter square
- [ ] Sidebar: project headers as slim dividers with top and bottom lines
- [ ] Status line facts in the timeline
- [ ] Close out: ask the user what to change, then retire this plan

This changes a recorded choice: `contributing/session-panel.md` says the panel "does not repeat the
status line". The user's ask reverses it; update that line with the status strip.
