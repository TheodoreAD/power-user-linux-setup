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

## The list to judge (2026-12-31)

The user asked to see it first. **Nothing has moved.** The file on this Windows PC is 57,500
characters. Each rule below would leave a line or two behind, so the saving is what goes, estimated
to the nearest hundred.

| **Rule, in a few words**                                                 | **Would go to**                    | **What could be missed**                          |  **Saved** |
| ------------------------------------------------------------------------ | ---------------------------------- | ------------------------------------------------- | ---------: |
| **1. How to split a commit, write its body and trailers**                | a new skill on committing          | thin bodies or broken trailers when not loaded    |      5,000 |
| **2. Regenerated files are committed; CI never commits them**            | `invoke-task-conventions`          | a regeneration wired into a routine task          |      1,700 |
| **3. How a repo's `AGENTS.md` and skills are laid out**                  | `skill-authoring`                  | a `CLAUDE.md` added to a repo                     |      1,500 |
| **4. How skills are installed on this machine**                          | `skill-authoring`                  | an installed copy edited by hand                  |        900 |
| **5. Pilot a convention before sharing it**                              | `skill-authoring`                  | little                                            |        600 |
| **6. Carry knowledge in `AGENTS.md` and skills, not in vendor features** | `skill-authoring`                  | a design built on one vendor's feature            |        600 |
| **7. Global config over repo config; teach, don't enforce with hooks**   | `skill-authoring`                  | a hook proposed for a repo                        |        800 |
| **8. Force-push leases and checking what a remote really has**           | the new commit skill               | a stale remote branch trusted                     |        900 |
| **9. Other sessions' changes in a shared tree** (shortened, not moved)   | stays, without the explanations    | the reasons, so an agent may argue with the rule  |      1,200 |
| **10. The PowerShell form of a commit command**                          | the new commit skill               | one failed commit, then loaded                    |        700 |
| **11. Check Linux behaviour in WSL**                                     | this repo's `docs/wsl.md`          | in other repos, an agent not knowing it may       |        700 |
| **12. Changing a tool's versioning or defaults**                         | `python-conventions` (there)       | a default changed for tools not written in Python |        600 |
| **13. XDG folders for our tools on every OS**                            | `skill-authoring` (table is there) | an `%APPDATA%` path in a new script               |        900 |
| **14. How a tool reads an API key** (the two bans stay)                  | `python-conventions`               | the two error messages done differently           |        800 |
| **15. Probing that a dependency is absent**                              | `python-testing-conventions`       | a probe that passes wrongly                       |        600 |
| **16. Run the test suite, keep tests out of the real home**              | `python-testing-conventions`       | a test writing into the home folder               |      1,100 |
| **17. Where research and work notes go** (no Artifacts stays)            | `nexus-brain`                      | a note in the wrong vault                         |        500 |
| **18. Write a plan for design work, keep it current, close out a batch** | `plan-conveyor`                    | a long task without a plan, the likeliest miss    |      1,200 |
| **Total**                                                                |                                    |                                                   | **20,300** |

That leaves about 37,000 characters, **a third less, not half**.

**Kept on purpose**, though some are long: Google Drive, private names and personal details, client
roots, secrets never printed or filed, the Windows shell, when to ask and how to reply. Harm from
missing one of these cannot be undone, or they hold in nearly every session.

**The riskiest three** are 1, 16 and 18: they apply often, and a skill is read only if the agent
thinks to load it. Each could move alone and be checked for a week.

## Open questions

- [NEEDS CLARIFICATION: Which rows of the list may move? Recommended: all but 1, 16 and 18 first,
  then those three one at a time. Without an answer nothing changes.]
