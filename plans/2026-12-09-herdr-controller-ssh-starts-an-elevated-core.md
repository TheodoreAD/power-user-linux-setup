---
status: idea
updated: 2026-12-09
---

# Herdr controller ssh starts an elevated core

The Linux controller's SSH login to the Windows PC can start Herdr's background server there, in an
elevated session-0 context, and that copy then locks the desktop app out of its own pipe. Seen
2026-12-09; the symptom is already in the `herdr-remote` skill, the prevention is not.

## Context

**What happened.** Windows Update restarted the PC overnight (planned restart for the December
security update). Nobody logged in to the desktop afterwards. About a minute after sshd came back,
the Linux controller logged in over SSH, using the restricted key from the `herdr-remote` setup, and
two `herdr-core` processes appeared in session 0, parented by `sshd`, with nothing running inside
them. Starting Herdr from the desktop then failed with
`the Windows core exists but this process
cannot access its pipe: Access is denied. (os error 5)`.

**What fixed it.** `hc server stop` from an **administrator** PowerShell, then opening Herdr from
the desktop. An unelevated stop is refused: `hc server stop` printed `{"stopped":false}`, and
`Stop-Process` and `taskkill` both failed with access denied. Claude Code's shell is not elevated,
so an agent cannot do this step.

**It is not only a reboot problem.** After that fix, the desktop app started its own core and, in
the same second, a Linux controller login started another one in session 0 (parent `cmd`, from
`sshd`). The desktop core won the pipe this time and Herdr works, but a stray elevated core is
sitting beside it, and an unelevated shell cannot remove it. So any moment with no core running is
exposed, not just the first minutes after boot.

**What is already documented, and why it falls short.** `herdr-remote`'s `windows-host.md` and
`troubleshooting.md` say to start the core from the desktop, not over SSH, because an admin
account's SSH login is elevated and `hc`'s own notes warn such a core can block the same user's
desktop. The advice is "keep the Herdr app starting at login". After an overnight update restart
that cannot help: the controller connects before anyone has logged in, so its core exists first.

[PITFALL: starting the desktop app at login does not prevent this. The controller reconnects within
about a minute of sshd coming back, and with no desktop session yet, its login starts the core.]

[PITFALL: the cure needs an elevated shell, and neither Claude Code's shell nor the `!` prefix is
elevated. An agent can diagnose this but cannot clear it.]

## Open questions

[NEEDS CLARIFICATION: which command on the controller starts the Windows core? `hc` starts a server
when none is reachable, so a plain `hc machine ls` or `hc exec --on <machine>` may be enough. Read
`hc`'s source or docs (clone into the research library, not page fetches) for whether a call can be
made that never starts a server.]

[NEEDS CLARIFICATION: can the controller tell that the Windows PC has no desktop session, and wait?
`query user` over SSH shows whether a user is logged in to the console.]

[NEEDS CLARIFICATION: does the controller's call from the elevated SSH login fail the same way when
the desktop core already exists in session 1, or did it start its own because it could not open the
desktop's pipe? The 12:25:58 evidence has both starting in one second, so the order is unknown.]

[UNVERIFIED: that the SSH login's token is elevated. Evidence so far is indirect: an unelevated
shell cannot stop the process, `hc`'s hint says "started elevated or over SSH", and the account is
in the Administrators group. The token itself was not inspected.]

[UNVERIFIED: that a stray session-0 core still beside the working desktop core is harmless. It might
block the next desktop app restart, or take over after one.]

## Recommended direction

Rough order, cheapest first. None is chosen or tried.

1. **Stop the controller from starting a core on Windows at all.** If `hc` has a way to query or
   connect without autostart, use it in the controller's `herdr-remote` setup, and make a missing
   core read as "Windows Herdr not running" rather than a reason to start one. This removes the
   cause instead of cleaning up after it.
2. **A logon cleanup on Windows**: a Task Scheduler task at logon, running with highest privileges,
   that runs `hc server stop` when a session-0 core exists and then starts the desktop core. It
   works around the lock-out without touching the controller, but only after the desktop login, and
   needs one elevated install step by the user.
3. **Teach the controller to wait** for a desktop session before connecting (see the `query user`
   question), if option 1 is not available.

Whichever lands, the `herdr-remote` skill's `doctor` should gain a check that reports a session-0
`herdr-core` and names the elevated `hc server stop` that clears it.

[DEFERRED: update `herdr-remote` in agent-skills (`windows-host.md`, `troubleshooting.md`, `doctor`)
once a fix is chosen. That repo is not edited from here; file a plan for it with
`plans.py new --for` when the direction is settled.]

[DEFERRED: if the logon task (option 2) is chosen, declare it in `setup.toml` so it is installed by
the pipeline, not by hand. The one elevated step has to be named in whatever installs it.]

## Verification

The original repro is a reboot with the Linux controller up and no one logged in to the Windows
desktop: after it, `Get-Process herdr-core` shows no session-0 process, and the desktop app opens
without `os error 5`. A fix verified only by restarting the app while logged in has not been tested
against the case that produced it.
