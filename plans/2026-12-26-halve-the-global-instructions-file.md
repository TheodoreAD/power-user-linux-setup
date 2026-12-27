---
status: idea
updated: 2026-12-26
source_repo: personal/agent-skills
source_session: 376dd49a-7bb0-4d10-800c-5903295cca53.jsonl
source_moment: 2026-12-26T19:09:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Halve the global instructions file

## Context

Measured on 2026-12-26 over five days of transcripts on one machine: the rules every session reads
cost 5.2% of all that main sessions spend, and the global instructions file is 56,000 of some 73,000
characters of them (894 lines). Subagents that load it pay again. Claude Code's own advice is under
200 lines. The numbers and how they were taken are in the dev vault,
30-resources/knowledge-tooling/plans-harvest-and-orchestration-as-one-system.md, and in
agent-skills, plans/2026-12-26-one-system-for-plans-harvest-and-orchestration.md.

## Recommended direction

Halve the global file: some 2% less for every session. Go through config/agents-md/ rule by rule. A
rule stays when it holds in most sessions and an agent would go wrong without it. A rule for one
kind of task (commit trailers in detail, regenerating files, Google Drive, writing a tool) moves to
the skill or reference that is read when that task comes. Measure again with carried.py beside the
agent-skills plan.

## Open questions

- [NEEDS CLARIFICATION: Which rules may leave the global file? Recommended: propose the list to the
  user first, since each rule has a reason on record. Without an answer nothing changes.]
