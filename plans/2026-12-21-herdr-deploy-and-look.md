---
status: planned
updated: 2026-12-21
---

# Herdr deploy and look

## Context

The user, 2026-12-21, chose "You deploy and look" over letting the agent load the mods into the
running app. Four mods were rewritten in JavaScript this week and are on `master` but have only met
fakes, the QuickJS runner and `herdr-app check`: `herdr-sessions` and `session-panel` (the Python
helpers are gone), `tsukimori-toolbar` (replaces better-tabs) and `tsukimori-sidebar` (replaces
better-sidebar). Nothing in the live app has been seen. This sheet is the one pass that turns
"tested" into "seen".

## Shown by the running app without a person, 2026-12-22

- All four mods are deployed and named by the live Estro layout, and `herdr-app status` answers
  `errors: []`. The deploy below is done, and no Python helper is left in the installed folders.
- **21, in part**: the auto-namer writes its state (`names.json`) after the saves. Whether the names
  read well and don't churn needs eyes.
- **22**: the save timer writes snapshots, and the list reaches back before the port.
- **23**: the shipped restore flow, run from Node over the real `herdr-app` and `hc` on a made-up
  snapshot, recreated one space with its name, folder, tab and right-hand split, left the shown
  space alone, and gave a session without a transcript a plain shell. The space was closed after.
  Resuming a real session, and the palette command and dialog, were not part of it.
- **16, in part**: the panel writes its caches for the sessions it shows, so it reads and parses
  real transcripts.

Everything else in "Look" needs the owner's eyes.

## Deploy

The installed `layouts/estro.json` is seeded, not owned, so it keeps naming `better-sidebar` and
`better-tabs` until it is replaced. The old upstream mod folders stay installed and harmless.

1. Keep a copy of the layout you have: copy `~/.config/herdr-app/layouts/estro.json` to somewhere
   outside that folder. Restoring it brings the old bar back, since the upstream mods are still
   installed.
2. Delete `~/.config/herdr-app/layouts/estro.json`.
3. Run `inv herdr.install-mods` in this repo. It copies the four own mods and the layout.
4. Switch the window to the Estro layout. The app's manual says mod changes apply live; if the old
   bar is still showing, restart Herdr once.

## Look, in this order

Stop at the first thing that is wrong and say which number. Nothing here needs a private session
opened or a tab renamed on purpose.

### The bar (`tsukimori-toolbar`)

1. The bar shows the +, five panel buttons, the ⋮, and window buttons on Windows. The + opens the
   new-tab menu.
2. Each panel button toggles its panel and shows selected. Icons appear.
3. Hold a button about 400 ms and move: a line shows where it will land, the order survives a
   restart, and a quick click never drags.
4. Drag a button onto the ⋮: it disappears. Click the ⋮, pin it back, and use the arrow keys, Enter
   and Escape in the menu.
5. Narrow the window: buttons move into the ⋮ at a believable width. If not, `METRICS` in
   `core/overflow.js` is a guess to adjust.
6. Minimise, maximise or restore, and close all work.
7. Open a panel in one space, switch space, switch back: it returns by folder. A new space starts
   closed.

### The sidebar (`tsukimori-sidebar`)

8. Rows line up, the spirit sits level with the text, and the tree lines meet.
9. Drag a space onto another row and onto a project header. With Manual order the number keys follow
   the order.
10. A PR badge shows on a branch with a PR; Cmd/Ctrl-click opens it. With `gh` signed out, the
    notice and its Copy button appear.
11. Add a project in the Projects tab; the projects you had carry over.
12. Cmd/Ctrl+Shift+B hides and shows the right panel.
13. A remote machine's header shows its placeholder or "rebuilt · Connect".
14. The Agents tab: the four groupings, pin, a click shows the agent. The footer's update dot.
15. Right-click on a space row opens a menu. This is the one thing the agent assumed Herdr's `menu`
    mod provides and could not confirm.

### The session panel (`session-panel`)

16. It opens on the focused session and the timeline fills without a long pause. A very large
    transcript loads in pieces over a few polls, which is by design, not a hang.
17. It refreshes about every 5 s while a session works and slows down when it is idle. Nothing
    redraws while the panel is hidden.
18. Click a tool call: its command or diff opens, coloured (a shell command, a script, a search).
19. The Plans tab lists plans. If plan-conveyor or Python is absent it is hidden with a hint.
20. Restart Herdr: the panel resumes without re-reading the whole transcript.

### Sessions (`herdr-sessions`)

21. Tab names follow what the session is doing and do not churn.
22. Saved snapshots from before the port are found (the setting is `state_dir` in
    `herdr-sessions.json`; the Python read `$XDG_STATE_HOME`). If the list is empty, that setting is
    the first thing to check.
23. Restore, only if a space is genuinely missing: it brings the space back.

## When something is wrong

- Say the number and what you saw. The fix goes in the mod's own folder and its test first.
- To back out the bar and sidebar: put the saved layout back. To back out the Python-free panel and
  sessions mod, the last commit with the Python helpers is `1b041a9`; it is a worktree away, not a
  reason to give up the port.
- Do not run a mod's tab-renaming or restore on a machine whose sessions you cannot lose until step
  21 to 23 pass on a quiet one.

## Open questions

- Whether Herdr really reloads mods on file change for all four (the manual says changes apply
  live); if not, one restart does it.
- Whether `install-mods` removes files a mod no longer has (the deleted Python helpers inside the
  installed `session-panel` and `herdr-sessions` folders). Look in
  `~/.config/herdr-app/mods/session-panel/` afterwards: `session_data.py` and `shell_layout.py`
  should be gone, and are harmless if not.

## Recommended direction

Do the pass once, report the first failing number, fix, repeat. When all 23 pass, and the checks
below that need a reboot or the Linux machine have been done, retire this plan and
`plans/2026-12-21-herdr-helpers-javascript-port.md`, and start the `herdr-tsukimori` repo.

## Checks owed from plans retired 2026-12-21

The plans for moving Herdr here, the restore fix, projects in the sidebar and the mononoke theme all
landed in code. What none of them could show without the running app or a reboot is here, so each of
those plans could retire. Their decisions are in `docs/herdr.md`; the keep, cut and add verdicts of
the rewrite are in `contributing/herdr-keep-cut-add.md`.

### After a Windows reboot (from the restore and projects plans)

The user, 2026-12-13: "windows restarted and again claude didn't resume when herdr restarted". The
fix (a session record counts as running only when its pid runs and its `startedAt` is since this
boot, 60 s of slack) is in `herdr-sessions/shared/process-tree.js` and has had no reboot since.

1. At the next reboot: stop the elevated server if it blocks Herdr (`hc server stop` from an
   administrator PowerShell), open Herdr, accept Restore, and check that every session comes back in
   its own tab with `claude --resume <its id>`, with no duplicate spaces.
2. Check that spaces recreated by Restore come back in their **projects** and with their open panel
   (the assignment is kept by space id, else by folder).
3. If a session does not come back, list `~/.claude/sessions/` **before** starting any `claude`, and
   keep the dialog's text. A dry run after any `claude` has started does not reproduce it, because
   the first one removes the leftover records.

[NEEDS CLARIFICATION: why do the spaces need recreating at all? On 2026-11-30 they survived with the
same terminal addresses. On 2026-12-14 the elevated server was stopped with `hc server stop` before
Herdr opened, which may be part of it.]

[DEFERRED: have Restore keep what it did and why in the state folder, so a failure does not have to
be reconstructed from timestamps.]

[DEFERRED: how project headers and machine headers nest. No other machine is added on this PC, so it
matters first on the Linux controller.]

[UNVERIFIED: in the running app, folding a project header, a reboot with projects, and a remote
machine's project headers.]

[UNVERIFIED: the forest and the spirits on the light appearance and in a narrow sidebar, and the
idle cost of the forest's redraw (about 1.8 a second, not measured). The state "needs you" and
"done" on the creatures in the live window.]

### On the Linux machine (from the move plan)

The first list was written for the Python helper, which is gone: the commands it drove are palette
entries now. What still only the Linux machine can show, nothing of it run there since the port:

1. `inv herdr.install-mods` and `herdr-app status` (`errors: []`), then the Estro layout switched on
   (the installed copy is seeded, so an old one keeps naming the old mods).
2. **Save sessions now**, then **List saved sessions**: the number of Claude sessions listed equals
   the panes running Claude. A miss means the process-tree walk (`/proc`) did not reach `claude`
   from the pane's shell.
3. **Restore sessions** on a copy of a snapshot with one space renamed `restore-test`: the space and
   its splits appear, the Claude pane resumes its session, and after `/exit` the pane stays a shell.
4. Resuming into a **surviving pane** without a reboot (a scratch terminal from `hc run --bg zsh`):
   `claude --resume <id>` is typed in the session's folder, and a pane already running Claude is
   left alone.
5. The **real reboot**: two Claude panes in two spaces, wait for a save, reboot. The Restore dialog
   opens by itself once, both sessions come back in their folders, and closing and reopening the
   window does not ask again.
6. **Better Files on Linux**: Open, Show in Finder and Open in editor on a file. The code says all
   three fail (macOS commands on every non-Windows OS, `files/shell.js`); if so, the line in
   `docs/herdr.md` stops saying "not yet tried", and a patch using `xdg-open` is a candidate for the
   upstream-or-fork decision in `2026-11-27-herdr-mods-enterprise-patch-and-upstream-reports.md`.
   [UNVERIFIED: that a recovered pane's terminal address survives a Linux reboot as herdr-core's
   docs say ("a lost terminal gets a shell in its last folder, with the same address"). It held on
   Windows on 2026-11-30. Linux has not been rebooted with the fix.]

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `deploy-and-look`, whole: it is the list for the owner's eyes and for the Linux
machine.
