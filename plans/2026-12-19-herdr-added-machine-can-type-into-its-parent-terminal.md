---
status: idea
updated: 2026-12-19
source_repo: personal/nexus
source_session: 7ff2feff-6e3b-4347-a7d1-f31f208e644b.jsonl
source_moment: 2026-12-18T22:56:00Z
source_plan:
---

# Herdr added machine can type into its parent terminal

## Context

Found while researching Herdr for the mail and life system. It reports a fact: adding a machine is
not strictly one-way. When a terminal on the controller starts work on an added machine with
`hc run --on`, that machine may then call `terminal.send`, `terminal.get`, `terminal.read` and
`terminal.wait` on that parent terminal. `send` types into it. So the Windows machine can act on
those Linux terminals.

## Evidence

- `herdrdev/herdr-core`, `crates/herdr-core/src/remote.rs`, `const CALLS_BACK` and `from_machine`,
  checked at tag `v0.1.23`
- `--no-parent` on `hc run` avoids the grant; an explicit `--parent` is resolved on the destination
  (`src/remote/run.rs`)
- Not tried live, and whether the herdr-remote setup ever starts Windows work from a Linux terminal
  was not checked

## Open questions

[NEEDS CLARIFICATION: should the herdr-remote docs say so and use `--no-parent`, or is this access
acceptable?]

## Recommended direction

Say it in the skill next to the machine setup, and pass `--no-parent` where Linux starts Windows
work.

## Migrated to

The plans of TheodoreAD/agent-skills, whole, on 2026-12-22: what it recommends is a change to the
`herdr-remote` skill, which lives there.
