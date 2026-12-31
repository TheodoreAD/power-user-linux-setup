---
status: idea
updated: 2026-12-23
source_repo: a private repo
source_session: 75555292-a6d0-4e47-a5a5-d4a386b14e76.jsonl
source_moment: 2026-12-23T11:06:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Keep every harness session indefinitely

## Context

The user, 2026-12-23: "we should also have a plan to increase the retention of all session data for
all the harnesses to indefinite. we need to use the data to perfect all of our skills and
practices."

It is filed here because this repo documents the present setting and owns the global instructions,
but it covers both machines: the Windows half is an edit in `win-configs`, and the session that
takes this plan files it there. The first user of the data is the review of `session-harvest`, filed
for `agent-skills` as `2026-12-23-session-harvest-complete-review`.

**This changes a recorded choice.** contributing/cli-allowlist.md, "Retention policy note", says
that `cleanupPeriodDays` "was checked and deliberately left at **365**" as "a preference call", and
docs/claude-code.md says the same. Both have to be updated, keeping the old choice and why it
changed.

## Evidence

**Nothing is about to be lost from Claude Code.** It is at 365 days on Windows
(`claude/settings.json` in `win-configs`), and docs/claude-code.md says the same of Linux. The
oldest transcript on Windows is from 2026-08-08, so the first one would go in August 2027.

What each harness does, checked 2026-12-23:

| **Harness**         | **What it deletes by itself**                                                                                                                                                         | **What to set**                                                                        |
| ------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| **Claude Code**     | Everything older than `cleanupPeriodDays` (default 30): transcripts, subagents, tool results, file history, plans, tasks, pasted images, shell snapshots, backups, orphaned worktrees | A very large number. 0 is refused, and no "never" value or maximum is documented       |
| **Claude Desktop**  | Kept by default                                                                                                                                                                       | Leave `desktopSessionCleanupPeriodDays` unset                                          |
| **Codex**           | No deletion of `~/.codex/sessions` found in the documentation or by a search of the source. `history.max_bytes`, if set, drops old lines of `history.jsonl`                           | Leave `history.max_bytes` unset                                                        |
| **Copilot CLI**     | Sessions: only by hand (`/session prune`, `/session delete`). Process logs go after 7 days or beyond the newest 50                                                                    | Nothing for sessions                                                                   |
| **Antigravity CLI** | Nothing since 1.5.15; before that, all but the 500 newest conversations                                                                                                               | Stay on 1.5.15 or later                                                                |
| **Gemini CLI**      | Sessions older than 30 days, on by default                                                                                                                                            | `general.sessionRetention.enabled: false`, if it is ever used; Antigravity replaced it |

Sources: code.claude.com/docs/en/data-usage and /claude-directory;
learn.chatgpt.com/docs/config-file/config-reference; geminicli.com/docs/cli/session-management;
GitHub's Copilot CLI configuration directory reference; and, in the research library's clones, the
changelogs of Claude Code, Copilot CLI and Antigravity CLI and the source of Codex.

- [PITFALL: a very large `cleanupPeriodDays` had a bug of its own: "Fixed background cleanup
  deleting some recent files, such as pasted images, when `cleanupPeriodDays` is set to a very large
  value", Claude Code 2.1.310. Raise the number only where the installed version is that or later.
  Windows has 2.1.357; Linux was not checked.]
- [PITFALL: other ways it has deleted history despite the setting: `--setting-sources` without
  `user` cleaned up at 30 days (fixed in 2.1.101). A setting alone is one bug away from losing
  everything, which is the case for a copy.]
- [PITFALL: Codex is building compression of old sessions (`local_thread_store_compression`, off by
  default on 2026-12-17). It keeps the content as `.jsonl.zst`, so a reader has to accept both.]

**Size is what limits "indefinite".** On Windows `~/.claude/projects` holds 8.0 GB, and 7.7 GB of it
was last written in the first 23 days of December. At that pace it is roughly 120 GB a year, against
333 GB free on that disk and 1.5 TB on the second one. One month of heavy work is a thin basis for a
forecast. Codex, Copilot and Antigravity together hold under 10 MB of sessions there.

## Open questions

- [DECISION: Yes. The user, 2026-12-23: "yes, we need backup ,this is all very valuable to me". As
  proposed: a scheduled copy to another disk that only ever adds, compressed, never to a cloud and
  never to a git remote. (decided 2026-12-23)]
  - The question as it stood: is a second copy part of this? Turning deletion off still leaves one
    copy on one disk, and a harness can delete by mistake. Proposed: yes, a scheduled copy to
    another disk that only ever adds, compressed, never to a cloud and never to a git remote.
- [DECISION: As proposed: they stay on the machine they were made on, are never copied together with
  the rest, and each client root can have its own limit. The user, 2026-12-23: "agreed, and we
  likely don't have any, since i'm not doing any client work here." (decided 2026-12-23)]
  - The question as it stood: do client and employer sessions stay forever too? They can hold client
    names, file contents and pasted secrets, and a contract may ask for deletion. Proposed: they
    stay on the machine they were made on, are never copied together with the rest, and each client
    root can have its own limit.
- [NEEDS CLARIFICATION: should the two machines' sessions end up in one place, so that a study can
  read both? Proposed: not at first; count on each and join the totals.]
- [UNVERIFIED: whether Copilot's `session-store.db` or Antigravity's conversations have limits that
  neither the documentation nor the changelog names. Antigravity's own documentation was not read.]
- [UNVERIFIED: IDE chats (VS Code's Copilot chat, JetBrains) were not looked at, nor which harnesses
  the Linux machine has.]

## Recommended direction

1. **Claude Code**: check the version on both machines (2.1.310 or later), then set
   `cleanupPeriodDays` to 99999, a value this repo already found in use elsewhere. Look at the
   oldest file's date before and some days after, and at a recent pasted image. Update the two pages
   here, and file the same change for `win-configs` (`claude/settings.json`, `claude/README.md`).
2. **The others**: record what must stay unset, with the table above, where each harness's
   configuration is documented. Nothing else to change today.
3. **A check that says so**: one read-only command that prints, per harness, where sessions are, how
   many, the oldest, the size, and whether a setting would delete them. A new harness is then one
   more row, and a default that changes is noticed.
4. **The copy. Do this step first**: today there is one copy on one disk, and the user calls the
   data "very valuable to me", while the settings above lose nothing before August 2027. It covers
   every harness in the table, on both machines, and is done when a session has been restored from
   it and read, not when the job has run once. A file deleted or shortened at the source must stay
   whole in the copy. A private repo's vault backup does not fit as it stands: it mirrors deletions
   into the day's snapshot and drops snapshots after 30 days. Look at the research library's plan
   for backups too, and at existing backup tools, before writing one. JSON text compresses well:
   measure it on real sessions before planning disk space.
5. **Update what assumes 30 days**: several plans and references in `agent-skills` say a transcript
   is gone after a month (plan-conveyor's `references/cross-repo-and-absorb.md` and
   `references/design-rationale.md` among them). File that there.
