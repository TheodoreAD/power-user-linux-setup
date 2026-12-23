---
status: idea
updated: 2026-12-23
---

# Assess a machine before touching it

## Context

Two wishes of the user's from 2026-12-23, both for later:

- Passed on by another session: _"it should be capable of assessing what is installed on a machine
  and tell a human and an agent what needs to be done to bring everything to a state where spowse
  can manage the machine its way, or at least install things initially in its way. we should not
  make it seem like spowse is a package manager or a long term dependency, that will probably scare
  users away, they hsould know they are in charge in the same way they would be without spowse, and
  spowse can make their day better without being a blocker for anything."_
- _"spowse should also be able to detect all the corporate endpoint management and security software
  installed, and active, so it can assess what limitations it has and what it shouldn't try to touch
  in case it ends up broken half way, and some ways perhaps to test that. this is a plan for later,
  not right now."_

So one read-only command, run first, that answers: what is here, what won't work here, and what
would spowse change. `inv wsl.check`, `inv net.check`, `inv deploy.status` and
`inv home.list-claims` are each a piece of it.

## What it reports

1. **What is installed, and by whom**: Scoop, winget, an installer, IT, or by hand; apt, snap, a
   script on Linux. For each thing spowse would install: absent, there in spowse's way, or there in
   another way.
2. **What manages and guards the machine**: enrolment (Entra, domain, Intune, Configuration Manager,
   Jamf-like tools), endpoint security (Defender and its rules, CrowdStrike, SentinelOne, Carbon
   Black, Sophos, Zscaler and other proxies), App Control, AppLocker, PowerShell policy and language
   mode, `DisableMSI`, long paths, Developer Mode, whether WSL is allowed.
3. **What follows from that**: which steps can work, which can't, which would need IT, and what
   spowse won't touch.

Two forms of the same answer: text for a person, and JSON for an agent.

## How to know a limit without leaving a mess

Reading settings says what should happen; small harmless tries say what does. Each works in a
temporary folder of its own and removes it: start an unsigned program built for this, run a `.ps1`,
create a junction, write a user `PATH` value and take it back, download a small file from each host.
A refusal is an answer, not an error. Nothing may try to get around a control, and nothing may look
like an attack to the software that watches: an alert to IT would be a failure of this command.

Whatever is then installed goes one app at a time, each complete or undone, so being stopped halfway
never leaves something broken.

## The user stays in charge

- Spowse describes and proposes; it changes nothing that wasn't asked for.
- Everything it installs is a normal install that updates and uninstalls without spowse. Deleting
  spowse breaks nothing. One exception today: `docker.connect-windows` runs a file from the
  checkout.
- The docs should say so early, and never call it a package manager.

## Open questions

- [NEEDS CLARIFICATION: Is detecting security software by its services, drivers and folders itself
  seen as suspicious by some of it? To be found out from their documentation and in the VM, before
  anyone runs it at work.]
- What should happen with an app that is already there in another way: leave it, or offer to replace
  it? Recommended: leave it and say so.

## Recommended direction

After the VMs work: the list of installed things first, since redoing the Windows PC needs it; then
the limits, tried against the lockdown stages in
`plans/2026-12-23-corporate-locked-down-windows.md`.
