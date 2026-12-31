---
status: planned
updated: 2026-12-27
source_repo: personal/agent-skills
source_session: 95d718dc-1597-4d24-820f-6ab34065cac1.jsonl
source_moment: 2026-12-27T17:24:00Z
source_plan:
---

# Say that the Windows shell is UTF-8 already

## Context

The user keeps seeing sessions begin a command with
`$env:PYTHONIOENCODING='utf-8'; $env:PYTHONUTF8='1'`, though `PYTHONUTF8=1` is set user-wide and
Claude Code's shell has both. The head office passed that on, on 2026-12-27.

## Evidence

Counted on 2026-12-27 over 30 days of transcripts on the Windows PC (`prefix.py`, in the folder of
the agent-skills plan `2026-12-27-what-needs-the-user-and-where`):

- 2,407 shell commands set one of the two, in 49 sessions and in subagents of 11. In 35 of the 49
  sessions the first sight of either name is the session's own command: it is the models' habit, and
  no installed skill teaches it.
- Read in Claude Code's PowerShell: `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8:surrogateescape`. So
  setting `PYTHONIOENCODING='utf-8'` takes away the `surrogateescape`, and Python then stops with an
  error where it would have printed bytes that are no UTF-8.

## Recommended direction

[DECISION: the user, 2026-12-30: "yes, change the rule and redeploy. just make sure the pythonutf8
env var is present as part of the setup." It is: the first step of the Windows phase.]

- [x] One bullet in `config/agents-md/bash.windows.md`, after "Claude Code's own shell does not load
      the user's PowerShell profile":

  > - **Python is UTF-8 here already**: the shell has `PYTHONUTF8` and `PYTHONIOENCODING` set. Never
  >   set either in a command.

- [ ] Deploy it as that repo does (`inv deploy.all --name agents-md`), and look into
      `~/.claude/CLAUDE.md` for the line.
- [ ] A week later, run `prefix.py` again (`extract.py` first). **Done when** the share is under 1%
      of the shell commands; it was 454 of 3,529 on 2026-12-27.

It adds about 40 tokens to every session, so it goes again if it changes nothing.
