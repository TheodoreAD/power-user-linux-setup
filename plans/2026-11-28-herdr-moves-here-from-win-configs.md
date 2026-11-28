---
status: in-progress
updated: 2026-11-28
source_repo: personal/win-configs
source_session: 6a324133-9a1e-4a22-a208-5819579cb955.jsonl
source_moment: 2026-11-28T18:45:00Z
source_plan:
---

# Herdr moves here from win-configs

Everything Herdr in win-configs moves to this repo, which becomes its one home for Linux and
Windows. That covers the docs, the settings, the layout and mods, the herdr-remote skill, and the
new `herdr-sessions` tool, which saves spaces and Claude sessions and rebuilds them after a reboot.
Afterwards win-configs keeps only a pointer. This is the first piece of a wider direction the user
stated: "in the end most things from win configs need to go to that project anyway."

## Context

- **Why now.** On 2026-11-28 a Windows restart deleted every Herdr space. herdr-core 0.1.22 recorded
  each kept shell as `exited` (exit code 1) within six seconds of the shutdown starting, not as
  lost, so it closed the panes, then the tabs, then the spaces. win-configs `fa7f9b0` documents it.
  win-configs `360a828` added `scripts/herdr-sessions.py` (save / list / restore / schedule). The
  user then asked for it as a Herdr mod. A mod has to sit in the Estro layout, whose source is this
  repo, so the user chose to move all of Herdr here first.
- **The user's condition.** "make sure the other side doesn't have anything newer so we don't lose
  work." Checked 2026-11-28, both repos clean and at their remotes. `config/herdr-app/`
  `layouts/estro.json`, `layouts/estro-issues.svg` and `patches/better-tabs-launch-names.patch` are
  byte-identical to win-configs' `herdr/` copies. `settings.json` differs only by win-configs'
  `zoom: 1.2`, which `setup.toml` leaves out on purpose. This repo's Herdr commits (`e69d88a`,
  `d583d9f`, 2026-11-27) are already reflected in win-configs' `herdr/README.md` ("On Linux").
  Nothing here is newer than win-configs.
- **Cross-platform is a requirement.** It is already recorded in the store-held win-configs plan
  `2026-11-25-herdr-session-panel.md` ("we want this to be working cross-platform"). That plan reads
  the same data, and the two should share one helper.
- **This repo on Windows today.** `inv herdr.install-mods` and `inv deploy.*` load on Windows from
  `.venv\Scripts\inv.exe`. `tests/unit/test_herdr.py` already covers Windows paths (`30784a7`).
  `setup.toml`'s `windows-native` tag means "a Linux app duplicating a Windows one", not "installs
  on Windows". Whether `inv deploy.all --name herdr-app` deploys correctly on native Windows has not
  been run.

## What moves where

| **win-configs**                        | **Here**                                | **Notes**                                                                                                                                                   |
| -------------------------------------- | --------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **`herdr/README.md`**                  | `docs/herdr.md` (new)                   | Install per OS, CLI, settings, Estro and mods, review verdicts, known issues, the Windows restart bug and its workaround, follow-up ideas                   |
| **`herdr/settings.json`**              | `config/herdr-app/settings.json`        | Already here without `zoom`. Zoom is per display, so it stays out                                                                                           |
| **`herdr/layouts/`, `herdr/patches/`** | `config/herdr-app/`                     | Already identical: delete win-configs' copies                                                                                                               |
| **`scripts/herdr-sessions.py`**        | `config/herdr-app/mods/herdr-sessions/` | Rewritten cross-platform, with a mod beside it (below)                                                                                                      |
| **`skills/herdr-remote/`**             | `agent-skills`                          | Every skill is authored there (global `AGENTS.md`). `[packages.herdr-remote]` changes its `repo` from `TheodoreAD/win-configs` to `TheodoreAD/agent-skills` |
| **Store-held win-configs Herdr plans** | refiled for this repo                   | `herdr-session-panel`, `herdr-mods-enterprise-patch-and-upstream-reports`; the unscoped `professional-herdr-layout` gets `repo:` set                        |

## Open questions

[DECISION: Windows runs this repo's Herdr parts by hand, with `inv herdr.install-mods` and
`inv deploy.all --name herdr-app` from a checkout, documented in `docs/herdr.md`. A native-Windows
`inv setup` is its own plan. The user chose this on 2026-11-28.]

[DECISION: The herdr-remote skill moves to agent-skills in this pass. The user chose this on
2026-11-28.]

[DECISION: The mod runs `save` while the Herdr window is open. When the window is closed the layout
cannot change, but a `/clear` still changes a pane's session id unseen. Accepted: the next save
after the window reopens catches it. The Task Scheduler route (`schedule`) is dropped.]

## Recommended direction

1. **The helper, cross-platform.** `herdr_sessions.py`, stdlib only, Python ≥3.11 with a version
   guard. Same commands as win-configs' script minus `schedule`. Process tree: Windows via
   `CreateToolhelp32Snapshot` (as now), Linux via `/proc/<pid>/stat`, macOS via `ps -axo pid,ppid`.
   State in `$XDG_STATE_HOME/herdr-sessions/` on every OS. Restore's resume command takes the shell
   from the saved argv as now, falling back to `$SHELL -c` (Unix) or `pwsh -NoExit -Command`
   (Windows). Unit tests with fixture `hc` replies and session files, under `tests/unit/`.
2. **The mod.** `config/herdr-app/mods/herdr-sessions/`: `main.js`, `mod.json`, the helper. A timer
   runs `save` every 2 minutes (`exec`, skipped while `checking()`). A small label shows "saved
   20:31" or the last error. Palette entries: **Save sessions now** and **Restore sessions**.
   Restore asks first, and shows the dry-run list in a confirm dialog. The interpreter:
   `exec("uv",
   ["run", "--no-project", "--python", "3.11", helper, ...])` works on both OSes. On
   Windows a bare `python` is a PowerShell shim that `exec` cannot run. Verify the cost of `uv run`
   per tick, and whether `exec` opens a console window on Windows.
3. **Estro.** Make `status` a row holding `workspace-status` and a ~140 px `herdr-sessions` block.
   One layout for both machines, identical as now.
4. **Install.** `inv herdr.install-mods` also copies this repo's own mods (no pin, since they are
   reviewed here). `test_herdr.py` covers it.
5. **Docs.** `docs/herdr.md` from win-configs' README, rewritten for both OSes. This repo's
   `AGENTS.md` gets no copy, only what fires elsewhere, if anything.
6. **win-configs.** Delete `herdr/`, `scripts/herdr-sessions.py` and `skills/herdr-remote/`. Replace
   `herdr/README.md` with a short pointer, and update the main README's links and the setup log's
   references. Unregister nothing: the scheduled task was never registered.
7. **Verification.** On Windows: `inv quality.precommit`, `inv herdr.install-mods`,
   `herdr-app check` on the mod, a save visible in `list`, and a restore of a test snapshot (as was
   done for win-configs `360a828`). On Linux: the same from the Linux machine. Then a real reboot on
   Windows.

Commit order: helper + tests, mod, Estro, install task, docs, then the win-configs removal last, so
nothing is ever in neither repo.
