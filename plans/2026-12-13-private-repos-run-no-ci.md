---
status: landed
updated: 2026-12-13
source_repo: personal/repo-tasks
source_session: 84081ab1-d8d6-4570-9a3a-c910b1adc7d9.jsonl
source_moment: 2026-12-13T16:19:00Z
source_plan:
---

# Tell every agent that private repos run no CI testing

## Context

The global instructions tell agents to run a gate, push and watch CI. On a private repo of the
user's there is now no CI testing to watch, and a session that does not know may re-enable it or
report a push as unverified.

## Evidence

The user, 2026-12-13: "for hekate and all the private repos, disable the CI testing, we don't have
enough minutes. we rely heavily on the tests we run locally, which are the same."

## Open questions

## Recommended direction

One rule in the git-and-commits fragment of `config/agents-md/`: on a private repo of the user's, CI
testing is disabled to save Actions minutes; never re-enable it; before a push run locally what its
CI workflow ran, on Linux or WSL; public repos keep CI.

## Migrated to

- The rule: `config/agents-md/git.md`. Its evidence: `contributing/global-agents-md.md`.
