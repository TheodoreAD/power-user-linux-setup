---
status: planned
updated: 2026-12-22
---

# What is left after the herdr move

## Context

The user asked for a session "so we can finally start working from there on herdr and resume other
things in this repo that are not related to herdr directly" (2026-12-22). That session finished the
stable-tag plan and wrote the API key rule. It closed before the rest, which had waited for five
files of another session's; those landed the same evening (97ffad4, adcc1fd), so nothing blocks the
list below. This plan is the order of what remains and the small items no other plan holds. Delete
it when the list is empty.

## Open questions

None here. The decisions still to make are in the plans named below.

## Recommended direction

In this order, as decided 2026-12-22 by the session the user passed the question to:

1. **Finish `plans/2026-12-20-api-keys-live-in-the-os-credential-store.md`**: the Linux machine
   still needs the rule and the `keyring` command, and one docs sentence is owed. The steps are
   there.
2. **Retire `plans/2026-09-07-agents-md-and-skills-on-native-windows.md`.** Its goal landed and was
   deployed on 2026-11-25; nothing in it is left to build. Before `plans.py guide retire`:
   - its two `[NEEDS CLARIFICATION:]` tags are answered in its own "Step 4 is done too" paragraph
     (an explicit `platforms` field on every package and fragment), so `resolve` them with that;
   - check that the rejected wirings have a home in `contributing/`: symlink, hardlink, junction and
     `@import` for the instructions file, and a committed `skills-lock.json` for a repo's skills;
   - its note that `win-configs` still owes `plans.py absorb` belongs to a `win-configs` session.
3. **Then `plans/2026-12-21-scoop-vs-self-updating-installers.md`**: the Scoop method, Windows
   script installs, and moving `win-configs`' install and config tasks here. It needs the user for
   one choice per app: turn off the built-in updater, or move the app off Scoop.

**Small items, any time:**

- **Remove `fonttools`** from the development dependencies in `pyproject.toml`, then run
  `inv deps.lock`. Nothing in the repo has used it since the Herdr mods left.
- **Check that the scheduled run on 2026-12-28 moved `stable`**:
  `git ls-remote --tags origin stable`. It has been at `v2026.12.14` since the run on 2026-12-21
  failed on one unformatted file, which is fixed. Don't move the tag by hand, and don't start the
  workflow without the user's yes: it publishes a permanent version tag.
