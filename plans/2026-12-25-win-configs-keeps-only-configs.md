---
status: idea
updated: 2026-12-25
---

# win-configs keeps configs, and what does something moves out

## Context

The user, 2026-12-25: _"we don't keep dotfiles repos for the computers we have, we have win-configs
but that's a mess, and we probably have plans to bring everything there that DOES something to this
repo, and only keep, well, configs there."_ The direction was already decided in
`plans/2026-12-23-spowse-on-windows-and-test-vms.md`: `win-configs` ends as a dotfiles repo at most.
No plan yet says where each piece goes. This is that list.

## What does something there today

By name, from its folders on 2026-12-25. Each needs a look before it moves.

- **`skills/drive-salvage`** (saves everything personal from an old drive): not a machine setup. It
  belongs in `agent-skills`, where every other shared skill is, or next to the backup system once
  that exists.
- **`scripts/claude-session-extract.py`**, **`scripts/stage-hunks.py`**: agent and Git helpers.
  `agent-skills`, or gone if something newer does it.
- **`scripts/set-refresh.py`**: a Windows setting. A `windows` task here, if anybody but its author
  would want it.
- **`scripts/check-readme-blocks.py`**: that repo's own check. It stays or goes with the README's
  code blocks.
- **`claude/`, `git/`, `ssh/`, `pycharm/`, `scripts/profile.ps1`**: configs. They stay, unless this
  repo already deploys the same file.
- **`docs/setup-log-2026-11.md`**: a record of one real machine. It belongs in the private vault.
  The repo is public.

[PITFALL: `win-configs` is public, so a move out of it does not take back what its history already
shows.]

## Open questions

[NEEDS CLARIFICATION: one configs repo for both systems, or none, with this repo's `config/` as
defaults and the machine's own choices in a private place?
`plans/2026-08-29-dotfiles-repo-config-lifecycle.md` works on the layering.]

## Recommended direction

1. Read each piece, and settle the list above with the user.
2. Move one at a time: added in the new home, installed and tried, then removed from `win-configs`.
3. Rewrite its README down to what is left.
