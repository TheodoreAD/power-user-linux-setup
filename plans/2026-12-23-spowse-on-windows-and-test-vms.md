---
status: in-progress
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

- [DECISION: **The goal is to redo the current Windows setup with spowse**, at no risk or very low
  risk. User, 2026-12-23: _"the goal is to be able in the end to use spowse to redo our current
  windows setup"_. What the VMs teach may change the daily setup too.]
- [DECISION: **Everything is installed in the user's home folder**, never in `Program Files` or at
  the top of `C:`. User, 2026-12-23: _"everything needs to be in user space, meaning the user
  home"_.]
- [DECISION: **Other repos may be changed to get there**, pushed included, and everything ends up
  working on Linux and Windows; macOS isn't tested. User, 2026-12-23: _"modify hekate as you see
  fit, and any other repo as you see fit"_.]
- [DECISION: **Everything in spowse works on Windows PowerShell 5.1.** User, 2026-12-23: _"we can't
  rely on anyone using 7"_. PowerShell 7 is a package like any other.]
- [DECISION: **SSH keys are the way to GitHub and GitLab, so the agent has to be tried**, not worked
  around with HTTPS. User, 2026-12-23: _"ssh agent should be tried, we want ssh keys to be used with
  github and gitlab"_.]
- [DECISION: **Every roadblock is hit for real.** Only turning WSL on may use admin in the guest;
  everything else is tried as the standard user, and what fails is recorded here.]

What a corporate machine adds, the review of each app and the Python-only rule are in
`plans/2026-12-23-corporate-locked-down-windows.md`. Scoop stays the main package manager.

## Hard blockers for a standard user on Windows

Nothing in spowse can get around these. It can only detect them, say so and skip.

- **Turning WSL on** — needs admin once, and a restart. Adding a distro afterwards is per user.
- **The Windows `ssh-agent` service** — disabled on a fresh install, and enabling it needs admin.
  Started by the user as a program it stops at once, unable to create its registry key. The whole
  "Git over SSH" section of `win-configs` depends on it. **It can be done without**, see "SSH keys
  without admin".
- **A Docker engine** — none runs natively without admin. The command-line clients install fine and
  can use an engine in WSL.
- **Symbolic links** — need admin or Developer Mode. Junctions work for directories; files need a
  copy or a shim. `util.ensure_symlink_path` is the code this hits.
- **Machine-wide settings** — long paths (`HKLM`), inbound firewall rules, services, drivers.
  Hardware monitoring and disk health tools fall here. Git's own `core.longpaths` is per user.
- **An organization's policy** — AppLocker or App Control blocking programs in user folders, an
  execution policy set by Group Policy, or PowerShell's constrained language mode. Scoop needs
  `FullLanguage` mode. Any of these stops the whole approach.

**The Visual C++ runtime is not one of them.** Measured in the VM, 2026-12-23: a clean Windows has
none, and its installer needs admin. Everything from Scoop starts without it, `rg` included, but
Herdr does not. `inv windows.configure-vc-runtime` gives it the signed copy that python.org's Python
brings.

## What stops spowse itself, in the code

- ~~**No way in.**~~ `install.py`, since 2026-12-23.
- ~~**`[packages.spowse]` lists only Linux**, and `setup` calls `ensure_sudo` before anything
  else.~~ `inv setup` has a Windows phase since 2026-12-23.
- ~~**No Scoop install method.**~~ Written 2026-12-23, `tasks/scoop.py`, for 11 packages; more of
  the 47 with a match in Scoop's buckets can follow.
- **`tasks/tools.py` is POSIX-only** — scripts are fed to `sh`, binaries get `chmod +x`, archives
  need GNU `tar --wildcards`.
- ~~**`tasks/verify.py` wraps each check in coreutils `timeout`.**~~ On Windows it uses invoke's own
  limit since 2026-12-23.
- **The shell phase is zsh.** Windows needs the PowerShell profile as its counterpart.

## Windows PowerShell 5.1, and code pages

Measured on 5.1, 2026-12-23. PowerShell 7 does none of these:

- **It reads a file without a BOM in the machine's code page.** One arrow comes back as three
  characters, with no error. So every `.ps1` file we ship stays plain ASCII, which
  `tests/unit/test_vm.py` checks.
- **`Set-Content -Encoding UTF8` writes a BOM, and `>` writes UTF-16.** A BOM alone makes a
  `SKILL.md` unreadable. So Python writes the files, not PowerShell.
- **No `&&`, `||`, `??` or `? :`.** The Git identity block in `win-configs` uses `? :` and fails.
- **`curl` is an alias** for something else. Call `curl.exe`.
- **Scripts are blocked by default**, our own `python.ps1` shims included, until the user's own
  policy is `RemoteSigned`. That is the entry point's first step.

`PYTHONUTF8=1` for the user is part of spowse's Windows setup: it needs no admin and is already set
on the development machine. It covers Python only, so the profile sets the console's encoding too.

## Auto-updating apps and Scoop: what we already have

- **The rule** — `docs/updating.md`, "Install channel rule".
- **Each Scoop app checked, and the choices still open** —
  `plans/2026-12-21-scoop-vs-self-updating-installers.md`.
- **No winget and no global npm, with how each app installs without them** —
  `plans/2026-12-22-installers-without-winget-npm-or-admin.md`.
- **Desktop apps outside Scoop** — a `win-configs` plan in the plans store, which suggests a monthly
  `winget upgrade --all`. That is a personal chore for one machine and stays out of spowse.

## SSH keys without admin

No agent is needed: the key's passphrase is in Windows Credential Manager and `ssh` gets it through
a small helper. Tried in the VM, 2026-12-23. That and every other secret is in
`plans/2026-12-23-secrets-lifecycle-on-windows-and-linux.md`.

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

- [DECISION: Hyper-V for both guests. User, 2026-12-23: "go with hyper v, it seems like a clean
  single solution". The account joined Hyper-V Administrators the same day; it takes effect after
  signing out and in. (decided 2026-12-23)]
  - The question as it stood: Is Hyper-V for both guests confirmed? It needs one admin prompt on the
    host, to join the Hyper-V Administrators group, then signing out and in.
- [DECISION: The proposed split stands. User, 2026-12-23: "your proposed split in 2 is fine".
  (decided 2026-12-23)]
  - The question as it stood: What moves from `win-configs` into spowse? Proposed: Scoop and its
    core tool set, fonts, `PATH`, Git defaults, the SSH config, `PYTHONUTF8`, `fnm`, and a plain
    PowerShell profile. Staying out as personal: the prompt theme, PyCharm and WezTerm looks, the
    Claude status line and preferences, `set-refresh.py`, Obsidian and Syncthing. `drive-salvage`
    would go to `agent-skills`.

## Easy to miss

- **GitLab** — the SSH config in `win-configs` covers GitHub only. The Linux side already handles
  any host through `[[ssh_hosts]]`; Windows should use the same `identity.toml`.
- **Testing SSH without touching a real account** — sign in from the Windows VM to the Ubuntu one
  with a throwaway key. Only the last check needs GitHub and GitLab themselves.
- **A user name with a space, and a Documents folder moved into OneDrive** — both are common, and
  both break paths and `$PROFILE`. A second standard account covers the first.
- **Undo** — before spowse touches the real machine it has to show what it would change, keep what
  it replaces, and remove what it installed. A dry run in the VM is compared with a dry run on the
  host.
- **A company network** — proxy and certificates have Linux tasks only.
- **Updating**, not just installing: a second run a month later, on a machine that has drifted.

## The other repos on Windows, 2026-12-23

Each repo's own `inv quality.check`, run on the development PC:

- **Passed as they were** — repo-tasks, agent-skills, invoke-stubs and one private repo.
- **Pass after a small fix** — two private repos (time zone data, and a test that broke asyncio),
  and scaffoldapy (long paths).
- **Not checked** — herdr-tsukimori and a private repo, where other sessions were working; a second
  private repo, whose tasks did not load; and a third, which has no such task.

For spowse's Git settings on Windows: `core.longpaths` on, for the user. Git needs no admin for it,
and without it `git add` fails past 260 characters.

## Agents that use the VMs like a person

The user, 2026-12-23: _"why can't we have a graphics driver? i'd like agents to be able to simulate
whole experiences in the vm, which means screenshots."_

- **Works today, tried 2026-12-23** — `inv vm.run` starts a program on the signed-in user's desktop,
  `System.Windows.Forms.SendKeys` in the same script types into it, and `inv vm.screenshot` takes
  the picture. Herdr was opened from the Start menu that way, and WezTerm ran a typed
  `bat --version` in its four panes. It found what no check did: Herdr was installed, passed
  `verify.all`, and showed only an error box.
- **Graphics: no driver is needed for WezTerm.** Hyper-V's display has no 3D, but Windows draws
  Direct3D 12 in software. A test config with `config.front_end = "WebGpu"` and
  `config.webgpu_force_fallback_adapter = true` opens the window. `front_end = "Software"` and the
  default both exit. The setting belongs in the test, not in `config/wezterm.lua`: a real PC has a
  graphics card.
- **For a program that insists on OpenGL**: Mesa's software one, `opengl32.dll` from mesa-dist-win
  (26.3.2, with hashes), beside the program. Not tried.
- **The real graphics card**: `Add-VMGpuPartitionAdapter`, and this host offers both of its GPUs for
  it. The guest needs a copy of the host's driver files, again after each driver update, and it is
  said to get in the way of checkpoints, which every test here starts from. Only if software drawing
  is too slow.
- **Clicks, keys and a larger screen, built 2026-12-27** — `inv vm.click`, `vm.type` and `vm.key`
  drive Hyper-V's own mouse and keyboard, so they need nothing in the guest, and `vm.screenshot`
  takes the screen at its real size, 1600x900 from the next start on. A place in the picture is the
  place to click. Tried in Windows: Explorer opened from the taskbar, a path typed, a context menu.
- **Notepad is a bad witness.** Windows 11's loses or repeats letters typed quickly, whichever way
  they are sent. A console got ten of ten lines exactly, without a pause between keys.
- **A desktop in Ubuntu, built 2026-12-27** — `inv vm.restore linux --desktop` returns to a second
  checkpoint, the clean one with GNOME, and makes it the first time. Clicks, keys and typing work
  there as in Windows. It needs `linux-generic`, since the cloud image's kernel has no driver for
  Hyper-V's display, and has to keep networkd, since NetworkManager never brought the network up.
- **`inv setup` on that desktop, 2026-12-27** — one typed command, `install.sh --yes`, runs through
  in 454 s. The first tries found four faults, none of which CI could see: two questions that
  `--yes` did not cover, a check of the keyring that waited for a window without a limit and then
  ended the installation, and a prompt that was put in place and never read.
- **The GNOME tasks there, 2026-12-27** — the twelve extensions are active after signing in again,
  and both screenshot keys work. GNOME asks once whether they may, and a "no" is remembered: the
  keys then do nothing. `inv screenshot.status` shows that now.
- **Open: the permission is given to `bash`**, since the shortcuts start Flameshot through it, so
  any shortcut that runs a bash script may take screenshots too. A small program of its own would be
  asked about by name.
- **Not looked at there yet** — the apps one by one, and `inv identity.init`, which comes after the
  setup.

## Recommended direction

**Where the work stands, 2026-12-27.** The repo has gitflow now: work from `develop`, by pull
request. Both VMs are off. `pulse-windows` holds an installation of release/0.2.0 on top of `clean`,
without WSL. Other sessions use the VMs too, so ask before a restore.

Next: the PowerShell profile and Claude Code's settings from `win-configs`, the uninstall, and a
page in `docs/` once `stable` has `install.py`.

Nothing runs on the host beyond the VM tool itself until step 5.

**State, 2026-12-23: both VMs exist and the loop works.** `tasks/vm.py` has it all: `inv vm.create`,
`vm.restore`, `vm.run`, `vm.copy` and `vm.screenshot`, each for `linux` or `windows`. Each builds
with one command and has one checkpoint, `clean`; Windows takes about ten minutes. WSL has to be
turned on again there before the next Docker test.

Done in them:

- **Linux** — `install.sh` with `inv setup`, headless, from nothing to exit 0. It failed the first
  time, because the tag list suggested in `install.sh` kept the Docker credential helper, which
  needs a login keyring. The list is corrected.
- **The whole way on Windows** — six lines pasted into PowerShell (they are in `install.py`'s
  docstring), no admin: python.org's Python, Scoop, Git, the clone, then `inv setup`, which ends
  with `inv verify.all` passing. After a restart `spowse` runs, and a second setup finds nothing to
  do.
- **Scoop itself** — `inv scoop.install-packages` now installs it with Scoop's own installer, after
  allowing local scripts for the user. uv comes with it, as `main/uv`.
- **uv with python.org's signed Python** — works when that Python's folder is on `PATH` and
  `UV_PYTHON_DOWNLOADS=never`. It takes the full `python-<version>-amd64.zip`, not the embeddable
  one, which has no `venv`. `python.org/ftp/python/index-windows.json` lists each with its hash.
- **Docker from Windows** — `plans/2026-12-23-containers-from-windows-without-docker-desktop.md`.
- **WSL** — `wsl --install --no-distribution` by the admin and one restart. After that the standard
  user installs a distro with `inv wsl-distro.install`.

What driving them taught:

- **`wsl --install` refuses over PowerShell Direct** ("not installed", exit 1), and as a scheduled
  task of an admin who isn't signed in it got "Access is denied". Turn on the two Windows features,
  restart, and install the `.msi` from `microsoft/WSL`'s releases: that works over PowerShell
  Direct.
- **`Restart-VM` is a hard reset**, and Windows forgets a feature that was just turned on. Restart
  from inside, with `shutdown /r /t 0`.
- **Scoop's uv package moves uv's folders** with user variables (`UV_TOOL_DIR` and four more), which
  only programs started later see. Tools installed in the same run were invisible to uv from the
  next sign-in on. `windows.adopt_changes` gives them to the running process.
- **Windows calls `NUL` a terminal**, so an unattended run reached a question and crashed on it.
  `util.confirm` takes the default now.
- **Started from PowerShell 7, Windows PowerShell 5.1 can't load its own modules.** Fixed with
  `util.windows_powershell_env`.

Next, in this order:

- Claude Code's own settings on Windows: `inv setup` installs it and the skills, and leaves the
  settings, which `win-configs` has. They would move here with the rest of it.
- The PowerShell profile from `win-configs`; Git defaults, fonts and `fnm` are done. What else a PC
  in daily use has is in `plans/2026-12-23-windows-tools-spowse-lacks.md`.
- The uninstall.
- A page in `docs/` with the six lines, once `stable` includes `install.py`.

The steps this plan set out with:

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
6. **WSL inside the Windows VM**, for the whole path from a clean Windows to a working distro. Then
   Docker, kind and Tilt from Windows with only the engine in WSL:
   `plans/2026-12-23-containers-from-windows-without-docker-desktop.md`.
7. **Close out**: move the lasting parts to `docs/` and `contributing/`, retire this plan and
   correct the ones it cites, then tell the user the session can be cleared.
