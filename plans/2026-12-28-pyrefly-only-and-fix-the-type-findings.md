---
status: landed
updated: 2026-12-29
source_repo: personal/repo-tasks
source_session: 31ddeb65-e093-4fa6-bac3-cdb703813430.jsonl
source_moment: 2026-12-28T12:16:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Pyrefly only and fix the type findings

## Context

The user, 2026-12-28, answering desk card 18:

> fix all the typing issues in the projects where the new tool finds failures. we also need to make
> sure we have the new lsp up and running if we no longer use the basedpyright lsp. the old tool
> should be removed, we have git history anyway. having two type checkers could be confusing and
> counterproductive, and would need more code to decide which to use. make sure everything works on
> windows. use vms and wsl if needed.

The new tool is pyrefly. repo-tasks has removed basedpyright (next release, 0.20.0): `configs.pull`
no longer writes `pyrightconfig.json`, it writes `pyrefly.toml` where absent, `[pyright] unchecked`
is now `[typecheck] unchecked`, `[pyright] extra-include` is gone (edit `project-includes`), and the
dev-group manifest no longer lists basedpyright. The language server is power-user-linux-setup's and
is not part of this plan.

## Found (surveyed 2026-12-28 from repo-tasks, on Windows, nothing edited)

pyrefly: 0 findings on its own config. With `--python-platform windows`: 10 (POSIX-only calls in
tasks/claude_daemon.py, secret.py, util.py, tests/containers/drive.py, test_claude_daemon.py; a
Linux-setup repo, so decide per module whether it must run on Windows). basedpyright left:
contributing/ pages, one comment in repo-tasks.toml; pyrightconfig.json was still tracked at the
survey (the setup counter may have removed it since, develop 6d2b521).

## Progress, 2026-12-29

Branch `feature/pyrefly-only`: repo-tasks v0.20.0, basedpyright gone, pyrefly at 0 findings under
`--python-platform linux` and `windows`, Windows gate green (1337 passed, 46 skipped). The WSL gate
failed on two `test_vm.py` tests that ran there through WSL's interop; they are now skipped by
platform. Landed as pull request 22 (`473ff5c`).

`inv configs.check-include` names two Python files under `config/` that no checker reads. Adding
them shows `keyring` imports that resolve only inside the keyring tool's own environment; left as it
was.

## Recommended direction

1. Bump repo-tasks to 0.20.0 or later, `inv configs.pull`, `inv configs.migrate` if it says so.
2. Delete `pyrightconfig.json`, `basedpyright` from the dev group (`inv deps.lock`, `inv venv.sync`)
   and every `# pyright:` comment (pyrefly does not read them).
3. Rename `[pyright]` in `repo-tasks.toml` to `[typecheck]`; move any `extra-include` into
   `project-includes`.
4. Rewrite docs and code that name basedpyright, except where history is told.
5. Gate on Windows and in WSL. A search for `basedpyright` finds only history.
6. Fix the findings below. `ensure-deps` adds nothing already declared, so check `pyrefly` is in the
   dev group.

## Migrated to

- `contributing/quality-tooling.md`, "Type checking: pyrefly": one checker, and how platform code is
  written for it.
- `plans/2026-12-27-counter-pins-release-and-other-agents.md`: the two `config/` files no checker
  reads.
- Not migrated: the survey of findings, which the code now answers.
