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

## Seen again, 2026-12-28

[PITFALL: a test of this against the unfixed shim never ends: `python -` gets `NUL` for stdin, which
Windows treats as a console, and the interpreter outlives the test's timeout. Give the test's `pwsh`
an empty pipe (`input=""`), not `DEVNULL`.]

## State, 2026-12-28

Fixed in `config/venv-shim.ps1`, 3 tests in `tests/unit/test_venv_shim.py` pass. **Left:**
`inv deploy.all --name venv-shims` once the night's sessions are done (every one of them runs
`python` through this file), then retire.

## Recommended direction

Pipe `$input` to the child when `$MyInvocation.ExpectingInput`, and leave the call as it is
otherwise, so a console program keeps the terminal. Test both shapes from `pwsh`, and that an exit
code still comes through.
