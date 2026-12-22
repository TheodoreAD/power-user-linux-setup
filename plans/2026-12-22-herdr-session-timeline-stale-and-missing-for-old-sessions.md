---
status: idea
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

Review before fixing: reproduce both symptoms, find whether one cause explains them (a cached
timeline shown when a fresh read fails would explain both), then fix with a failing test first. Do
the review in a session in this repository with the app running, since neither symptom shows in the
Node tests.
