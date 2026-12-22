---
status: in-progress
updated: 2026-12-22
---

# Herdr session timeline stale and missing for old sessions

## Context

The owner (2026-12-22), asking for a review: "what's happening with the herdr timeline view, it's
not updating right and not showing at all on sessions we haven't opened in a long time."

Two symptoms of the session panel's Timeline view (`config/herdr-app/mods/session-panel/`, the
`timelineView` in `views/timeline.js`, fed by `main.js` for the focused terminal), possibly one
cause:

- **Not updating right**: the timeline of a running session lags, skips a turn, or shows an older
  state than the transcript. Not yet characterised: which of lagging, stuck, or wrong content.
- **Not showing at all** for a session that has not been opened in a long time. Not yet known
  whether the session is not found (the terminal-to-transcript match), found but not read (an age
  cutoff, a size limit, the 300 ms rule in `AGENTS.md`), or read and rendered empty.

## Evidence

Nothing measured yet. The mod keeps `SEEN_TERMINALS = 6` last timelines for coming back to
(`main.js:44`), which is the first thing to rule out for the stale case: a cached timeline shown
"while it is read anew" (`main.js:114`) that is never replaced when the read fails. The panel and
any picture of it show the focused terminal's session, which may be private; nothing seen there goes
into a file or a commit.

## What the first look found (2026-12-22, with the owner's go-ahead to switch sessions and picture the app)

- **Stale: found and fixed.** The live panel showed this session at 7 h 46 m and $37 with the
  reading mark still in the header, while `inv herdr.outline --transcript <the session's file>`
  showed 25 prompts, 19 h and $68 from the same file in 2.3 s, and the session record in
  `~/.claude/sessions` named the same session id. Rewriting the deployed `main.js` (so Herdr
  reloaded the mod) made the panel catch up at once. So the transcript, the record and the reader
  were sound and the mod's own state was stuck: `refresh` returns while `busy` is set and a read the
  engine ended never clears it. The watchdog in `3d5c19c` gives up on a read after a minute. **What
  made the read die is not found**, and the stall is not reproducible on demand.
- **Missing for old sessions: read from the code, not yet reproduced.** The panel finds a session
  only through a running process: `sessionForPid` walks the terminal's process tree and matches it
  to a record in `~/.claude/sessions/<pid>.json`, which Claude Code keeps for sessions that run. A
  terminal restored without Claude running has no record, so the panel says "No Claude Code session
  runs in this terminal." and shows nothing, however old or large the transcript on disk is.
  `sessions.js` can already read a session by id; the panel never asks it to.

## Decided, 2026-12-22

[DECISION: A terminal with no running Claude shows nothing and says so. The owner: "if there is no
session running, just say that and show nothing, it should reflect the current state, not something
that might have run a week before in that terminal." No fallback to a saved session.]

[DECISION: The "not showing on old sessions" symptom is treated as the stall unless it comes back.
The owner looked at the other old sessions that were still up after the fix and "the timeline
works". Reopen with the terminal address and what the panel said if a running session ever shows
nothing again.]

## How to review it

1. Reproduce each symptom on a session whose content is not private, with `inv herdr.outline` (the
   panel as text) and `herdr.shot`, and say which of the three forms each takes before reading code.
2. Trace the old-session case from the terminal to its transcript: how the transcript is found,
   whether the lookup depends on a recent modification time or a folder scan limit, and what the
   view shows when the read returns nothing (an empty card list, a spinner, or the last cached
   timeline).
3. Trace the stale case through the polling (`core/polling.js`): the interval, what triggers a
   re-read, whether a read that exceeds the engine's time limit leaves `busy` set (`AGENTS.md`: the
   engine ends a long script with no error).
4. Check that both are reproducible in `tests/herdr_mods/` before fixing, so the fix has a test that
   fails first.

The work stays in this repository until the installer reads the mods from `herdr-tsukimori` (decided
2026-12-22).

## Built, 2026-12-22: the next stall names its cause

`flows/read-watch.js` in the session panel notes every Host call a read makes. A read over 3 s, or
one the watchdog gave up on, leaves a line in `~/.config/herdr-app/data/session-panel/read-log.json`
with its duration, the size of the transcript, the slowest call and the call it was still waiting
for.

How to read a `lost` line: `waiting` names the program or file that never answered. `waiting: null`
means the engine ended our own code after the call in `last`, so look for a stretch without a pause
there.

[DECISION: the two open questions of the first look are dropped. Old sessions are covered by the
owner's two decisions above, and what sets the stall off is what the log is for. (2026-12-22)]

## Found by the code review, 2026-12-22: three ways a timeline went stale

The review of the mods found causes that fit the symptom, and all are fixed with a test each. None
is proven to be what was seen on the day.

- `9a72817`: a subagent's whole report was parsed in one stretch, which the engine ends without an
  error when it is long. It is read in pieces now.
- `083f1ec`: two reads of one session shared state, and a read the engine had ended stayed the one
  that every later read waited for. The watchdog now gives that load up too.
- `45fc967`: one transcript line over 8 MB made `hc` refuse the rest of the file, so the timeline
  stopped there. The line is stepped over.

## Recommended direction

Look at the log when the panel says "The last read ended without an answer", and otherwise once
after 2026-12-29. A `lost` line names the cause: fix it and retire this plan. No `lost` line by
then: retire it, with the watchdog and the log as the answer.

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `session-timeline-stale`, whole: the read log is to be looked at after 2026-12-29.
