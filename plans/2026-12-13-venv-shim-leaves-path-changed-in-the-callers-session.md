---
status: landed
updated: 2026-12-13
source_repo: personal/repo-tasks
source_session: 84081ab1-d8d6-4570-9a3a-c910b1adc7d9.jsonl
source_moment: 2026-12-13T17:01:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Venv shim leaves path changed in the callers session

## Context

The native Windows venv shim (`[packages.venv-shims]`, the `.ps1` copied per command name) sets
`$env:VIRTUAL_ENV` and prepends the venv's `Scripts` to `$env:PATH`, then runs the program. A `.ps1`
shares its caller's process environment, so both changes stay after it returns.

The next call of the same name in that session then resolves to that venv's `inv.exe`, not to the
shim: after one `inv` in repository A, a `Set-Location` to repository B still runs A's `inv`, with
A's interpreter and A's installed packages. Nothing says so.

## Evidence

Reproduced 2026-12-13 in a sweep over several repositories in one PowerShell 7 call:

- The first `inv` ran in a repository whose venv is Python 3.11 with an older installed version of a
  shared package. Every later `inv` in other repositories reported that older version and wrote it
  into a generated file.
- In a repository whose `tasks/` needs Python 3.12 syntax, `inv configs.pull` then failed with
  `SyntaxError: expected '('`, with the traceback in the first repository's `.venv`.
- The same crash, with its output filtered, had earlier passed for a pull that "did nothing".

`python`, `pytest` and `invoke` use the same shim, so they behave the same way.

## Open questions

None.

## Recommended direction

Restore both variables after the program returns:

```powershell
$oldPath, $oldVenv = $env:PATH, $env:VIRTUAL_ENV
try { ... & $exe @args } finally { $env:PATH = $oldPath; $env:VIRTUAL_ENV = $oldVenv }
exit $LASTEXITCODE
```

The child still inherits both. Add a test that runs the shim twice from two directories with two
venvs in one session and checks the second call ran the second venv.

## Migrated to

- The fix and why it restores: `config/venv-shim.ps1`. The case it guards: `tests/unit/test_venv_shim.py`.
