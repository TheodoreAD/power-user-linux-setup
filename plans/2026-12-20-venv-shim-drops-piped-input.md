---
status: idea
updated: 2026-12-20
---

# The Windows venv shim drops piped input

## Context

Seen 2026-12-20 in Claude Code's PowerShell tool: `@'…'@ | python -` did not run the piped script
but sat in an interactive interpreter until the task was stopped. `python` there is
`config/venv-shim.ps1`, which runs the real one with `& $exe @args` (and `& $next.Source @args`) and
never passes `$input` on. The same should hold for `pytest`, `inv` and `invoke`, which are the same
file.

[UNVERIFIED: that the missing `$input` is the whole cause; it was read from the script, not tested.]

## Recommended direction

Pipe `$input` to the child when `$MyInvocation.ExpectingInput`, and leave the call as it is
otherwise, so a console program keeps the terminal. Test both shapes from `pwsh`, and that an exit
code still comes through.
