---
status: idea
updated: 2026-12-23
---

# What a real Windows PC has that spowse does not install

## Context

The user, 2026-12-23: _"also look at all the tools i have installed on this machine and make an
inventory of things that could make sense to be a part of spowse that i might have missed."_

Compared: Scoop's apps, uv tools, installed programs, Store apps, editor extensions, fonts, user
variables, Git's global settings, `win-configs`, and `setup.toml`. Games, media, drivers, chat, VPN
and sync clients of one vendor were left out. "In Scoop" was checked against the local buckets.

The measure is the user's: _"spowse should stay sensible, as its title suggests"_. An opinion
belongs in `win-configs`.

## Missing, and spowse needs it

- **Node** — `npx` installs every skill, so agent skills can't be installed on Windows without it.
  The PC uses `main/fnm`. Linux uses nvm, which has no Windows version.
- **Claude Code** — its own installer, no admin. It updates itself, so not Scoop. Waits for the
  answer on which agents Windows gets.
- **A Nerd Font** — `nerd-fonts/CascadiaCode-NF`. `inv fonts.install` is for Linux only.
- **Git's settings** — `core.autocrlf`, the SSH address for pushes, and which `ssh` Git uses. The PC
  has Git on Windows' own `ssh`, set by hand. Both work with `spowse-askpass`.

## On the PC, and a good fit

- **PowerShell 7** — `main/pwsh`. Everything here must work without it. It can't be updated from
  inside itself.
- **7-Zip** — `main/7zip`. Scoop uses it to unpack, so it often arrives anyway.
- **WezTerm** — `extras/wezterm`; on Linux it is here already. Or Windows Terminal, which Windows
  has.
- **Herdr** — on Linux it is here already; its Windows installer needs no admin.
- **VS Code and JetBrains Toolbox** — on Linux both are here. Both update themselves, so their own
  installers, per user.
- **Bitwarden's command line** — `main/bitwarden-cli`. `inv secrets.put --bitwarden` uses it.

## On the PC, and missing on Linux too

- **Obsidian** — the vaults are part of how agents work here.
- **Syncthing**, with its tray program on Windows. Its built-in updater has to be off under Scoop.
- **`smartmontools`** — reads a drive's health. Needs admin on Windows to be of use.
- **Ghostscript and PDFtk** — for working on PDFs from scripts.
- **`nexus-brain`** — a uv tool of the user's own; the skill of the same name expects it.
- **The list of editor extensions** — on neither system.

## Not on the PC, but on Linux, and in Scoop

Cheap to add: one line each in `setup.toml`.

- **For this repo's own gate and similar work** — `dprint`, `shellcheck`, `shfmt`, `actionlint`.
- **Everyday** — `bat`, `eza`, `btop`.
- **Containers** — `dive`, `freelens`. `act` needs an engine.
- **Now and then** — `hyperfine`, `terraform`.

`ctlptl` has no Scoop package. `direnv` has one, but the venv shims already do its work on Windows.

## Better left in `win-configs`, or by hand

- **Opinions** — Oh My Posh and its theme, the shell profile, color schemes, dark mode, Explorer's
  settings, PowerToys, Notepad++.
- **One person's** — Ludusavi, LibreHardwareMonitor, Blender.

## Open questions

- [NEEDS CLARIFICATION: Which of these go in? Recommended: the first list whole, then PowerShell 7,
  7-Zip, the gate's four tools and `bat`, `eza`, `btop`. Obsidian and Syncthing as opt-in, on both
  systems.]

## Recommended direction

1. Node, the font and Git's settings, which a new Windows PC needs before agents work there.
2. The Scoop one-liners, tried together in the Windows VM.
3. The agents, once decided.
4. Close out: what was added is in `docs/packages.md`, and this plan retires.
