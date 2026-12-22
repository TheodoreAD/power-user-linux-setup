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

## Open questions

- [NEEDS CLARIFICATION: How old is "a long time", and are the missing sessions ones whose transcript
  still exists on disk? A transcript the harness has already removed is a different problem from one
  the panel fails to read.]
- [NEEDS CLARIFICATION: Does the stale case happen on every session or after a particular event (the
  app restarting, a reload of the mod, switching terminals quickly)?]

## Recommended direction

The stall is fixed by the watchdog (`3d5c19c`); the remaining work is finding what makes a read die,
so the watchdog is not the only answer. In the app, log a read's duration and its transcript's size
when it passes a few seconds, and keep the log until the stall comes back. Nothing else is planned:
when it comes back, the log says whether it was a read of a large transcript, a slow process listing
or something else, and this plan is retired with the cause named.
