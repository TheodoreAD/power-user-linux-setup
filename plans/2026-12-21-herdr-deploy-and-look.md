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

Do the pass once, report the first failing number, fix, repeat. When all 23 pass, retire this plan
and `plans/2026-12-21-herdr-helpers-javascript-port.md`, set
`plans/2026-12-21-herdr-rewrite-sidebar-and-tabs-keep-cut-add.md` to landed, and start the
`herdr-tsukimori` repo.
