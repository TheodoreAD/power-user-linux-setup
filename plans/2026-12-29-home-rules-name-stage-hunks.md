---
status: landed
updated: 2026-12-30
source_repo: agent-skills
---

# The home instructions could name stage-hunks.py

## Context

`config/agents-md/`'s git rules say that two concerns in one file are separated by copying the file
to the scratchpad, editing it down, committing, and restoring it. Since 2026-12-29,
`parallel-agents-taudelta` in agent-skills (commit f235683) ships `scripts/stage-hunks.py`, which
stages only some of a file's changes without an interactive `git add -p`.

## Recommended direction

Once the installed skill has the script, try it from there, then have the rule name it in place of
the manual steps. Keep the gate run on the intermediate state, which the script does not replace.

## Progress, 2026-12-29

The script is installed (agent-skills `7c74f4b`) and did its job on a throwaway repository: one of
two hunks committed, the other left in the working tree. Its commit goes without paths, which the
rule has to say, since a pathspec commit takes the whole file. Waiting for the user's yes: it
changes a global rule.

The user said yes on 2026-12-30, and the rule is changed and deployed.

## Migrated to

- The rule: `config/agents-md/git.md`, "Committing multi-part work".
- What was tried, and why the copy method stays: `contributing/global-agents-md.md`, under the same
  heading.
