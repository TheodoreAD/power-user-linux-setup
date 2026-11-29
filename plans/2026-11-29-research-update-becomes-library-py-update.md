---
status: idea
updated: 2026-11-29
source_repo: personal/agent-skills
source_session: 4c7ce63f-99c4-4230-9f5b-a78644ce587a.jsonl
source_moment: 2026-11-29 # the backlog measurements, "the filing this block calls for is still to be made"
source_plan: plans/2026-09-07-research-library-clone-size.md
---

# `research-update` becomes a one-line call into `library.py update`

## Context

power-user-linux-setup deploys `config/research-update.sh` to `~/.local/bin/research-update`, a
refresher that loops every entry under `$RESEARCH_HOME/repos/` with `git fetch --depth 1`. It was
last changed 2026-08-19. Since then the research-library skill gained `library.py update` (its
`cmd_update`), which refreshes each entry **at its own recorded depth**, reading the `depth:` field
in the entry's `SOURCE.md`.

So there are now two implementations of one guarantee, and the older one is the dangerous one. It
reads no provenance, so it truncates an entry deepened on purpose back to depth 1, with no warning.
agent-skills' `plans/2026-09-07-research-library-clone-size.md` records the case: an entry at 436
commits, deepened to read a dependency's constraint history, whose `SOURCE.md` already says why.

That plan asked for this filing ("the wrapper should become a one-line call into the skill's script,
which is a change in another repo and therefore filed rather than made from here"). A search on
2026-11-29 found none in this repo's plans, its git history or the store. The only related plan is
`2026-09-02-research-update-could-end-with-a-library-check.md`, which is about ending the wrapper
with `library.py check`.

## Evidence

- agent-skills `plans/2026-09-07-research-library-clone-size.md`, sections 5 and 6, and its
  research-update block's "Measured 2026-11-29" paragraph.
- `skills/research-library/scripts/library.py`, `cmd_update` and `update_one`.

## Open questions

None for the user.

## Recommended direction

Replace the body of `config/research-update.sh` with one call to the installed skill's script, so
there is one implementation:
`python3 ~/.agents/skills/research-library/scripts/library.py update "$@"`. Keep the wrapper's name,
so anything that calls `research-update` keeps working. Fold in the related idea from
`2026-09-02-research-update-could-end-with-a-library-check.md` (end with `library.py check`) in the
same change, or retire it there. Then tell agent-skills, so its plan's block can be settled.
