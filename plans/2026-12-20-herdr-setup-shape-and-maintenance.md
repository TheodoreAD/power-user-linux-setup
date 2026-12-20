---
status: idea
updated: 2026-12-20
---

# Herdr setup: what it is as a whole, how to package it, what it costs to keep

## Context

The user, 2026-12-20: "launch a subagent to figure out the entire set of things we are using now,
estro, better whatever, our own mods, how they link with other things we have like plans, and see
how that makes sense as a whole, and in what format/packacing we could shape what we have, and how
much of maintenance burden all these things could be depending on the choices. make sure to have a
plan for this, if we don't already."

No earlier plan covered the whole; the other `plans/*herdr*.md` each own one piece.

## Open questions

- [NEEDS CLARIFICATION: who are this repo's own mods for? (a) you only: stay as now; (b) also
  others, for the two that stand alone, `herdr-sessions` and `mononoke-forest`, listed in the
  gallery; (c) everything, as a separate mods repo.]
- [NEEDS CLARIFICATION: move the `munza/herdr-mods` pin from `1abf487` to `35425e6`? (a) now: gets
  the Better Files quoting fix, Linux file actions and the tab naming fix, costs a security review
  and re-porting the sidebar patches; (b) stay pinned until something needs it.]
- [NEEDS CLARIFICATION: how to carry changes to upstream mods? The 2026-11-27 plan records "patches
  go in a fork or upstream, never into the installed copy", and since then patches have gone into
  the installed copy, by script. (a) keep patch files and change that decision; (b) fork munza and
  pin the fork; (c) offer panel memory and project grouping upstream first, patching meanwhile.]
- [NEEDS CLARIFICATION: keep the PRs tab (Branch PR)? (a) keep; (b) drop it from Estro, which
  removes the only Go build step and 4,300 lines to re-review. This repo commits straight to its
  default branch, so the tab has little to show here; other repos of yours may differ.]

## Recommended direction

Keep it in this repo as one unit, a **Herdr profile** (layout, pins, patches, own mods, installer,
tests). Do not split it while it changes this fast. The burden sits in two places: patches on Better
Sidebar, and the session panel's reading of Claude Code's undocumented files. Packaging fixes
neither.

Measured 2026-12-20 on Windows (app 0.1.21, core 0.1.23), repo at `6e2e144`. Another session was
editing the Herdr files at the time, so line counts drift.

### Inventory

| **Layer**                  | **What**                                                                                                           | **Size**                                 | **In Estro**                       |
| -------------------------- | ------------------------------------------------------------------------------------------------------------------ | ---------------------------------------- | ---------------------------------- |
| **Shipped by the app**     | 24 mods, rewritten on every app start; layouts `main`, `terminals`, `win98`                                        | ~9,200 lines                             | 2 placed, ~9 called, rest idle     |
| **munza, pinned**          | better-sidebar, -tabs, -files, -changes, -config, -icons, branch-pr                                                | ~17,600 lines, plus icons                | all (config and icons as helpers)  |
| **jankeesvw, pinned**      | issues                                                                                                             | ~1,000 lines                             | yes                                |
| **Our patches**            | projects, panel memory, launch names, creatures (x3); a seventh, sidebar names, uncommitted                        | 6 files, +88/-99; seventh +18/-12        | yes                                |
| **Our additions**          | project grouping (2 files in better-sidebar); `shared/creature.js`, copied into 4 mods                             | 430 lines                                | yes                                |
| **Our mods**               | session-panel                                                                                                      | 3,600 lines, 26 icons                    | yes                                |
|                            | herdr-sessions                                                                                                     | 830 lines                                | yes                                |
|                            | mononoke-forest, with the creature font                                                                            | 360 lines, `creatures.txt` 480           | yes                                |
| **Our look and config**    | `estro.json` (a clone of `main` 0.1.13) and an icon; themes `mononoke`, `mononoke-mist`; `settings.json`           | 310 + 90 lines                           | themes unused (graphite and paper) |
| **Our tooling**            | `tasks/herdr*.py`, `creature_font.py` (`install-mods`, `reload-mod`, `outline`, `shot`, `render-creatures`); tests | 660 lines; ~2,400 test and harness lines | n/a                                |
| **Outside this mod setup** | `[packages.herdr-app]` (unpinned, self-updates); `herdr-remote` skill (agent-skills)                               | skill script 1,200 lines                 | n/a                                |

Shipped mods Estro uses: `workspace-chrome` and `workspace-status` in the layout; `menu`,
`new-menu`, `worktree` and the overlays (picker, confirm, prompt, toast, help, machine-add) on call.

### How it connects

```text
tasks/herdr.py  --clone at pin, patch, copy-->  ~/.config/herdr-app/  <--names mods--  estro.json

Claude Code --writes--> ~/.claude/projects/*.jsonl        ~/.claude/sessions/<pid>.json
                                 |                                  |
session-panel  -->  session_data.py  --imports-->  herdr_sessions.py  -->  hc, herdr-app do
      |                   |--> plans.py (plan-conveyor), git
      |--> hc send "... plans.py guide clarify"

mononoke-forest --font, shared spirit salt--> creature.js in sidebar, tabs, changes, session-panel
```

| **Link**                      | **Between**                                          | **If the other side changes or is missing**                 |
| ----------------------------- | ---------------------------------------------------- | ----------------------------------------------------------- |
| **Python import by path**     | session-panel needs herdr-sessions beside it         | panel finds no session                                      |
| **Font and `creature.js`**    | patched mods and panel need mononoke-forest          | state marks draw as missing letters                         |
| **`setShared` keys**          | salt, `pane-heads`, `mod-icons`, diff tabs, projects | silent; only the running app shows it (one bug already)     |
| **`plans.py --json`**         | panel to plan-conveyor (`list`, `archive`)           | Plans tab reports an error; tests use a fake `plans.py`     |
| **Copied plan-conveyor rule** | panel repeats its open-question regex                | questions silently missed                                   |
| **Claude Code files**         | both Python helpers                                  | empty or wrong timeline; sessions not resumed               |
| **Upstream of upstream**      | munza's mods started as copies of the shipped ones   | an app redesign reaches us only after a port and a pin bump |

The status lines (`config/statusline-command.sh` here, `claude/status-line-max.ps1` in win-configs)
share no code with Herdr. `contributing/session-panel.md` records that the panel does not repeat
them. If `plans/2026-12-20-herdr-status-sidebar-and-replies.md` brings their fields into the panel,
that reverses the record and makes a third implementation.

### Overlap and dead weight

- **Launch names patch**: upstream #65 fixes the same bug. Drop it at the next bump (read from its
  commit message, not tried).
- **Mononoke themes**: installed, unused by choice. Near zero cost.
- **Shipped `files`, `changes`, `tabs`, `spaces`**: doubled by the Better mods. The app restores
  them, so they cost nothing and cannot be removed.
- **Three GitHub readers**: the sidebar's PR badge, Branch PR and Issues.
- **`session_data.py history`**: has no screen (an idea in the remote-and-later plan).
- **Docs drift**: `docs/herdr.md` says an installed upstream mod is left alone except for "two
  patches"; `tasks/herdr.py` re-applies five.

### How mods are distributed

From `~/.config/herdr-app/AGENTS.md`, the app repo and both upstream READMEs:

- A mod is a folder in `mods/`. No package manager, registry version or update mechanism.
- To publish: a public GitHub repo with a folder per mod, a `RECIPE.md`, a `preview.png` and the
  topic `herdr-mod`. The gallery lists it. A user's agent reads it and copies the files.
- munza: copy the folder again to update (Go-helper mods have `--update`). jankeesvw: clone,
  symlink, `git pull`. Apache-2.0 and MIT; this repo has its own `LICENSE`.
- The app repo takes only fixes to shipped mods; features belong in your own mod. Mods are trusted
  code, not sandboxed. The mod API is locked there, and a breaking change fails its CI.

### Packaging options

| **Option**                  | **What moves**                                           | **Gain**                                          | **Cost**                                                                                    | **Burden**      |
| --------------------------- | -------------------------------------------------------- | ------------------------------------------------- | ------------------------------------------------------------------------------------------- | --------------- |
| **A. Stay here**            | nothing                                                  | one gate, one deploy, drift shown, fast edit loop | a machine-setup repo carries a UI project; others cannot install the mods                   | as today        |
| **B. Separate mods repo**   | own mods, patches, additions, themes, tasks, tests, docs | own history and CI, shareable                     | second gate; a pin bump here per change there; `reload-mod` and drift checks need reworking | higher          |
| **C. Publish single mods**  | per mod: `RECIPE.md`, screenshot, topic                  | others use them                                   | recipes to keep true, issues to answer; screenshots must show no private data               | a little higher |
| **D. Fork munza**           | patches and additions become commits; pin points at fork | 3-way merges, upstream's tests, PRs straight out  | second repo; `creature.js` then lives in two                                                | about the same  |
| **E. Upstream the changes** | generic patches become PRs                               | patches disappear                                 | their review and taste; creatures are unlikely to be accepted (guess)                       | falls, if taken |

For C, readiness differs: `mononoke-forest` stands alone; `herdr-sessions` needs `uv` and Claude
Code; `session-panel` also needs `herdr-sessions` and plan-conveyor, so it is not publishable as is.

### Maintenance burden

History: about 60 commits to the Herdr code since 2026-11-27, most on 12-19 and 12-20 (building, not
upkeep). Outside behaviour forced about five fixes: helper Python versions, CRLF clones, reboot
leftovers in Claude's session records, core keeping spaces, `hc send --if`. None is recorded as
caused by an app update; no pin has been bumped yet. App releases: 18 from 10-23 to 12-08. munza:
about 100 commits in 11-05 to 11-25, none since. herdr-issues: none since 11-03.

| **Component**                 | **Breaks on**                                       | **Covered by**                        | **Level** and why                                             |
| ----------------------------- | --------------------------------------------------- | ------------------------------------- | ------------------------------------------------------------- |
| **Sidebar patches**           | any pin bump                                        | projects logic only                   | **High**: busiest upstream file; projects fails on `35425e6`  |
| **session-panel**             | transcript format, plan-conveyor, app render limits | ~60 tests, node UI harness            | **High**: largest own code, undocumented input                |
| **herdr-sessions**            | session records, `hc` API, OS process lookup        | 24 tests                              | **Medium**: Linux path never run on the real machine          |
| **Other patches**             | pin bump                                            | nothing applies them in a test        | **Medium**: they apply on `35425e6` except launch names, moot |
| **Upstream mods, unpatched**  | only a pin bump                                     | none here                             | **Low** until bumped; then 42 files, +2,021/-627 to review    |
| **Layout**                    | renamed mods or ids; seeded, so copies go stale     | installer tests                       | **Low-medium**: manual delete to update a machine             |
| **Installer and harness**     | a mod using a builder the stubs lack                | 12 tests (commands recorded, not run) | **Low-medium**                                                |
| **Forest, creatures, themes** | app font or drawing changes                         | ~10 tests                             | **Low**: static, no timers                                    |
| **Shipped mods, app**         | not ours to fix                                     | upstream's API lock                   | **Low**, though the app updates itself without our review     |
| **herdr-remote**              | ssh, core and Windows changes                       | lives in agent-skills, not assessed   | **Medium** (guess)                                            |

Tests that need node are skipped without it, and none renders in the real app.

### Next steps, if the recommendation is taken

1. Add a read-only `inv herdr.check-upstream`: clone each upstream's head in a temp folder and say
   which patches apply and what changed in the installed mods. Add a slow test that applies every
   patch to the pinned commits.
2. Bump the munza pin (question 2): review, drop the launch names patch, re-port the sidebar ones.
3. To re-port without a fork: commit the patches on the old pin in a temp clone, rebase onto the new
   one, export them again. Git then merges in three ways.
4. Offer panel memory by folder, then project grouping, upstream.
5. Revisit B and C after two weeks without feature work on the mods.
6. Close-out: move the choices into `docs/herdr.md` and `contributing/`, settle the upstream
   question in the 2026-11-27 plan, retire this plan.

### Unknown or guessed

- How often Claude Code changes its transcript format: not measured. The helper calls it
  undocumented.
- Whether an app update has ever broken a mod here: nothing recorded, which is not proof.
- Whether upstream's new Changes mod still draws every file at once, and whether the patches that
  apply on `35425e6` also work: only `git apply --check` was run.
- Burden levels are judgement, not measurement.
