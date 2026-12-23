---
status: idea
updated: 2026-12-23
source_repo: personal/herdr-tsukimori
source_session: d347580a-439a-4516-a33f-b567891699c1.jsonl
source_moment: 2026-12-23T10:11:00Z
source_plan: 2026-12-23-keyboard-without-a-mouse.md
---

# A scanner for the keyboard shortcuts a machine already uses

## Context

The user, 2026-12-23, on keyboard shortcuts for Herdr: "if this is hard, build a python tool that
scans for all the shortcuts, we might need it for other projects, and put it under a skill in agent
skills or under spowse as a system diag for the os. we might already have something for ubuntu, if
not it's a good thing to add to the list of things to do for power user linux setup's plans of vm
testing. don't get stuck on this for the release, just make a plan."

The first user of it is herdr-tsukimori's plan `2026-12-23-keyboard-without-a-mouse.md`.

## Evidence

- **Ubuntu**: no tool exists. `docs/keybindings.md` is a map made by hand from `gsettings` and
  `dconf`, most of it from 2026-08-08, with the commands to check it again. `tasks/screenshot.py`
  reads and writes two of those keys.
- **Windows**: nothing found in this repo, win-configs or the dev vault.
- **Read on the Windows PC on 2026-12-23**: PowerToys' `settings.json` per module and its Command
  Palette's own, both under `%LOCALAPPDATA%`, give modifiers and a key code; the `Hotkey` of every
  `.lnk` in the Start menu and on the desktop was empty.

## Where a shortcut can be found

- **Windows, readable**: the two above, and the config files of programs (Herdr's `keys.json`,
  Windows Terminal, WezTerm, VS Code, Claude Code's `keybindings.json`).
- **Windows, not readable**: who registered a global hotkey. [UNVERIFIED: from general knowledge,
  not tried. A program can try to register one itself and see it refused, which says that it is
  taken and not by whom.] Windows' own Win+ keys come from a list.
- **GNOME**: `gsettings` for the three schemas in `docs/keybindings.md` and the media keys, `dconf`
  for extensions.

## Open questions

- Where it lives. Recommended: here, as a read-only `inv` task (a diagnosis of the machine, for both
  systems), since the Ubuntu half replaces a page kept by hand. A skill in agent-skills could call
  it later.

## Recommended direction

1. One output for every source: the keys in one spelling, what they do, who has them, whether they
   are global or of one program, and the file they were read from.
2. Two questions it answers: what is this key used for, and which of these keys are free.
3. The readable sources first, on Windows and GNOME. What cannot be read is named in the output and
   never left out in silence.
4. Tests on made-up files. The real reading goes on the list for the test VMs in
   `plans/2026-12-23-spowse-on-windows-and-test-vms.md`: a clean Windows and a clean Ubuntu give the
   lists of defaults.
5. `docs/keybindings.md` is then written by the task and checked for drift.
