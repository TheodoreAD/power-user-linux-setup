---
status: idea
updated: 2026-12-25
---

# Permanent and throwaway WSL distros

## Context

The user, 2026-12-25: _"is there a way for us to have a persistent WSL distro installation that we
consider as an integral part of our setup, and that we don't tear down when we do experiments?"_

WSL runs several distros side by side, and `inv wsl-distro.install --name <name> --no-set-default`
already makes a second one. What is missing is the agreement: today's only distro, `Ubuntu-24.04`,
is both the everyday one and the one the global agent rules call disposable (`config/agents-md/`,
"Checking Linux-side behaviour from the Windows machine").

[PITFALL: distros are separate disks, but they share one virtual machine. `wsl --shutdown` stops all
of them, and so does resizing a disk. An attached physical disk is visible in every one.]

[PITFALL: WSL stops a distro about 20 seconds after its last session ends, services included. On
2026-12-25 that dropped a read-only mount in the middle of a task.]

## Open questions

[NEEDS CLARIFICATION: does the permanent distro stay running all the time? It keeps services such as
Docker answering, and holds its memory.]

## Recommended direction

1. `Ubuntu-24.04`, the default, becomes the permanent one: set up by this repo, backed up, never
   removed for a test.
2. Experiments get their own, such as `scratch`, made and removed with `wsl-distro.install` and
   `remove`.
3. `wsl-distro.remove` refuses the default distro unless forced. Check what its `--force` covers
   today.
4. A task that exports the permanent distro to the backup disk (`wsl --export`), and one that keeps
   it awake.
5. Change the global rule to say that only a throwaway distro is disposable.
