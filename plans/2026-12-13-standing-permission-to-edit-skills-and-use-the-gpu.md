---
status: idea
updated: 2026-12-13
source_repo: personal/ataraxia
source_session: 143eccc1-f380-46ac-a219-8bd0a4464e53.jsonl
source_moment: 2026-12-13T13:32:00Z
source_plan: # reports a fact, the user's words
---

# Standing permission to edit skills and use the GPU

## Context

The user gave two standing permissions in a project session. Both are cross-repo preferences, so
they belong in the global agent instructions, whose fragments live in this repo
(`config/agents-md/`). The project repo has recorded its own copy (docs/dev/tooling.md,
docs/dev/skills.md), which other repos never read.

## Evidence

The user, 2026-12-13, verbatim:

> you may always use the gpu. i've already said this before. don't defer work on the gpu unless it's
> already in use by this project on another task. you may always chagne the skills you need on the
> fly and reinstall them if git is clean and on main in their repo.

"i've already said this before": the GPU permission had been given earlier and written nowhere, and
a portrait generation waited a day because of it.

## Open questions

- [NEEDS CLARIFICATION: does the skill permission also lift the global rule "Writing to a repo other
  than the session's" for agent-skills, where every personal skill is authored? The words read that
  way ("in their repo"), and the condition given is that its tree is clean and on main.]

## Recommended direction

Add both to the fragment that owns agent behaviour, with the conditions as the user gave them: the
GPU is used without asking unless another task of the same project holds it; a skill found wrong is
changed in its source repo and reinstalled without asking when that repo is clean and on main. Say
in the "Writing to a repo other than the session's" rule that this is the one standing approval,
once the question above is answered.
