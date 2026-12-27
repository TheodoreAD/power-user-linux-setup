---
status: idea
updated: 2026-12-26
source_repo: personal/agent-skills
source_session: 33484baa-8840-4ba6-9549-a37ecd442b96.jsonl
source_moment: 2026-12-26T08:13:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# A skill install command in the global instructions passes `--yes`

## Context

`--yes` on `skills add` and `skills update` also goes past a critical security rating from skills.sh
(read in the source of CLI 1.12.2 on 2026-12-26). That day an `add ... --yes`, passed by an agent to
get past the prompts, installed a skill that skills.sh rated critical hours later. agent-skills'
`skill-authoring-taudelta` now says to leave it out.

The global instructions carry
`npx skills add ./skills --agent universal claude-code --skill '*' --yes` (the fragment behind
"Setting up a repo's agent instructions and skills"). That one passes over nothing, because a local
path is not audited, but it reads as the pattern to copy.

**Looked up on 2026-12-27: this repo's own tasks pass the flag, always.** `tasks/ai.py:247` runs
`skills add <source> --global --yes` for `inv ai.install-skills`, with and without `--skill`, and
`tasks/ai.py:1006` runs `skills update --global --yes` for `inv ai.update-skills`, which
`inv upgrade` runs too. So the ordinary way of installing goes past a critical rating without a
word.

## Open questions

None.

## Recommended direction

In that fragment, say that `--yes` belongs to the local-path form alone: for `<owner>/<repo>`
sources and for `skills update` it also passes the security rating, an agent needs no flag, and a
flagged skill is the user's to decide. Look for the flag in this repo's own install tasks at the
same time.
