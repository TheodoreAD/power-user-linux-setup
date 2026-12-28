---
status: blocked on the Linux machine
updated: 2026-12-28
source_repo: a private repo
source_session: 9faef8b3-ebf2-443f-a078-6a1c486fb3ea.jsonl
source_moment: 2026-12-10T11:56:00Z
source_plan: 2026-12-10-nexus-brain-skill.md
---

# Keep plans current while working

## Context

Plans are often written late, so the user has to watch for compaction, stop the work, ask for a save
and compact by hand.

Related and already open in `agent-skills`:
`plans/2026-09-29-migrate-keeps-depth-reads-the-conversation-and-checks-currency.md`, which repairs
a late consolidation. Writing as the work goes is what makes one rarely needed.

## Evidence

The user, 2026-12-10: "currently i'd like everything to keep plans up to date all the time as it
works through them, so i don'thave to watch out for compaction all the time, stop agents, tell them
to save, then compact myself."

## Open questions

[DECISION: The rule is in the global instructions only, since a skill's rule applies only once the
skill is loaded. Shipped 2026-12-10 in `config/agents-md/collaboration.md`, "Working through a task
of more than a couple of steps", with its evidence in `contributing/global-agents-md.md`, and
deployed on the Windows PC.]

[UNVERIFIED: Whether a compaction keeps the active plan's path and next step, now that the sentence
asking for it is in the global file without the documented "Compact instructions" heading. Check the
summary after the next few compactions.]

[DEFERRED: Deploy on the Linux PC, with `inv deploy.all --name agents-md`.]

## Recommended direction

One short global rule, no hook:

> For any task with more than a couple of steps, keep a plan and update it as each step finishes and
> before asking the user anything: what is done, what is next, decisions with the user's words, and
> what was tried and failed. A fresh session should be able to continue from the plan alone.

Plus compact instructions: keep the active plan's path, its next step, and anything not yet written
into it.

The wording is on trial in a private repo's own instructions since 2026-12-10. The global file is
already far past its size reference, so find what this can replace: some of the end-of-session
consolidation and loose-end guidance exists because plans were written late.

If `plan-conveyor` takes the detail, file that for `agent-skills`. Its `note` command already
records single items as they happen, into a per-session ledger rather than the plan.
