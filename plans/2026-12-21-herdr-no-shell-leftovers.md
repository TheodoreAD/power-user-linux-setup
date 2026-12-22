---
status: idea
updated: 2026-12-21
---

# Herdr mods: what the no-shell work left, and what would remove it

The no-shell work (the `herdr-mods-taudelta` skill's `references/files-and-processes.md` has its
rules) is done: a shell starts only for a transcript over 64 MB, for the process table on a cache
miss, and for `hc connect`. This is what remains, each with the evidence for leaving it.

## Measured in the running app, 2026-12-21

With the panel visible on a focused terminal, over 95 s of steady state: 5 `hc file read` (about 40
ms), 8 `git` (about 58 ms), **one** PowerShell launch (the process table, 625 ms, when the 60 s
cache expired), no byte-range reads. Right after a reload, one more table. Before the work the same
panel launched PowerShell 41 times a poll.

## Not done

- **Poll gating on `status`/`status_ms`/`turn`.** About three `hc` calls a minute would be saved,
  for a coupling to Herdr's agent state. Build it only if a later count shows the calls matter.
- **`hcCall` pipes JSON-RPC into `hc connect` through PowerShell or `sh`**, a launch per layout read
  (saving sessions, naming tabs), because `doc.get` has no CLI form and `exec` has no stdin. A
  `hc doc get <name>` in Herdr would remove it.
- **Requests to Herdr**, none sent, nothing is sent without the user's say-so: a process tree,
  `stat` and a ranged read in the mod runtime, and `hc file read` past 64 MB.
- **The registry match by folder** was dropped on a finding, not deferred: a session record outlives
  its process, so only the process table says which is live.

## Unverified

- [UNVERIFIED: that Herdr's engine `mkdir` and `unlink` behave like Node's for a folder that exists
  and a file another program has open. `herdr-sessions` uses them now (`flows/file-actions.js`); the
  Node tests run Node's. A save with a changed layout, then `herdr-app status` showing `errors: []`,
  is the check.]
- [UNVERIFIED: the first look at a 500 MB transcript by the namer, through the line cursor and the
  shell above 64 MB: about 130 launches of 4 MiB each on Windows. The rename scan did the same
  before, once per run; it was not timed. "Name sessions now" runs the model and renames tabs, so it
  was not run to time it.]

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `no-shell-leftovers`, whole, with one leftover from the tests plan added.
