---
status: idea
updated: 2026-12-26
source_repo: personal/agent-skills
source_session: 677983e2-11f9-4644-b865-3e7cf4a9b85a.jsonl
source_moment: 2026-12-26T16:22:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# A snyk rating of our own skills stops nothing

## Context

The user, 2026-12-26, about the security ratings skills.sh shows when a skill is installed:

> never worry about what snyk says on our machine, we are the only ones building these. worrya bout
> fixing them later to make them appear less problematic to others. i dont' expect they are used by
> others yet.

This is a rule of the machine, so it belongs in the global instructions, made from this repo's
`config/agents-md/` fragments, not in a published skill.

Two limits:

- only skills from the user's own agent-skills repository, never anybody else's;
- only Snyk's rating, not another auditor's (Socket, Gen Agent Trust Hub) and not a refusal for
  another reason.

What was seen the same day: `skills update` refuses a critical rating without `--bypass-audit`,
installs a high or medium one without stopping, and Claude Code's auto mode refused `--bypass-audit`
run by an agent as [Undermining Oversight]. So the rule alone does not let an agent install a
critical-rated skill; that needs the user to run it or a permission rule, which is the user's to
decide.

## Recommended direction

Add the rule, with the user's words, the date and both limits, to the fragment that owns skill
installation; deploy as the repo says.
