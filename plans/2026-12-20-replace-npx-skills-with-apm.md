---
status: idea
updated: 2026-12-20
---

# Could apm replace `npx skills` for installing skills?

## Context

The user, 2026-12-20:

> if the skill isn't installed in the user home, the tab shouldn't appear. we could add a suggestion
> to install it via npx skills or apm. BTW we need a plan to see if we could replace npx skills with
> apm and what the effect of that is, at work npx skills is disallowed because of the marketplace
> aspects. not sure how apm works. i made apm work at work, but i only need something that handles
> the skill lifecycle, and not necessarily the marketplace part, i'm sure we can publish skills to
> marketplaces if we need to separately from the local machine skill
> installation/uninstallation/update etc.

## What is installed with `npx skills` today

`inv ai.install-skills` and `inv ai.update-skills` (`tasks/ai.py`) drive the `skills` CLI for every
`skills` entry in `setup.toml`: one copy under `~/.agents/skills/` and a link or junction per skill
in `~/.claude/skills/`. `scaffoldapy` projects and `agent-skills` document the same command.

## To find out

- What apm is (likely `microsoft/apm`, the Agent Package Manager; confirm with the user) and how it
  installs, updates, pins and removes a skill from a git repo or a local folder.
- Where it writes: a user-wide install for every harness, or only per project?
- Whether it works with no marketplace or registry configured, which is what work allows.
- What changes here, in `agent-skills`, in `scaffoldapy` and in the docs, and what `npx skills` does
  that apm does not.
