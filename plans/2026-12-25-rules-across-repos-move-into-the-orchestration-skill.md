---
status: landed
updated: 2026-12-25
source_repo: personal/agent-skills
source_session: 908b10c7-5863-44ee-b3d7-85e5a511d9d8.jsonl
source_moment: 2026-12-25T13:27:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Rules across repos move into the orchestration skill

## Context

The user asked on 2026-12-25 for these rules to live in the orchestration skill, and for changes
made to a repo from outside it to stop, now that a session can be opened and driven in each repo.
They later added that they keep the right to have an agent work in another repo, but not as a daily
habit.

The skill `parallel-agents-taudelta` holds the rules since agent-skills `52ae2dd` and is installed
on Windows. The fragments in `config/agents-md/` still say the old thing: an approved edit in
another repo is fine, and `bash.linux.md` explains how to run another repo's tools from outside.

## Evidence

The research, the counts and the design are in agent-skills' plan
`2026-12-25-agents-stay-in-their-repo-and-two-ways-to-orchestrate.md` in the plans store. Its
section "Proposed wording for the global instructions" is the wording the user was shown.

## Open questions

[DECISION: yes, with a condition, the user on 2026-12-25: a session that an agent started must be
closed by that agent, reliably, so the user never cleans up what they did not start, while what they
started themselves may stay as long as they need it. The wording has a sentence for it, under
"Starting a subagent or another session". Deploy only after the skill with `tidy` is installed.]

## Progress

- Step 8 done: `9e25696`.
- Steps 1 to 6 committed on this branch, not pushed. The driver reads the diff before any push or
  deploy (step 7).
- Step 6: declared for Linux only. The Windows copy is `win-configs`' and is not filed there yet.
- Left for the driver to decide: `claude-code-guide` was in the removed built-in subagent rule and
  the skill's limit does not name it.

## Recommended direction

1. `bash.md`: "Writing to a repo other than the session's" becomes "Working on something that
   belongs to another repo", with that wording.
2. `agent-knowledge.md`: "Starting a subagent" becomes "Starting a subagent or another session",
   with that wording. Check that everything it loses is in the skill: how many agents may run, cheap
   look-ups, naming a stronger model with a reason, no subagents of a subagent's own.
3. `agent-knowledge.linux.md`: "Writing a prompt for a built-in subagent" goes. Its text is in the
   skill's list of limits to paste.
4. `bash.linux.md`: the sentence "Exactly one chain shape is fine:
   `cd <other repo> && <one command>`" goes. "Running a read-only command against a different repo"
   keeps only `git -C <path>` for reading; the recipes for another repo's `inv` and `pytest` go.
5. Follow what `config/agents-md/README.md` and `contributing/global-agents-md.md` ask for:
   evidence, order, headings that other rules cite by name. Search the repo for the old headings.
6. Declare `~/.config/parallel-agents-taudelta/config.toml` where this repo keeps such files, with
   `[start] writable = ["~/vaults/dev"]`. It was written by hand on Windows on 2026-12-25. If
   Windows files belong in `win-configs`, say so instead.
7. Deploy on Windows with `inv deploy.all --name agents-md`, and compare the deployed files with the
   fragments. Linux gets it at its next run.
8. A commit of its own, not waiting for the wording: move `_TSUKIMORI_TAG` from v0.3.1 to v0.4.0.
   That release has the tab titles (herdr-tsukimori #118) and the timeline change (#117), which are
   loaded on Windows already. Until the pin moves, `inv herdr.install-mods` puts the old mods back.
   The install reads only the tag (`tasks/herdr.py`), and `_TSUKIMORI_COMMIT` beside it holds the
   reviewed commit: read the difference between the two tags before changing it.

## Verification

A fresh session, asked for something that needs a change in another repo, files a plan and starts a
session there, and does not edit it or stop.

## Migrated to

- The rules: `config/agents-md/`, commit `b0c26f5`, pushed with `5fb84fa`.
- Why, and what went: `contributing/global-agents-md.md`, under "Working on something that belongs
  to another repo", "Running a read-only command against a different repo" and "Starting a subagent
  or another session".
- The skill's config: `config/parallel-agents-taudelta.toml` and the comment at its declaration in
  `setup.toml`. The driver files the Windows copy for `win-configs`.
- Step 8: `_TSUKIMORI_TAG` in `tasks/herdr.py`, `9e25696`.
- Deployed on Windows on 2026-12-25, every copy equal to the assembled fragments. Linux gets the
  text and the config at its next deploy, and no plan stays open for that.
- Not migrated: the check above with a fresh session was not run. agent-skills' plan counts changes
  made in other repos again from 2027-01-08, which measures the same thing. `claude-code-guide`,
  missing from the skill's limit for built-in agents, is the driver's to add there.
