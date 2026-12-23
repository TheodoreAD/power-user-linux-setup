---
status: planned
updated: 2026-12-21
---

# Scoop vs self-updating installers

## Context

Asked 2026-12-21 after installing Google Antigravity CLI (`agy`) with the official Windows installer
instead of through `spowse` / PULSE: Scoop is preferred for ordinary Windows packages, but software
with built-in auto-update should stay off Scoop, and there should be a written rule for it.

[DECISION: **Scoop stays for ordinary Windows packages, and software with built-in auto-update stays
off Scoop.** User, 2026-12-21: _"i don't want to keep anything off scoop necessarily, i love scoop,
but things that have auto-update should be off it, and we should have a rule for this."_]

### Why the two clash

Scoop tracks each package by its manifest version directory (`~/scoop/apps/<pkg>/<ver>`),
`manifest.json`, and `install.json`. When an app updates itself outside Scoop, it either overwrites
files in place and drifts from Scoop's tracked version, or the package manager disables the built-in
updater and pins you to whatever the bucket last synced. (Scoop's own `extras/antigravity` desktop
manifest comments out `app-update.yml` to avoid this conflict.)

Measured on this machine 2026-12-21, both native installs were ahead of the local Scoop `main`
bucket:

- `claude`: **`2.1.353`** (`~/.local/bin/claude.exe`) vs Scoop `main/claude-code.json` **`2.1.332`**
- `agy`: **`1.6.1`** (`%LOCALAPPDATA%\agy\bin\agy.exe`) vs Scoop `main/antigravity-cli.json`
  **`1.5.19`**

### Three buckets, verified against local manifests and upstream docs (2026-12-21)

1. **Auto-updates or updates in place (stays off Scoop — use the native installer):**
   - `claude` (Claude Code): background auto-update with the native installer (`install.sh` /
     `install.ps1`). Already `method = "script"` on Linux in `setup.toml`.
   - `agy` (Antigravity CLI): ships `agy update` and official installers (`install.sh` on Linux,
     `install.ps1` / `install.cmd` on Windows). Note: `extras/antigravity` is the Antigravity 2.0
     desktop app, **not** the CLI (`main/antigravity-cli` is the CLI).
   - `copilot` (GitHub Copilot CLI): ships `copilot update`, `/update`, and startup auto-update
     checks (`auto_update`). Currently served here via VS Code's shim. Official standalone installs:
     `https://gh.io/copilot-install` on Linux/macOS; on Windows, docs list
     `winget install
     GitHub.Copilot` or `npm install -g @github/copilot` (no documented
     `install.ps1`).
   - `codex` (OpenAI Codex CLI): ships `codex update` and standalone installers (`install.sh` /
     `install.ps1`), alongside npm `@openai/codex`.
   - `opencode`: ships `opencode upgrade` and config `update: "auto" | "notify" | "disable"`;
     built-in upgrade does not reliably update Scoop installs.
   - `herdr`: installed via `install.ps1` and self-updates (`docs/herdr.md`).
2. **Has a self-updater that yields to external package managers (either channel works; don't
   mix):**
   - `uv`: `uv self update` refuses to run under Scoop and cleanly defers to `scoop update uv`.
3. **No built-in self-updater (belongs in a package manager — `apt`/`apt-repo` on Linux, Scoop on
   Windows):**
   - `gh` (GitHub CLI): `cli/cli` intentionally has no self-update command and delegates updates to
     `apt`/`brew`/`winget`/`scoop` (issues `#166`, discussion `#3231`). Already `apt-repo` on Linux
     and Scoop on Windows.

### Full audit of installed Scoop apps (2026-12-21, 29 apps excluding `scoop`)

Checked every installed app against its local Scoop manifest (`notes`, `post_install`,
`installer.script`), live `current` directory version, and upstream updater behavior. No app has
drifted from its Scoop version directory yet, **but three have built-in auto-update/upgrade
mechanisms** — and `syncthing` is actively armed:

| Status               | Apps (bucket, installed ver)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | Updater behavior / action                                                                                                                                               |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Action: armed**    | `syncthing` (`main`, `2.1.7`)                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | `%LOCALAPPDATA%\Syncthing\config.xml` has `<autoUpgradeIntervalH>12</autoUpgradeIntervalH>` and `STNOUPGRADE` is unset. Set `STNOUPGRADE=1` / `0`, or move off Scoop.   |
| **Action: conflict** | `obsidian` (`extras`, `1.15.1`), `oh-my-posh` (`main`, `33.3.0`)                                                                                                                                                                                                                                                                                                                                                                                                                                                   | `obsidian`: toggle **Automatic updates** off (`Settings -> General`) or move off Scoop. `oh-my-posh`: has `upgrade` + optional `auto: true`; disable or move off Scoop. |
| **Yields / manual**  | `uv` (`main`, `0.13.9`), `git` (`main`, `2.56.1`)                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | `uv self update` refuses under Scoop; `git update-git-for-windows` is manual only (no background auto-update). Safe in Scoop if not mixed.                              |
| **Notify / DB only** | `wezterm` (`extras`, `20240203-110809-5046fc22`), `ludusavi` (`extras`, `0.31.0`)                                                                                                                                                                                                                                                                                                                                                                                                                                  | `wezterm` only notifies (`check_for_updates`); `ludusavi` updates its game-save manifest DB only, never `ludusavi.exe`. Safe in Scoop.                                  |
| **No self-updater**  | `7zip` (`26.06`), `CascadiaCode-NF` (`3.4.0`), `CascadiaCode-NF-Mono` (`3.4.0`), `curl` (`8.23.0_9`), `dark` (`3.14.1`), `docker` (`29.10.0`), `docker-compose` (`5.8.0`), `fd` (`10.5.2`), `fnm` (`1.39.0`), `gh` (`2.105.0`), `ghostscript` (`10.08.0`), `go` (`1.27.4`), `helm` (`4.3.2`), `jq` (`1.8.2`), `kind` (`0.33.0`), `kubectl` (`1.37.2`), `librehardwaremonitor` (`0.9.6`), `pwsh` (`7.7.0`), `ripgrep` (`15.2.0`), `smartmontools` (`7.5`), `syncthingtray` (`2.1.9`), `tilt` (`tilt-dev`, `0.37.9`) | Belongs in Scoop. Note `pwsh` must be updated via `powershell.exe -Command "scoop update pwsh"`, not from inside `pwsh`.                                                |

[UNVERIFIED: **Obsidian's current Automatic updates toggle on this machine.** Verified `obsidian`
`current` directory is `1.15.1` (matching Scoop), but did not inspect the in-app setting inside
`%APPDATA%\obsidian`.]

### Relationship to `win-configs` plans (checked 2026-12-21)

Searched all open family plans for `win-configs` and `absorb`: **there is no existing plan to absorb
all of `win-configs` into `spowse` / PULSE.** The prior plans only cover pieces:

- `plans/2026-09-07-agents-md-and-skills-on-native-windows.md` moved `AGENTS.md` and skills here,
  leaving Scoop, the terminal, and the `pwsh` profile in `win-configs` (updated 2026-12-21 to link
  here for the direction change).
- `plans/2026-12-20-herdr-setup-shape-and-maintenance.md` tracks moving Herdr out of `win-configs`.
- `win-configs` store plan `2026-11-28-app-updates-without-auto-updaters.md` covers non-Scoop
  desktop apps (XnView, PDF-XChange, Vortex, K-Lite, etc.) updated via `winget` or manual download.

### What PULSE / `spowse` lacks today on Windows

- `tasks/util.py`'s `PackageMethod` has no Windows package method (`scoop` or Windows `script`).
- `tasks/tools.py`'s `_install_script` is POSIX-only (`curl -fsSL ... -o ...` fed to `sh`/`bash`),
  and `_install_binary` hardcodes `~/.local/bin/<cmd>` plus `chmod +x`.
- `tasks/verify.py` wraps command checks in POSIX `timeout 15s ...`.
- Only `agents-md`, `agent-skills`, `venv-shims`, and `basedpyright-lsp` currently list `"windows"`
  in `platforms`; even `[packages.spowse]` is `platforms = ["linux"]`.
- `plans/2026-09-07-agents-md-and-skills-on-native-windows.md` currently assigns Scoop packages to
  `win-configs`, noting that a `scoop` method here only pays off once more than one package needs
  it.

[PITFALL: **No piped remote scripts on Windows either.** Follow the repo's no-pipe rule
(`install.sh` and `tools.py`): download `install.ps1` to a temp file first and run it via PowerShell
`-File`, never `irm ... | iex`, so a failed download fails loudly instead of exiting 0.]

[PITFALL: **`~/.gemini/GEMINI.md` mirror activates as soon as `~/.gemini` exists.** Installing `agy`
creates `~/.gemini` and `~/.gemini/antigravity-cli`, which triggers `[packages.agents-md]`'s
`also_deploy_to` entry for `~/.gemini/GEMINI.md` on the next `inv deploy.all --name agents-md`.
Verify whether `agy` reads `~/.gemini/GEMINI.md`, `~/.agents/AGENTS.md`, or both before letting that
copy diverge or go unused.]

## Rule (landed in docs 2026-12-21)

Published in `docs/updating.md#install-channel-rule` and linked from `docs/configuration.md`:

> **Install channel rule:** Use the package manager (`apt`/`apt-repo` on Linux, Scoop on Windows)
> for software with no built-in auto-updater, or whose updater explicitly yields to external package
> managers (like `uv`). Use the vendor's native installer instead for software with built-in
> auto-update (`claude`, `agy`, `copilot`, `codex`, `opencode`, `herdr`), and never track an
> auto-updating app in Scoop. Check a package's updater behavior before declaring it.

## Open questions

- [DECISION: gh stays on Scoop (no self-updater). Install Copilot CLI separately to keep them
  decoupled since it updates very frequently. (decided 2026-12-21)]
  - The question as it stood: **For `gh`, did you mean GitHub Copilot CLI (`copilot`), or should
    GitHub CLI (`gh`) also leave Scoop despite having no self-updater?** `gh` intentionally has no
    self-update command; `copilot` does.
- [DECISION: Absorb any installation and configuration task from win-configs into spowse (PULSE),
  rather than keeping Scoop split out in win-configs. (decided 2026-12-21)]
  - The question as it stood: **Should this repo own Windows `script` installs only (leaving Scoop
    in `win-configs`), or also add a `scoop` method and `"windows"` on `[packages.spowse]`?** Adding
    PowerShell support to `tools.py`'s `script` method covers every self-updating CLI (`agy`,
    `claude-code`, `herdr`) without moving Scoop out of `win-configs`.
- [DECISION: Put it wherever it has impact today (docs/updating.md and docs/configuration.md);
  win-configs will likely be absorbed into spowse. (decided 2026-12-21)]
  - The question as it stood: **Where should the rule live durably?** Candidates:
    `docs/configuration.md` (and `setup.toml`'s header comment), `win-configs` where Scoop lives,
    and/or a note in the shared vault (`20-areas/`) so cross-repo decisions follow it too.
- [DECISION: Audit everything installed with Scoop (done 2026-12-21, all 29 apps excluding scoop
  itself). (decided 2026-12-21)]
  - The question as it stood: **Should the audit cover only AI CLIs first, or every currently
    installed Scoop app?** `obsidian`, `syncthing`/`syncthingtray`, `wezterm`, and others may have
    their own auto-updaters or Scoop-side patches.

## Recommended direction

1. **Docs rule landed (2026-12-21)** in `docs/updating.md` and `docs/configuration.md`. Re-state it
   in `setup.toml`'s header comment once Windows package methods are added.
2. **Resolve the three Scoop conflicts found in the audit:** decide per app whether to move off
   Scoop or disable its built-in updater — `syncthing` (`STNOUPGRADE=1` / `autoUpgradeIntervalH=0`),
   `obsidian` (`Automatic updates` off), and `oh-my-posh` (`disable
   upgrade` / `auto: false`).
3. **Design the `win-configs` absorption into `spowse` / PULSE:** inventory `win-configs`'s
   remaining install/config tasks (Scoop set, terminal, `pwsh` profile, scheduled tasks like
   LibreHardwareMonitor), add `PackageMethod.SCOOP` + `"windows"` on `[packages.spowse]`, and update
   `plans/2026-09-07-agents-md-and-skills-on-native-windows.md`.
4. **Add Windows `.ps1` support to `method = "script"` in `tasks/tools.py`** (download to temp file,
   invoke `pwsh` / `powershell.exe -NoProfile -NonInteractive -File <script>`, never `irm | iex`),
   plus a Windows-safe timeout in `tasks/verify.py` (Python `subprocess.run(..., timeout=...)`
   instead of coreutils `timeout`).
5. **Declare `[packages.antigravity-cli]` in `setup.toml`** (Linux: `install.sh` via `bash`;
   Windows: `install.ps1` via PowerShell, `check_cmd = "agy"`), and align `[packages.claude-code]`
   for Windows if desired. Keep `gh` in `apt-repo` / Scoop and install `copilot` separately so their
   update cadences stay decoupled (Linux: `https://gh.io/copilot-install`; Windows: the one VS Code
   installs, or the release zip with its checksum, since winget and global npm packages are ruled
   out by `plans/2026-12-22-installers-without-winget-npm-or-admin.md`).
