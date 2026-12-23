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

## Decided and built, 2026-12-23

The user: _"all agents should be installable, including cursor cli, but not by default, claude code
should be the only one by default"_, _"powershell 7, 7 zip, bat, eza, btop, not sure what the
checkers are, but if they go through uv that is fine. obsidian should be in by default because of
the second brain that needs it and i will try to push. syncthing optional, not by default."_

- **On by default** — Claude Code, PowerShell 7, 7-Zip, `bat`, `eza`, `btop`, Obsidian (Linux too),
  and through uv `shellcheck`, `shfmt`, `actionlint` and `dprint`. Node, the fonts and Git's
  settings came before.
- **`inv tools.enable`** — Codex, Copilot CLI, Antigravity CLI, opencode, Syncthing, and Grok Build
  in the Cursor CLI's place: Cursor became Grok Build on 2026-11-30, and its docs call
  `cursor-agent` legacy.
- **Not possible yet** — Gemini CLI, which comes from npm only.

## Left over

- **SSH addresses for pushes** — `win-configs` rewrites GitHub's HTTPS address to SSH when pushing.
  Every Git user would get it, so it isn't in Git's shared settings.
- **On Linux, not on Windows** — WezTerm, Herdr, VS Code, JetBrains Toolbox, `dive`, `freelens`,
  `act`, `hyperfine`, `terraform`.
- **On neither** — Bitwarden's command line, `smartmontools`, Ghostscript and PDFtk, `nexus-brain`,
  the list of editor extensions.
- **Stays in `win-configs`** — Oh My Posh and its theme, the shell profile, color schemes, dark
  mode, Explorer's settings, PowerToys, Notepad++, Ludusavi, LibreHardwareMonitor, Blender.

## Recommended direction

1. Herdr and WezTerm on Windows, then the editors.
2. Close out: what was added is in `docs/packages.md`, and this plan retires.
