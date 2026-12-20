---
status: landed
updated: 2026-12-20
---

# Herdr timeline structured commands

## Context

The user, 2026-12-20: "try to show the chained commands in powershell 7 or bash on separate lines
somehow, with pipes and redirects and other flow elements highlighted, somehow nicely structured, so
it's easier to understand what the command is, i like the slack-style code formatting for the
individual commands". Then: "you should have plenty of different commands in this history, see each
type of approach and how you could make it visually easy to undestands", "i also want highlighting
if it's running a python or powershell or bas script if possible", "subagents show up in another
session, so launch a few here too to measure how they look and what expansions show", and "the
subagents should be at the top".

## Open questions

None.

## Recommended direction

Built: what it does is in `docs/herdr.md`, "Session panel", and why in
`contributing/session-panel.md`.

- [x] Commands laid out as steps and blocks (`shell_layout.py`, `views/script.js`)
- [x] Script tags on the rows and highlighting in the blocks
- [x] A subagent opens to its calls and report; three were launched here to check it
- [x] The reply first in a turn, then subagents, then the rest
- [x] Long scripts and chains open whole in place
- [x] A long request (a subagent's prompt) opens whole
- [x] Close out: the user chose "Expand prompts, close out"

## Migrated to

- `docs/herdr.md`, "Session panel": what a command, a script and a subagent show and how they open.
- `contributing/session-panel.md`: the user's asks, why the splitter is our own, the order of a
  turn's sections and the two subagent traps.
- `plans/2026-12-20-herdr-session-panel-remote-and-later.md`: what is unchecked and what the Reply
  leaves out.

Not migrated: the step list, which the code and the commits say better.
