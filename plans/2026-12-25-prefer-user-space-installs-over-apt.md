---
status: idea
updated: 2026-12-25
---

# Prefer user-space installs over apt on Linux

## Context

The user, 2026-12-25: _"even for linux we should be more inclined to install anything we can install
in the user space, not with apt, make a plan for that but don't start it yet."_

Windows already works this way: a plain `inv setup` installs everything for the user alone, and what
needs admin is a separate, opt-in part (`inv setup --admin`, `WINDOWS_ADMIN_PHASE` in
`tasks/setup.py`). The same two audiences exist on Linux: a locked-down work machine where sudo is
missing or awkward, and a machine of one's own. On Linux, though, `inv setup` starts with
`util.ensure_sudo()`, and without sudo it installs nothing at all.

What `setup.toml` declares for Linux today, by method (counted 2026-12-25, sections that are off
included):

- **Needs root:** 44 `apt`, 9 `apt-repo`, 7 `deb-github`, 6 `deb-url`, 1 `apparmor-profile`.
- **Already user-space:** 22 `gnome-extension`, 15 `uv-tool`, 11 `script`, 10 `archive`, 10
  `wrapper-script`, 4 `git-clone`, 2 `binary`, and Node through nvm.

So this changes a default for some sections, and needs no new idea. `archive` and `binary` already
put programs in `~/.local`.

## A first sorting

By what the package is, from general knowledge of each project. Nothing here was checked against its
current releases.

**Likely to move: single programs with upstream binaries**

- from `apt`: `fd`, `ripgrep`, `fzf`, `eza`, `bat`, `jq`, `direnv`, `btop`, `ncdu`
- from `apt-repo`: `gh`, `kubectl`, `terraform`
- from `deb-github`: `k9s`, `hyperfine`, `dive`

Moving some of these also drops workarounds for Ubuntu's names, such as `fdfind` for `fd`.

**Possible, with a cost to weigh: desktop apps**

- `wezterm`, `obsidian`, `freelens`, `flameshot`, `vscode`

**Stays with root: part of the system, or needs rights a user doesn't have**

- services and kernel features: `docker`, `tailscale`, `openssh-server`
- the login shell: `zsh` has to be listed in `/etc/shells`
- libraries, compilers and desktop plumbing: `build-tools`, `gnome-keyring`, `dbus-user-session`,
  `xdg-desktop-portal-gnome`, `fontconfig`, `network-dev`, the `*-deps` sections
- the browsers and the Citrix packages

**Needed before anything else can be installed:** `curl`, `git`, `unzip`. A machine without sudo has
to have these already, so the setup should check for them and say so.

[PITFALL: Ubuntu 24.04 stops unprivileged programs from creating user namespaces unless an AppArmor
profile allows it. Electron and Chromium apps use them for their sandbox, so one moved from a `.deb`
to the home folder may refuse to start, and the profile that fixes it needs root.
`[packages.apparmor-jbr-cef]` exists for that reason. Never answer it with `--no-sandbox`.]

[PITFALL: apt updates what it installs, and nothing updates an `archive` or `binary` package today.
Moving a program without giving it an update path trades a sudo prompt for old versions with unfixed
security holes.]

[PITFALL: a machine that already has the apt version would have two copies after the move, and PATH
order decides which one runs. The move has to remove the old one, or say that it is there.]

## Open questions

[NEEDS CLARIFICATION: what installs and updates these programs? Scoop does it on Windows.
Candidates: this repo's own `archive` method plus an update task, `mise` (already weighed for Node
in `plans/2026-08-25-dev-distro-learnings.md`), or Homebrew. Homebrew's usual Linux location is
outside the home folder and needs root once to create. Compare them on checksums, updates and
offline or proxied networks before choosing.]

[NEEDS CLARIFICATION: should a plain `inv setup` on Linux stop asking for sudo altogether, with the
root part behind `--admin` as on Windows? It is the consistent shape, but a new personal machine
would then need two commands for Docker, zsh and fonts.]

[NEEDS CLARIFICATION: do the desktop apps move too, or only the command-line programs?]

## Recommended direction

Not started, at the user's request. In this order when it is:

1. Settle the installer question with a trial of two or three programs, checksum and update
   included.
2. Move the command-line programs first, in small groups, each with a check that the apt copy is
   gone.
3. Split Linux setup into a user part and a root part, and try the user part as a user without sudo
   in the `linux` test VM (`tasks/vm.py`).
4. Take the desktop apps one at a time, or leave them.
5. Rewrite "Install channel rule" in `docs/updating.md`, which today prefers `apt` for programs that
   don't update themselves, and close with the plan's retirement.
