---
status: idea
updated: 2026-12-29
source_repo: ~/plans
source_session: 5f51a623-1d91-46b7-a6a5-44caa2621db9.jsonl
source_moment: 2026-12-29T12:16:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Lock file upgrade and sync

## Context

The user, 2026-12-29, answering desk card 46 (pin third-party versions?):

> this should work like regular projects. we should have a lock file that is stable, and an upgrade
> command that has a dry run to show what it would upgrade, and an apply flag like we have with
> others for the agents to actually make the change. push back if this would create problems or it
> breaks the rule of least surprise. there should be like with uv a sync command for when manual
> modifications are made, such as adding or removing, but not upgrading wholesale, right?

## Recommended direction

1. A lock file holds the exact version of everything that can be locked. The repo ships a tested
   one; this user's own lock sits beside overrides.toml and is tracked in win-configs.
2. `upgrade`: shows what would move and changes nothing; `--apply` rewrites the lock and installs.
3. `sync`: makes the machine match the config and the lock. Adds what is missing, moves what differs
   from the lock, upgrades nothing beyond it. It shows removals first, and removes only what this
   repo installed and the config no longer names. Unlike `uv sync`, it never removes anything else.
4. Say per source what a lock can hold. GitHub binaries, uv tools, npm, cargo and skills: exact. apt
   and self-updating apps: recorded and reported as drift, not promised.
5. Entries per platform, since Linux and Windows resolve differently.

## Open questions

[NEEDS CLARIFICATION: `inv upgrade` applies at once today and covers agent tooling only
(tasks/upgrade.py). Under this design it shows by default and needs `--apply`. The user asked for
that; `inv self.update`, which offers it, has to follow.]
