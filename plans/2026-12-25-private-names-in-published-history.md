---
status: idea
updated: 2026-12-25
---

# Private names in published history

## Context

`plans.py scan --mode history --range <root commit>..origin/master` on 2026-12-25 exits 1 with 165
hits: 164 for one username term and 1 for one computer name. `--list-terms` prints the terms. The
commit pushed that day, `9e25696`, has none. The repo is public, so these are already published.

`scan --mode outgoing` on a worktree branch with no upstream reads every ref and reports the same
hits, so scan such a branch with `--mode history --range origin/master..HEAD`.

`plans/2026-08-28-published-history-purge.md` in the repo does not name either term.

## Current files, 2026-12-28

Private repository names are in the current files too, not only in history. `scan --mode tree` exits
1 with 119 hits across `plans/` and `contributing/`, a few of them a product that shares one of the
words. The user chose on their desk (card 32) to take out the two names that had stopped a push, and
those are gone (`aa94638`); the rest were not part of that choice. Each such line that a later
commit touches, or shows as context, stops that push. Writing each by its shape, as that commit did,
ends it for the current files; `plans.py new --for` still writes a private repo's name into
`source_repo:`.

## Open questions

- Purge (history rewrite, force push, and asking GitHub to expire the old commits) or accept? The
  user decides.

## Recommended direction

Read the 40 or so sampled lines first, then take the decision together with the existing purge plan.
