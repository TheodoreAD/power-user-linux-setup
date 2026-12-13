---
status: in-progress
updated: 2026-11-30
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
- **Cross-platform is a requirement.** It is already recorded in
  `plans/2026-11-25-herdr-session-panel.md` (refiled here from win-configs' store; "we want this to
  be working cross-platform"). That plan reads the same data, and the two should share one helper.
- **This repo on Windows today.** `inv herdr.install-mods` and `inv deploy.*` load on Windows from
  `.venv\Scripts\inv.exe`. `tests/unit/test_herdr.py` already covers Windows paths (`30784a7`).
  `setup.toml`'s `windows-native` tag means "a Linux app duplicating a Windows one", not "installs
  on Windows". Whether `inv deploy.all --name herdr-app` deploys correctly on native Windows has not
  been run.

## What moves where

| **win-configs**                        | **Here**                                | **Notes**                                                                                                                                                                                        |
| -------------------------------------- | --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **`herdr/README.md`**                  | `docs/herdr.md` (new)                   | Install per OS, CLI, settings, Estro and mods, review verdicts, known issues, the Windows restart bug and its workaround, follow-up ideas                                                        |
| **`herdr/settings.json`**              | `config/herdr-app/settings.json`        | Already here without `zoom`. Zoom is per display, so it stays out                                                                                                                                |
| **`herdr/layouts/`, `herdr/patches/`** | `config/herdr-app/`                     | Already identical: delete win-configs' copies                                                                                                                                                    |
| **`scripts/herdr-sessions.py`**        | `config/herdr-app/mods/herdr-sessions/` | Rewritten cross-platform, with a mod beside it (below)                                                                                                                                           |
| **`skills/herdr-remote/`**             | `agent-skills`                          | Every skill is authored there (global `AGENTS.md`). `[packages.agent-skills]` installs every skill there on Linux and Windows, so `[packages.herdr-remote]` is deleted rather than repointed     |
| **Store-held win-configs Herdr plans** | refiled for this repo                   | `herdr-session-panel`, `herdr-mods-enterprise-patch-and-upstream-reports`. The unscoped `professional-herdr-layout` stays unscoped: it describes a separate repo for another setup, not this one |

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

## Progress

- **Steps 1–5 done 2026-11-28**, from Windows: `948a218` (helper), `438dd79` (mod), `563b928`
  (Estro), `661514c` (install task), `ce233c5` (docs). Changes of course: the Estro block is 180px,
  not 140; the interpreter request is `>=3.11`, not `3.11`, so uv takes any installed Python at the
  floor or above; `uv run` costs about 150 ms a call, and `exec` opened no console window.
- **herdr-remote in agent-skills.** Its `assets/` moved into `scripts/` (agent-skills allows
  `references/`, `scripts/` and `evals/` only), it gained `compatibility:` and the disclosure
  section, and its scripts passed ruff there for the first time (30 findings, two `noqa: C901` on
  the doctor functions). Its `evals/` are graded behaviour cases (`case.yaml` + graders), not the
  JSON trigger cases agent-skills' other skills carry; kept as they are.
- **Step 6 done 2026-11-28**: win-configs `071e009` (pointers) and `cea15ca` (removal); agent-skills
  `e654306` and `7d3f552`; `[packages.herdr-remote]` deleted in `67d363e`. The Windows machine now
  has herdr-remote installed globally from agent-skills.
- **2026-11-30, after the first Windows restart with the mod**: herdr-core kept every space this
  time, so Restore skipped them all (the gap section below). Built since, all from Windows and
  pushed:
  - `4b74bc8`: Restore types `claude --resume <id>` into surviving panes.
  - `fe24be3`: the mod offers Restore by itself once per boot, with a new `pending [--once]`
    command.
  - `9ff39b5`, `ed6c136`, `f317cf9`: `docs/herdr.md`.

  The retired controller plan's last check joined the checklist as step 10.
- **Still open**: the Linux checklist below. Windows has rebooted once with the mod (its spaces
  survived), but not since the two 2026-11-30 changes. The next Windows restart is that test: the
  Restore dialog should open by itself and list `resume in tN` lines.

## On the Linux machine, next — do these in order

Written from Windows (2026-11-28, refreshed 2026-11-30), so a Linux session told "do the Herdr Linux
checklist" needs nothing pasted. Tick each item here as it is done, with what it printed, and commit
as you go. Nothing below has been run on Linux yet. These parts are unit-tested only:

- the helper's `/proc` process tree
- its boot time from `/proc/stat`
- its Unix resume command (`<shell> -c 'claude --resume …; exec <shell>'`)
- its POSIX `cd '…' && claude --resume …` line for surviving panes

1. **Pull** this repo and agent-skills. This repo at `e54810a` or later, agent-skills at `7d3f552`
   or later.
2. **Re-source herdr-remote.** Linux installed it from `TheodoreAD/win-configs`, which no longer has
   it, so `skills update` would fail or keep a stale copy. Run
   `npx skills remove -g herdr-remote -y`, then `inv ai.install-skills`, which installs it with the
   rest of agent-skills. Check that `~/.agents/skills/herdr-remote/scripts/hc-via-b64` exists, and
   that `~/.agents/.skill-lock.json` names agent-skills as its source. Then run
   `python3 ~/.agents/skills/herdr-remote/scripts/herdr-remote.py doctor`. It should match its last
   Linux run: the scripts were reformatted and lint-fixed in agent-skills, and that was verified on
   Windows only. `~/.local/bin/herdr-via-wsl` is unchanged; reinstall it from `scripts/` only if the
   doctor says so.
3. **`uv` on Herdr's PATH.** The mod runs `uv run --no-project --python '>=3.11'`. Check that the
   PATH herdr-core started with finds `uv` (`hc exec uv --version`). If not, the mod's label shows
   the error. Fix the PATH rather than the mod.
4. **Take the new Estro.** The layout is seeded, so this machine keeps its old copy. If
   `~/.config/herdr-app/layouts/estro.json` matches the previous version
   (`git show 948a218:config/herdr-app/layouts/estro.json`), delete it. Otherwise it carries your
   own edits: add the `status-row` block by hand instead. Then run `inv herdr.install-mods`,
   `herdr-app do layout.switch '{"name":"estro"}'` and `herdr-app status` (no errors). The status
   bar should show "sessions saved HH:MM" within a few seconds. `install-mods` updates this repo's
   own mods on every run, so herdr-sessions is the current one even if the layout is kept.
5. **Save.** `python3 ~/.config/herdr-app/mods/herdr-sessions/herdr_sessions.py save`, then `list`.
   The Claude session count must equal the number of panes running Claude (`hc ls` shows
   `agent: claude-code`). A miss means the `/proc` walk didn't reach claude from the pane's shell.
   Compare `hc get <t> --json` `pid` with claude's ancestry (`ps -o pid,ppid,comm`).
6. **Restore a test snapshot.** Copy the newest snapshot. In the copy, keep one space, give it a new
   `id` and the name `restore-test`, and keep one Claude pane whose session is not running. Run
   `restore --dry-run <copy>`, then `restore <copy>`. Check: the space and its splits appear; the
   Claude pane resumes that session; after `/exit` the pane stays a shell (the
   `<shell> -c 'claude --resume …; exec <shell>'` form). Close the test space afterwards.
7. **Resume into a surviving pane, without rebooting.** This is how it was tested on Windows:
   - Start a scratch shell with `hc run --bg zsh` and note its address (`tN`).
   - Copy any snapshot. Keep one space whose `id` exists in the live layout (`hc connect --json`
     with `doc.get` `herdr-app`, or just the newest snapshot's ids). Give it one tab with one pane:
     `"terminal": "tN"`, `"live": true`, and a `claude` entry naming a session that has ended but
     whose transcript exists (`~/.claude/projects/*/<id>.jsonl`, not listed in
     `~/.claude/sessions/*.json`).
   - `restore --dry-run <copy>` should print `resume in tN: claude --resume <id>`.
   - `restore <copy>`, then `hc read tN` should show Claude resumed in the session's folder.
   - Clean up: `hc kill tN`, `hc rm tN`.
   - Also check that a pane already running Claude is listed as "nothing to resume".
8. **Palette.** Restore sessions with no snapshot from before this boot shows "Nothing to restore".
   `herdr_sessions.py pending` prints 0 then.
9. **The real reboot** (the gap section below). Before it, have two Claude panes in two spaces, and
   wait for a save (status bar time changes, or run `save`). Reboot, open Herdr, and check:
   - **Spaces:** they survived with the same terminal addresses. Compare `hc ls` with the snapshot's
     `terminal` fields.
   - **Dialog:** the Restore dialog opens by itself once (`fe24be3`) and lists `resume in tN` for
     both.
   - **Restore:** both sessions come back in their folders.
   - **Once only:** closing and reopening the window does not ask again (`pending --once` prints 0).

   If the dialog doesn't appear, run `pending` by hand: a nonzero count means the mod didn't call
   it, and 0 means the matching didn't find the panes.
10. **Better Files on Linux**, carried over from the retired
    `2026-11-26-herdr-controller-skill-and-app.md`: try Open, Show in Finder and Open in editor on a
    file. The code says all three fail (macOS commands on every non-Windows OS, `files/shell.js`);
    if so, the line in `docs/herdr.md` stops saying "not yet tried", and a patch using `xdg-open` is
    a candidate for the upstream-or-fork decision in
    `2026-11-27-herdr-mods-enterprise-patch-and-upstream-reports.md`.

**When every step passes:**

- Fix what the checklist found, in this repo, with tests.
- Remove the UNVERIFIED tag below.
- Make `docs/herdr.md`'s Better Files line say what step 10 showed.
- Once the next Windows restart has shown the dialog too (Progress above), set this plan to `landed`
  and retire it. "Ideas carried over" at the end has no other home, so move those three into a plan
  that stays (a new `herdr-ideas` plan, or the session-panel plan for the PR list) before deleting
  this one.

## Restore and spaces that survive a reboot (built 2026-11-30)

`restore` used to skip any space whose id still existed. That's right when a reboot deletes the
spaces, as Windows did on 2026-11-28. But a kept terminal can come back as a shell with the same
address, and then every space looks "still open" and **no Claude session is resumed**. On Linux this
is herdr-core's documented behaviour. On Windows it happened on 2026-11-30: herdr-core 0.1.22 kept
all 6 spaces and every terminal address (t20–t2n, before and after), Restore skipped them all, and
the 10 sessions were resumed by hand.

What was built (`4b74bc8`, docs `9ff39b5`):

- **Matching.** `resumes_in_place()` matches each saved pane to its live terminal by address.
- **Resuming.** Where the pane held a session, `hc send` types `claude --resume <id>`, after a
  `Set-Location` (PowerShell) or `cd` (POSIX) to the session's folder.
- **Skipped panes.** A pane is left alone when:
  - its terminal is gone;
  - it reports `working` or `blocked`;
  - any Claude process runs under it;
  - the session is running anywhere;
  - the session has no transcript.
- **Why not `foreground`.** Herdr's `foreground` reads `pwsh` even while Claude runs (Windows), so
  the process tree decides.
- **The dialog.** The dry run prints `resume in tN: claude --resume …`, so the confirm dialog lists
  them.
- **The offer.** `fe24be3` adds the once-per-boot offer on top: `pending --once`, called when the
  mod starts.

Unit-tested, and tested live on Windows with a scratch terminal and a scratch state folder. The real
reboot test is step 9 of the checklist above.

[DECISION: resume into the surviving pane with `hc send` rather than closing and recreating the
space: it keeps the user's splits at their sizes, which recreation cannot.]

[UNVERIFIED: that a recovered pane's terminal address survives a Linux reboot as herdr-core's docs
say ("a lost terminal gets a shell in its last folder, with the same address"). It held on Windows
on 2026-11-30. Linux has not been rebooted with the fix.]

### Windows reboot of 2026-12-13: Restore ran and resumed nothing

The first reboot with the offer in place. The machine booted at 06:00 and the Herdr window opened at
14:40. The mod marked the offer as made at 14:40:59, and 12 terminals appeared from 14:41:03, 2
seconds apart (`LAUNCH_GAP`), in spaces with new ids. So Restore recreated all six spaces, but not
one pane got a `claude --resume` argument: each was a plain shell, in the first snapshot after boot
too. The sessions were resumed by hand, the last four by typing `claude --resume <id>` with
`hc send`, matched to panes by tab name.

[PITFALL: `running_claude_sessions()` returns every `~/.claude/sessions/*.json` record without
checking that its pid is alive. A record left behind by a reboot would make `pane_launch()` treat
the session as still running and open a plain shell.]

[UNVERIFIED: that stale records are what happened here. It fits what was seen, but by the time
anyone looked, only live records were left. The other candidate is `herdr-app` dropping the `argv`
given to `space.new` and `tab.new`. To tell them apart: keep the dry-run text of the next offer, or
run a dry run with a fake dead-pid record in a scratch `HOME`.]

To do: count a record as running only when its pid is alive and is a Claude process, with a test for
a leftover record.

[PITFALL: after spaces are lost and recreated by hand or by Restore, their ids and terminal
addresses are all new, so a second Restore from the pre-boot snapshot would create every space
again. Check `restore --dry-run` before running it.]

## Ideas carried over from win-configs' README, not built

win-configs' `herdr/README.md` kept these under "Ideas, not built" and "Follow-up plan". The
upstream bug reports and the fork-or-patch decision are already the store plan
`herdr-mods-enterprise-patch-and-upstream-reports`, and the layout and local-server ideas are the
unscoped `professional-herdr-layout`. Nothing else holds these three:

- **One list of all my open PRs across repos.** None of the mods do it. It is one
  `gh search prs --author @me --state open` call, so a small custom panel would do.
  [Cockpit](https://github.com/quaresc/cockpit) does it, but for macOS and Linux only.
- **Report the Better Tabs naming fix upstream** to munza, with
  `config/herdr-app/patches/better-tabs-launch-names.patch` as the change.
- **An orchestrator agent in the Herdr TUI** (not the desktop app): Claude in a `herdr` pane with
  the official skill (`npx skills add herdrdev/herdr --skill herdr -g`) and a brief to split work,
  start helpers with `herdr agent start <name> --kind claude --pane <id>`, delegate with
  `herdr agent prompt <name> "<task>" --wait --timeout 600000` and collect with `herdr agent read`,
  never approving a blocked helper's prompts for the user. Caveats: agent state is read from the
  screen, so an unrecognised approval dialog can look idle; waits are unbounded without `--timeout`;
  no tmux inside panes.
