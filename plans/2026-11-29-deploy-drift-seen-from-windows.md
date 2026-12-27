---
status: superseded by 2026-12-27-two-settings-files-differ-from-the-repo.md
updated: 2026-12-28
source_repo: personal/win-configs
source_session: 6a324133-9a1e-4a22-a208-5819579cb955.jsonl
source_moment: 2026-11-29
source_plan:
---

# Deploy drift seen from Windows

## Context

On the Windows machine, `inv deploy.status` (run 2026-11-28 during the Herdr move, and again on
2026-11-29) reports two deployed files whose sources changed since they were last deployed:

- `agents-md`: `~/.agents/AGENTS.md`
- `venv-shims`: `~/.local/share/venv-shims/python.ps1`

Nobody has re-deployed them, because the session that saw them was doing other work (the Herdr move
from win-configs). A third difference turned up the same day: the Herdr `estro-issues.svg` on this
machine differs from the repo's copy. That was already there before the move, and nobody has looked
at it.

## Evidence

- Session `6a324133-…` (win-configs), 2026-11-29: `inv deploy.status` printed
  `[deploy] agents-md: …\.agents\AGENTS.md — source has changed since it was deployed` and the same
  for `venv-shims` `python.ps1`.

## Open questions

[NEEDS CLARIFICATION: whether the deployed copies hold hand edits worth keeping, or are simply
behind. `inv deploy.all --name agents-md` shows a diff and asks before overwriting.]

## Recommended direction

1. From a session in power-user-linux-setup on Windows, run `inv deploy.all --name agents-md` and
   `--name venv-shims`, and read each diff before accepting it.
2. Compare the live `estro-issues.svg` with the repo's copy. Either take the repo's version, or
   commit the live one if it's the newer.

## Migrated to

- `plans/2026-12-27-two-settings-files-differ-from-the-repo.md`.
