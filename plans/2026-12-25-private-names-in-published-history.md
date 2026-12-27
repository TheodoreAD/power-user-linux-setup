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

## Open questions

- Purge (history rewrite, force push, and asking GitHub to expire the old commits) or accept? The
  user decides.

## Recommended direction

Read the 40 or so sampled lines first, then take the decision together with the existing purge plan.
