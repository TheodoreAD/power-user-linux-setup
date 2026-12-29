---
status: idea
updated: 2026-12-29
---

# Two vm tests fail in a WSL distro

## Context

`uv run pytest tests/unit` in Ubuntu 24.04 under WSL, 2026-12-29: two tests in
`tests/unit/test_vm.py` fail with `[vm] needs Hyper-V, so it runs on native Windows only`
(`test_windows_powershell_loads_its_own_modules_when_started_from_powershell_7`,
`test_a_powershell_error_is_reported_as_text`). Both skip only where `powershell.exe` is not on the
PATH, and WSL's interop puts it there.

## Open questions

None.

## Recommended direction

Skip them by platform, with the mark the other Windows-only tests use.
