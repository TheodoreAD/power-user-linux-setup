---
status: planned
updated: 2026-12-22
source_repo: personal/herdr-tsukimori
source_session: 19c93ef0-7326-4e2a-9826-d76a594a40f1.jsonl
source_moment: 2026-12-22T19:05:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Installers without winget npm or admin

## Context

For `plans/2026-12-21-scoop-vs-self-updating-installers.md` in that repo, which it answers in part
and corrects in one place. Filed from a herdr-tsukimori session on 2026-12-22. Nothing was
installed, moved or removed.

The user, 2026-12-22: "obsidian, syncthing and oh my posh could leave scoop if they have an easy way
to install without a GUI and don't make changes to the system that are hard to undo. winget is not
an option, it doesn't work on computers without admin. everything that can be needs to be in user
space. doesn't it have a script installer like the others? i'd rather not rely on npm. i use uv
tool, but i don't think i have anything on npm and i'd rather keep it that way for now to keep
complexity lower." And: "we'll get syncthing and obsidian working after we figure out the vaults
structure, it's coming".

- [DECISION: No winget, and no global npm packages. Everything that can be is installed for the user
  alone, without admin.] Belongs in `docs/updating.md`, under the install channel rule.
- [DECISION: Syncthing and Obsidian stay as they are until the vaults structure is settled.]

## Findings (2026-12-22, Windows)

- **Copilot CLI** — no script installer for Windows: `gh.io/copilot-install` calls winget there or
  stops with an error. Two ways without winget, npm or admin:
  - The program VS Code put in `%LOCALAPPDATA%\GitHubCopilotCLI\copilot.exe` (1.0.129, signed by
    GitHub). It updates itself. VS Code's own shim comes before it on PATH. It is registered under
    HKEY_LOCAL_MACHINE, so without VS Code it is not the way to go.
  - `copilot-win32-x64.zip` from the GitHub releases, with `SHA256SUMS.txt`, unpacked into a user
    folder. Undone by deleting it.
  - The other plan's step 5 offers npm or winget for it. Both are out now.
- **npm** — no global package apart from npm itself, which comes with Node through `fnm`. Two things
  still need Node: `npx skills`, which installs our own skills, and herdr-tsukimori's development
  tools, from its lockfile. `claude`, `codex` and `agy` are native programs in user folders.
- **Oh My Posh** — `install.ps1` installs an MSIX for the current user, without admin or a GUI;
  undone with `Remove-AppxPackage`. There is also a plain `posh-windows-amd64.exe`. [PITFALL: The
  PowerShell profile takes its theme from `$env:POSH_THEMES_PATH`, which Scoop sets. The theme file
  needs a place of its own first.]
- **Syncthing** — a zip with one program that updates itself in place; undone by deleting it. It
  isn't running, and its data was last touched in April 2026, although `syncthingtray` starts with
  Windows.
- **Obsidian** — only `Obsidian-1.15.1.exe`. [UNVERIFIED: that `/S` installs it silently for the
  user alone.]

## Recommended direction

1. Write the rule into `docs/updating.md`, and correct step 5 of the other plan.
2. Copilot CLI: keep using the one that VS Code installs. On a machine without VS Code, use the zip
   with its checksum.
3. Move Oh My Posh off Scoop when the profile moves into this repo, with the theme file kept beside
   the profile.
4. Look at Syncthing and Obsidian together with the vaults structure.
