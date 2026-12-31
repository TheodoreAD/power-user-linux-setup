---
status: in-progress
updated: 2026-12-30
source_repo: ~/plans
source_session: 5f51a623-1d91-46b7-a6a5-44caa2621db9.jsonl
source_moment: 2026-12-28T23:21:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Versions from config and the win configs move

## Context

The user, 2026-12-29, in the head office's tab: "start and agent when possible, out tooling needs to
be in top shape always. also, we should have power user linux setup capable of reinstalling things
based on pins in configs, so we don't need a release every time, that model is broken, don't you
think?"

"Start an agent" answers the offer to move what does something out of win-configs, by
plans/2026-12-25-win-configs-keeps-only-configs.md.

Then, the same night: "i agree with your proposal. third party tool are a big risk to uprade to
latest. win configs should become private and hold my dotfiles/configs/etc, unless we think our own
backup system should have that. i somehow would like to be able to rebuild my entire os setup from
git. this way we don't need a split and config files don't end up in a vault."

- win-configs is private since 2026-12-29 (done from the head office). So the setup log stays there
  and moves to no vault.
- The split: git holds everything written or chosen (dotfiles, settings, package lists, versions),
  and a rebuild reads it all from git. The backup system holds what is produced (app data, saves,
  vaults, session history) and secrets stay in the credential store. A rebuild is git first, then
  the restore.

## Progress

2026-12-29, branch `worktree-setup-versions`. Worker session; "power-user-linux-setup" merges,
"plans" ordered it.

-
  1. [x] Versions from config: `[packages.<name>] version = "<version>"|"latest"` in overrides.toml.
         Design: `tasks/versions.py` holds the reading, the record and the status; each installer
         asks it. `repo-tasks` and `herdr-tsukimori` become `[packages.*]` sections so their pins
         sit beside the rest.
-
  2. [x] Install record and `inv versions.status`.
-
  3. [ ] The move out of win-configs (plans/2026-12-25-win-configs-keeps-only-configs.md).

### The move out of win-configs, 2026-12-29

Done in this repo, each in its own commit:

- repo-tasks with `inv` on Windows is `[packages.repo-tasks]`. Tried with `UV_TOOL_DIR` and
  `UV_TOOL_BIN_DIR` in a scratch folder: `inv.exe` and `invoke.exe` appeared, from `@main` (0.20.0).
- `scripts/set-refresh.py` is `inv windows.set-refresh-rate`. Listing was run on the PC; switching
  was not.
- The optional apps are `[packages.oh-my-posh]`, `[packages.ludusavi]` and
  `[packages.smartmontools]`, off by default.

Sent to the session "plans", since this session edits neither repo (not confirmed done):

- win-configs: hold `overrides.toml` (those three on, telegraf on, `repo-tasks` and
  `herdr-tsukimori` at `latest`); remove `scripts/set-refresh.py` and the README lines this repo now
  does. Removing an install command waits for a release, since a new PC installs from `stable`.
- agent-skills: take `skills/drive-salvage` with its test, and `scripts/stage-hunks.py` and
  `claude-session-extract.py` unless something newer does their job.

Not moved: the README's blocks that write configs (the PowerShell profile, `ssh/config`, Git
defaults and no-login, Claude Code's settings). See the question on where configs are read from.

The suite in WSL: 1378 passed, 2 failed, both in `tests/unit/test_vm.py`, which this work does not
touch; they are skipped by platform since.

### Left unproven or out of scope, 2026-12-29

- Never run for real: an override on a Scoop, apt, archive or Linux install; an install of the three
  optional packages; `inv windows.set-refresh-rate --hz`.
- No override for: apt packages, vendors' installer scripts, the upstream Herdr mods' commits
  (reviewed third-party pins), and the skills APM installs, `agent-skills` among them, which
  `inv ai.update-skills` moves. `nexus-brain` is not in setup.toml at all.
- The user's own overrides.toml on the PC has no `version` entry yet, so nothing there is at
  `latest`. It is outside this session's folders; win-configs is to hold it.
- Handed to "power-user-linux-setup" to merge. No release: the PC follows `develop` after the merge,
  but a new machine installs from `stable`, so it gets none of this until a release, which waits for
  the user's word.

### What the private Windows configs repo's READMEs do, against this repo, 2026-12-30

Read from the code: `tasks/setup.py`'s `WINDOWS_PHASE`, `setup.toml`, `install.py` and the tasks
they call. **Covered** means `inv setup` on Windows does it, **by hand** that a task or a person
does it, **missing** that nothing here does. Branch `worktree-win-move`.

| **README step**                                  | **State**               | **Where, or what is missing**                                                                            |
| ------------------------------------------------ | ----------------------- | -------------------------------------------------------------------------------------------------------- |
| **Execution policy, Scoop, git, pwsh**           | covered                 | `scoop.install-packages`, `[packages.git]`, `[packages.pwsh]`                                            |
| **git's `usr\bin` and `bin` on the user PATH**   | missing, built here     | nothing declared them, though the deployed Windows instructions rely on those tools                      |
| **`.local\bin` on the user PATH**                | covered                 | `windows_path` of `[packages.claude-code]`                                                               |
| **Nerd fonts, held**                             | covered                 | `[packages.nerd-font]`, `[packages.nerd-font-mono]`                                                      |
| **Oh My Posh, Ludusavi, smartmontools**          | covered, off by default | a machine turns them on in overrides.toml                                                                |
| **fnm, Node LTS, its PATH**                      | covered                 | `node.install`, `windows_path` of `[packages.node]`                                                      |
| **PowerShell profile, and 5.1 loading it**       | missing                 | open question below                                                                                      |
| **WezTerm and its config**                       | covered                 | `[packages.wezterm]`, an own file by `overrides.absorb`                                                  |
| **WezTerm's context menu (`reg import`)**        | missing                 | open question below                                                                                      |
| **`ssh-agent` service (admin), key, ssh config** | differs                 | `identity.init`, `ssh.create-keys`, `ssh.configure`, by hand; open question below                        |
| **GitHub CLI**                                   | covered                 | `[packages.gh]`                                                                                          |
| **`gh auth login`, key upload**                  | by hand, missing        | no task uploads the key; with the SSH question below                                                     |
| **Git identity**                                 | by hand                 | `identity.init` then `git.configure`; it asks instead of reading `gh api user`                           |
| **`core.sshCommand`**                            | missing                 | only needed with the Windows ssh-agent; with the SSH question                                            |
| **uv**                                           | covered                 | `[packages.uv]`                                                                                          |
| **uv Pythons 3.11–3.14, default `python`**       | missing                 | open question below                                                                                      |
| **`PYTHONUTF8`**                                 | covered                 | `windows.configure-python-utf8`                                                                          |
| **repo-tasks with `inv`**                        | covered                 | `[packages.repo-tasks]`                                                                                  |
| **fd, jq, ripgrep, go, Claude Code**             | covered                 | their sections                                                                                           |
| **curl from Scoop**                              | not needed              | Windows ships `curl.exe`, and System32 comes before any user PATH entry                                  |
| **Docker CLIs, kubectl, helm, kind, Tilt**       | covered                 | their sections                                                                                           |
| **WSL itself, the distro**                       | by hand                 | `wsl --install` needs admin; `wsl-distro.install`                                                        |
| **`DOCKER_HOST`, profile `docker` functions**    | superseded              | `docker.connect-windows`, by hand                                                                        |
| **Herdr app**                                    | covered                 | `[packages.herdr-app]`                                                                                   |
| **Herdr mods, Estro layout**                     | by hand                 | `herdr.install-mods`, `herdr-app do`                                                                     |
| **`core.autocrlf`**                              | covered                 | `git.apply-settings`                                                                                     |
| **`pushInsteadOf`, `gh`'s `git_protocol`**       | missing, built here     | off by default                                                                                           |
| **Global gitignore**                             | missing, built here     |                                                                                                          |
| **Git never asks for a login**                   | missing, built here     | off by default; Linux's side is `plans/2026-12-26-git-never-asks-for-a-login.md`                         |
| **`scoop update *`**                             | covered                 | `inv upgrade`                                                                                            |
| **Claude Code `settings.json`, status line**     | missing                 | `inv setup` writes none on Windows; `ai.install-skills` writes only the shared ones. Open question below |
| **`parallel-agents-taudelta` config**            | missing, built here     | seeded on Linux only until now                                                                           |
| **Global instructions, skills**                  | covered                 | `deploy.all`, `ai.install-skills`                                                                        |
| **`PLANS_HOME`**                                 | missing, built here     |                                                                                                          |
| **Obsidian, Syncthing**                          | covered                 | Syncthing Tray, from `docs/obsidian-syncthing.md`, has no section                                        |

### Built on `worktree-win-move`, 2026-12-30

- [x] The table above, its "missing, built here" rows: `windows_path` on `[packages.git]`, the
      global gitignore and the parallel-agents config seeded on Windows, `PLANS_HOME` through a new
      `windows_env` field (`windows.configure-environment`, in `WINDOWS_PHASE`), and the opt-in
      `[packages.git-push-ssh]` and `[packages.git-no-login]`.
- [x] `windows.collect-hardware-logs` and `windows.schedule-hardware-logs`, from the private repo's
      `scripts/hardware-logs.py` and its test.
- [ ] The switch of the scheduled task, below.

Not tried on a real machine: registering the scheduled task and a run from it, setting a variable,
turning either git package on, and a fresh Windows install with any of this.

### The switch of the daily hardware-logs task

2026-12-30: step 1 is done. Merged as #26, `spowse` installed on this PC, the task re-registered and
run once (result 0), and the private repo's counter session told. Next: the second PC.

Both PCs run a task named `hardware-logs` (daily 12:00, `conhost --headless uv run --no-project` of
a script, registered 2026-12-30). `schedule-hardware-logs` replaces it under the same name, so there
is never a second one or a gap. Agreed with the private repo's counter session: it keeps the script
and its test until told that both PCs are switched.

1. After the merge: pull the main checkout on this PC and run
   `spowse windows.schedule-hardware-logs`. It needs `spowse` as a uv tool, which this PC did not
   have on 2026-12-30 (`inv python.install-tools`).
2. Second PC: `spowse self.update`, then the same command. Its `spowse` probably follows `stable`,
   so this waits for a release.
3. There, delete the copy of the script under `~/.local/share/hardware-logs/` (not the logs).
4. Tell that session; it then removes the script and the test.

LibreHardwareMonitor itself has no section here, and file logging was off in both monitors on
2026-12-30.

### What a release has to carry, and what the private repo can then drop

All of this branch, and the earlier `inv overrides.absorb --source`. A new PC installs from
`stable`, so no install step leaves the private repo's READMEs before that release. Then:

- **`README.md`, Prerequisites** — the PATH block
- **`README.md`, "Git defaults"** — the gitignore copy and `git/ignore`; `pushInsteadOf` and
  `gh config set git_protocol` once its overrides.toml has `git-push-ssh` on
- **`README.md`, "Git never opens a login window"** — the block and `git/no-login.gitconfig`, once
  its overrides.toml has `git-no-login` on
- **`claude/README.md`** — the parallel-agents copy and its file, and the `PLANS_HOME` line
- **`README.md`, list of files** — `hardware-logs.py`, after the switch above

### Answers to the two questions this plan opened

- **A person's own configs:** `inv overrides.absorb --source <checkout>`, or `--overrides-from` on
  `inv setup` and `install.py`, settles it for every file `setup.toml` seeds through `config_files`:
  the person's copy under `home/` wins over the shipped one. No manifest is needed for those. It
  does not reach a file nothing here seeds: the PowerShell profile, Claude Code's `settings.json`
  and status line.
- **Pinning third-party tools:** `setup.lock` settles it for a fresh install, which takes the locked
  version, and `inv upgrade --apply` is what moves it. Not covered: apt packages, vendors' installer
  scripts (Claude Code, Codex), skills; a Scoop version that is gone falls back to the current one
  with a message; and `scoop update *` by hand still moves an installed app.

## Open questions

[NEEDS CLARIFICATION: how is the PowerShell profile deployed, with 5.1 loading it? Recommended:
packages contribute profile snippets, as they do zshrc ones, and a person's own part comes by
`overrides.absorb`. Which lines of today's profile ship to everybody is taste.]

[NEEDS CLARIFICATION: should Windows setup install uv's Pythons 3.11 to 3.14 and set a default
`python`? Setup uses python.org's signed Python on purpose, and a managed PC may refuse uv's.
Recommended: an opt-in package.]

[NEEDS CLARIFICATION: should this repo seed Claude Code's `settings.json` and status line on
Windows, as the person's own files, or do they stay a by-hand copy from the private repo?]

[NEEDS CLARIFICATION: which SSH design on Windows: the Windows `ssh-agent` service with
`core.sshCommand` (what the user's PCs do), or `identity.init` + `ssh.configure` with the passphrase
in Credential Manager (what this repo has)? Uploading the key to GitHub goes with it.]

[NEEDS CLARIFICATION: is WezTerm's "Open here" context menu (`reg import`) wanted on every PC?]

## Recommended direction

1. Versions first. A version named in `~/.config/power-user-linux-setup/overrides.toml` wins over
   the one this repo ships, for every package and tool installed at a version, our own tools
   included (the herdr-tsukimori tag now sits in tasks/herdr.py). A value may be a version or
   `latest`. The shipped versions stay the default for anybody else; this user's config opts our own
   tools into `latest`. An install records what it got, and a status command shows it beside what
   the config asks for.
2. Then the move out of win-configs, one piece at a time: added in the new home, installed and
   tried, then removed. Its Windows side includes installing the repo-tasks tool with its `inv`
   executable, which nothing does today. A change in win-configs or agent-skills goes to the session
   that drives this one.
