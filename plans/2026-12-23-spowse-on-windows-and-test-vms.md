---
status: idea
updated: 2026-12-23
---

# Spowse on native Windows, and the VMs that test it

## Context

The user, 2026-12-23: _"we need to make spowse (this repo) work from windows. this is my daily
driver pc and i don't want to risk anything."_ The Linux machine was the testing ground until now,
and switching between machines isn't practical, so Windows and Linux both have to be testable from
the Windows machine.

This plan owns the overall shape, the hard blockers and the test VMs. The Scoop method, Windows
script installs and the per-app updater choices stay in
`plans/2026-12-21-scoop-vs-self-updating-installers.md`.

- [DECISION: **Tests run locally only, not in CI.** User, 2026-12-23: _"i don't need it in ci, just
  locally"_.]
- [DECISION: **Inside the Windows guest, spowse gets no admin rights and no UAC prompt.** The one
  exception is installing WSL, for testing. Admin on the host is fine: _"i don't mean admin on this
  machine, i mean on the guest os"_.]
- [DECISION: **No Docker Desktop, and whatever needs it is skipped on Windows, but not in WSL.** It
  needs admin.]
- [DECISION: **`win-configs` ends as a dotfiles repo at most.** Opinionated setup stays out of
  spowse: _"spowse should stay sensible, as its title suggests"_.]

## Hard blockers for a standard user on Windows

Nothing in spowse can get around these. It can only detect them, say so and skip.

- **Turning WSL on** — needs admin once, and a restart. Adding a distro afterwards is per user.
- **The Windows `ssh-agent` service** — disabled on a fresh install, and enabling it needs admin.
  The whole "Git over SSH" section of `win-configs` depends on it. Ways round it: HTTPS through `gh`
  or Git Credential Manager, or the agent that ships with Git.
- **A Docker engine** — none runs natively without admin. The command-line clients install fine and
  can use an engine in WSL.
- **Symbolic links** — need admin or Developer Mode. Junctions work for directories; files need a
  copy or a shim. `util.ensure_symlink_path` is the code this hits.
- **Machine-wide settings** — long paths (`HKLM`), inbound firewall rules, services, drivers.
  Hardware monitoring and disk health tools fall here. Git's own `core.longpaths` is per user.
- **An organization's policy** — AppLocker or App Control blocking programs in user folders, an
  execution policy set by Group Policy, or PowerShell's constrained language mode. Scoop needs
  `FullLanguage` mode. Any of these stops the whole approach.

[UNVERIFIED: the Visual C++ runtime. Scoop's manifests for `ripgrep`, `bat`, `btop` and others
mention `vcredist`, whose installer needs admin. Whether they start on a clean Windows without it is
the first thing the VM should answer.]

## What stops spowse itself, in the code

- **No way in.** `install.sh` and `bootstrap.sh` are shell scripts; there is no Windows entry point.
- **`[packages.spowse]` lists only Linux**, and `setup` calls `ensure_sudo` before anything else.
- **No Scoop install method.** Of 144 packages, 5 list Windows. About 47 of the rest have a package
  of the same name, or of the same command, in Scoop's buckets (name match only, not reviewed).
- **`tasks/tools.py` is POSIX-only** — scripts are fed to `sh`, binaries get `chmod +x`, archives
  need GNU `tar --wildcards`.
- **`tasks/verify.py` wraps each check in coreutils `timeout`.** Windows' own `timeout.exe` is a
  different program that only waits.
- **The shell phase is zsh.** Windows needs the PowerShell profile as its counterpart.

## Windows 11 Pro and Enterprise

For what spowse does, the edition makes no difference; the organization's policy does. From
Microsoft's pages, read 2026-12-23:

- **AppLocker and App Control** are enforced on both.
- **Credential Guard** is Enterprise and Education only, and on by default there for domain-joined
  machines.
- **Support** is 24 months per release for Pro and 36 for Enterprise.

So the Enterprise evaluation image is a fair stand-in for either. An organization's restrictions
have to be added to it on purpose, as a second test.

## Which virtualization

Proposed, not yet confirmed: **Hyper-V for both guests**, driven by one small Python tool in this
repo. It is already on, it is the only option that needs no extra layer for Windows, and Microsoft
documents WSL 2 running inside such a guest with
`Set-VMProcessor -ExposeVirtualizationExtensions $true`.

| **Option**                   | **What was found**                                                                                                                      | **Verdict**                      |
| ---------------------------- | --------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------- |
| **Hyper-V**                  | Checkpoints restore from PowerShell; commands and files reach a Windows guest with no network                                           | Use for both                     |
| **Throwaway WSL distro**     | `wsl-distro.install --name test --no-set-default` exists already                                                                        | Use for quick Linux and WSL      |
| **Multipass 1.17**           | New Windows driver. Open bugs: can't launch (#5563), and `exec` output stalls when it isn't a console (#5680), which is how we'd use it | Not now; look again after 1.17.3 |
| **VMs in WSL (KVM, dockur)** | Creating a VM works on this machine. A Windows guest is one layer deeper, and an October 2026 update broke this on AMD                  | Fallback                         |
| **Windows Sandbox**          | Runs as admin by default, so it hides exactly the failures we look for; one at a time; `wsb exec` returns no output                     | No                               |
| **Vagrant**                  | No release since August 2025; its box hosting closes 2026-12-31                                                                         | No                               |
| **VMware, VirtualBox**       | Work next to Hyper-V in recent versions, and add nothing Hyper-V lacks here                                                             | No                               |
| **Packer**                   | Its Hyper-V plugin supports a TPM and Secure Boot                                                                                       | Only if building by hand hurts   |
| **AutomatedLab**             | Made for labs of many servers; Ubuntu Desktop isn't supported                                                                           | No                               |

[PITFALL: **A remote session is not a desktop session.** Windows refused Scoop's junctions over SSH
with error 448 (`plans/2026-09-07-agents-md-and-skills-on-native-windows.md`), and PowerShell Direct
may do the same. Tests of the standard user have to run in a real sign-in: automatic sign-in plus a
task started in that session, with the output written to a file and copied out.]

## Open questions

- [NEEDS CLARIFICATION: Is Hyper-V for both guests confirmed? It needs one admin prompt on the host,
  to join the Hyper-V Administrators group, then signing out and in.]
- [NEEDS CLARIFICATION: What moves from `win-configs` into spowse? Proposed: Scoop and its core tool
  set, fonts, `PATH`, Git defaults, the SSH config, `PYTHONUTF8`, `fnm`, and a plain PowerShell
  profile. Staying out as personal: the prompt theme, PyCharm and WezTerm looks, the Claude status
  line and preferences, `set-refresh.py`, Obsidian and Syncthing. `drive-salvage` would go to
  `agent-skills`.]

## Recommended direction

Nothing runs on the host beyond the VM tool itself until step 5.

1. **VM tool and clean images.** Ubuntu 24.04 from the cloud image, set up by cloud-init and reached
   over SSH. Windows 11 Enterprise evaluation, installed unattended, with an admin account for setup
   and a standard account for tests. The evaluation lasts 90 days, so building it is one command. A
   clean checkpoint of each; every run starts by restoring it. Images live outside the repo.
2. **Linux first**: `install.sh` and `inv setup` in the Ubuntu VM, to prove the loop on something
   known to work.
3. **Windows by hand once**: as the standard user, Scoop and the core tools, to confirm or correct
   the blockers above, the Visual C++ question first.
4. **Windows in spowse**: an entry point, the Scoop method, `tools.py` and `verify.py`, then a
   Windows setup phase. Each lands only after it passes in the VM.
5. **Absorb `win-configs`** one piece at a time, tested in the VM, then on the host in dry-run
   first.
6. **WSL inside the Windows VM**, for the whole path from a clean Windows to a working distro.
7. **Close out**: move the lasting parts to `docs/` and `contributing/`, retire this plan and
   correct the ones it cites, then tell the user the session can be cleared.
