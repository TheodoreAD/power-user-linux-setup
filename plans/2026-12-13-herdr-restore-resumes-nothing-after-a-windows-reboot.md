---
status: in-progress
updated: 2026-12-14
---

# Herdr restore resumes nothing after a Windows reboot

`herdr-sessions` should bring every Claude session back after a reboot. On 2026-12-13 and again on
2026-12-14 its Restore rebuilt the spaces and resumed none. The fix is written and installed
(`7c61191`). Only the next reboot shows whether it works.

## Context

**The requirement.** After a Windows restart and Herdr opening again, each pane that held a Claude
session gets that session back. The user, 2026-12-13: "windows restarted and again claude didn't
resume when herdr restarted". 2026-12-14: "again after reboot herdr didn't resume sessions".

**What happened, both times.**

| **Step**                 | **2026-12-13**    | **2026-12-14**    |
| ------------------------ | ----------------- | ----------------- |
| **Boot**                 | 06:00             | 04:30             |
| **Offer marked as made** | 14:40:59          | 13:28:13          |
| **First pane created**   | 14:41:03          | 13:28:16          |
| **Result**               | 12 plain shells   | 13 plain shells   |
| **Pre-boot snapshot**    | `20261213T031700` | `20261213T210901` |

On 2026-12-14 the user accepted the Restore dialog: "i clicked it after i did hc server stop or
similar in elevated powershell".

**Cause: leftover session records.** `running_claude_sessions()` returned every
`~/.claude/sessions/<pid>.json` without checking the process. A reboot leaves those records behind,
so each saved session counted as "still running" and got a plain shell. Arrived at by elimination:

- `herdr-app` honours `argv`: a scratch space ran the given command through both `space.new` and
  `tab.new`.
- The transcripts exist: a dry run an hour after the boot listed `claude --resume` for all 11
  sessions not already running.
- Leftover records survive reboots: one written on 2026-12-09 was still there after the 2026-12-13
  boot, its pid reused by `conhost`.
- By the time of that dry run, the first `claude` started after the boot had removed the others.

[PITFALL: a dry run after any `claude` has started does not reproduce this, because the leftover
records are gone by then. The mod's offer runs before that, which is exactly when they exist.]

[UNVERIFIED: that the records were present when Restore ran. Nobody listed them then; the
elimination above is the evidence.]

[PITFALL: do not run Restore a second time from the pre-boot snapshot. It matches spaces by id, the
recreated ones have new ids, so it would create every space again. Read `restore --dry-run` first.]

[PITFALL: `claude --continue` resumes the folder's latest conversation, so two panes in one folder
can open the same one. Resume by session id.]

## Done

- [DECISION: a record counts as running when its pid is running and its `startedAt` is since this
  boot, with 60 s of slack. It beat matching the record's `procStart` against the process start
  time, which needs code per OS and whose format was only seen on Windows.] Committed and installed
  as `7c61191`; the installed helper still counted all 12 live sessions.
- 2026-12-14: the 11 sessions were resumed with `hc send`, each pane matched to the pre-boot
  snapshot by folder and tab name, through the helper's own `resumes_in_place()` checks.

## Next

1. At the next reboot: stop the elevated server if it blocks Herdr, open Herdr, accept Restore, and
   check that every session comes back.
2. If it fails, list `~/.claude/sessions/` **before** starting any `claude`, and keep the dialog's
   text.
3. When it passes, retire this plan.

## Open questions

[NEEDS CLARIFICATION: why do the spaces need recreating at all? On 2026-11-30 they survived with the
same terminal addresses. On 2026-12-14 the elevated server was stopped with `hc server stop` before
Herdr opened, which may be part of it.]

[DEFERRED: have Restore keep what it did and why in the state folder, so a failure does not have to
be reconstructed from timestamps.]

## Related

- `plans/2026-12-09-herdr-controller-ssh-starts-an-elevated-core.md`: after a reboot the
  controller's SSH login starts an elevated server that the user has to stop from an administrator
  PowerShell before Herdr opens. It happened again on 2026-12-13 and 2026-12-14.

## Verification

After a Windows reboot, opening Herdr and accepting Restore brings back each saved Claude session in
its own tab, with `claude --resume <its id>`, and no duplicate spaces.

## Migrated to

Retired 2026-12-21; the fix landed as `7c61191` and was ported to JavaScript with the helper.

- **The rule** (a session record counts as running only when its pid runs and its `startedAt` is
  since this boot, with 60 s of slack) is in
  `config/herdr-app/mods/herdr-sessions/shared/process-tree.js`; what Restore does is in
  `docs/herdr.md`, "Getting spaces and Claude sessions back after a reboot".
- **Open** (the reboot check, the `NEEDS CLARIFICATION` about why spaces need recreating, the
  `DEFERRED` Restore log, and the pitfall that a dry run after any `claude` has started cannot
  reproduce it) moved to `plans/2026-12-21-herdr-deploy-and-look.md`, "Checks owed from plans
  retired 2026-12-21".
- **Not migrated:** the two-day timeline table and the elimination narrative; the rejected
  alternative (matching the record's `procStart` against the process start time) is one sentence,
  kept in the code's own comment.
