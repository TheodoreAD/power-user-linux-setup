---
status: in-progress
updated: 2026-12-28
---

# APM as the driver for skills, MCP servers, hooks and plugins

## Context

The user, 2026-12-20:

> we need a plan to see if we could replace npx skills with apm and what the effect of that is, at
> work npx skills is disallowed because of the marketplace aspects. not sure how apm works. i made
> apm work at work, but i only need something that handles the skill lifecycle, and not necessarily
> the marketplace part, i'm sure we can publish skills to marketplaces if we need to separately from
> the local machine skill installation/uninstallation/update etc.

The user, 2026-12-28:

> do a serious trial for making apm the driver. i like the idea of installing mcps and other things
> too. i'd like to know how it installs mcps, and if it has anything to do with uv for python

> also, gettings hooks in would be very nice, we have some hooks for claude, and plugins help with
> lsp servers

> i'd like my skills to be on a marketplace, but if that marketplaces arbitrarily blocks me i'd
> rather not use it

> i don't care how hard it is to change our setup

"apm" is [microsoft/apm](https://github.com/microsoft/apm), version 1.0.2.

## Status

The user decided to migrate, skills first (desk card 30, 2026-12-28). **Stage 1 is built**:
`tasks/apm_skills.py`, `[packages.apm]`, `inv ai.install-skills`. **Next: stage 2 on the Windows
PC** once stage 1 is merged, then stage 3.

Run on throwaway homes, Windows and WSL Ubuntu 24.04: takeover from the `skills` CLI, a hand edit
kept and named, `--replace-edited`, update, the way back and forward again, and the old installs put
back after a refused and after an unreachable install. Not run: a whole `inv setup`.

What building it showed, beyond the trial:

- The `skills` CLI keeps its lock in `$XDG_STATE_HOME/skills/` when that variable is set.
- APM refuses a skill whose folder it did not make. PULSE puts back any old copy APM did not
  install, because a run with a refused skill was seen to exit 0.
- One critical hidden character blocks the whole install. That scan is the only check a skill from
  anybody gets; `--force` would override it, so nothing passes it.
- Hashes in the lock are of the installed bytes, so PULSE finds a hand edit itself.
- Windows refuses to rename a folder a running program sits in (the PC: a server started from
  `plan-conveyor/scripts`), and `shutil.move` then deletes half of it. The takeover moves such a
  folder's files one by one; APM installs into the empty folder.

## The switch of the Windows PC, next

The job: the head office (session "plans", `sessions.py driver` for the address) ordered stage 1,
the throwaway-home tests (done), then this switch, then
`crowley.py say 30 --state done --path ~/plans`, a report under 150 words and a LEFT list. Don't
push: develop's push waits on the user's word.

1. Hand `worktree-apm-move` to the counter "power-user-linux-setup" to merge into local develop, so
   the main checkout's tasks don't run the `skills` CLI over APM's copies. Ask it to redeploy
   `agents-md` after the merge (a fragment changed).
2. Copy `~/.agents/skills`, `~/.claude/skills` entries and `~/.agents/.skill-lock.json` to
   `~/.local/state/power-user-linux-setup/skills-backup/pre-apm/`.
3. From this worktree, `inv python.install-tools --name apm` (never without `--name` here: it would
   repoint `spowse` at the worktree).
4. Tell the head office, then `inv ai.install-skills --skills-only -y`.
5. A fresh `claude` session must list every skill: the 22 of `agent-skills` and `nexus-brain`, which
   stays with the `skills` CLI. The PC had 15 of the 22, so 7 are new there. If it fails, restore
   from the backup and report.

Test scripts from building stage 1 are in the session's scratchpad (`lab/run.py`, `lab/wsl.sh`) and
may go: the unit tests in `tests/unit/test_apm_skills.py` cover what they showed.

## Verdict

**It passes, and the recommendation is to migrate, in stages.** One `~/.apm/apm.yml` installed our
22 skills, a hook, our own `basedpyright-lsp` plugin and a Python MCP server together, on Windows
and on Ubuntu 24.04 in WSL. Emptying the manifest removed all of it and left the settings, the hook
and the MCP server that were there before.

PULSE stays the owner of the manifest, because APM has no condition for an OS or a tag. Four traps
need handling, all listed below: registry servers are not pinned, a run with nobody at the keyboard
can hang on Windows, one hand-edited file stops a whole update, and a secret can land in Codex's
config.

## What was run

APM 1.0.2 in temporary homes, on Windows 11 and Ubuntu 24.04 (WSL), against local fixture
repositories over HTTPS and against our two public repositories. Unless a line says otherwise, both
systems gave the same result. "Read" means from the source at tag v1.0.2, not run.

### MCP servers, and uv

- **APM does not install or run a server. It writes the start command into each agent's config**,
  and the agent runs it. It started no `uv` process of its own.
- **For a Python server that command is `uvx`.** A registry entry of type `pypi` becomes
  `uvx <package>`; npm becomes `npx -y`, and an image becomes `docker` (the last two read). So uv
  has to be installed already, and uvx fetches the package when the server first starts.
- **Declared by hand, any command is written exactly as given.** This is the shape for our own
  servers, and Claude Code reported it `Connected` on both systems:

  ```yaml
  dependencies:
    mcp:
      - name: demo
        registry: false
        transport: stdio
        command: uvx
        args: [--from, "demo-polite-mcp==0.1.0", demo-polite-mcp]
  ```

  The run used a `git+file://` source in place of `==0.1.0`, since our servers are not on PyPI.
- **Registry servers are not pinned.** The config says `uvx clevertech-mcp-server` with no version.
  `--mcp-version 0.3.2` is recorded in the manifest and then ignored, with the warning "not yet
  applied at install time". So pin by declaring the command by hand.
- **A registry entry that has both a package and a remote was installed as the remote URL.**
- **Files written at user scope:** `~/.claude.json`, `~/.codex/config.toml` (comments kept),
  `~/.copilot/mcp-config.json`, `~/.gemini/settings.json`. Other entries were kept.
- **A changed manifest entry updates every agent. A hand-edited entry is never overwritten:** the
  install exits 1 and names it, and `--force` does not help. Taking a server out of the manifest
  removes it everywhere, except where it was hand-edited.
- **Registries:** GitHub's (`api.mcp.github.com`) by default, or `--registry` for the official one.

### Secrets

- `${NAME}` in the manifest stayed a reference in all four configs, with the variable set.
- **A registry server with its variable set had the real value written into
  `~/.codex/config.toml`.** Claude Code, Copilot and Gemini got a reference.
- Our own servers read `keyring` when they are called, so their entry needs no `env` at all.

### Skills

- **Update:** `apm install -g` never moves a version. `apm update -g --yes` brought in the new
  commit, added the new skill and removed the deleted one. `apm outdated -g` and `--dry-run` show it
  first.
- **A locally edited file:** `install` keeps it with a warning. **`update` then fails, exit 1, and
  rolls back every skill.** `apm install -g --force` puts our version back; a file somebody added is
  kept.
- **`--skill`** adds to an earlier selection. After a whole-repo install it narrows to that one
  skill and removes the others without asking.
- **Pins:** a commit, a tag or a range (`#^0.1.0` ignored an untagged commit and took `v0.1.1`). The
  lock file reproduced the same files in a second home with `--frozen`.
- **Roll back:** copying `~/.apm/previous/*` to `~/.apm/` and running `apm install -g` restored the
  previous version.
- **Author's loop:** a local folder can be a source, and uncommitted edits install.
- **No third-party rating blocks an install.** The local scan for hidden characters gives our skills
  one warning.

### Hooks

- Merged into `~/.claude/settings.json` next to existing hooks, and removed cleanly. Claude Code ran
  them at `SessionStart`. `CwdChanged` was written, and its command works, but the event itself was
  not triggered.
- **Windows: quote the script path** (`python3 "${CLAUDE_PLUGIN_ROOT}/…"`). The unquoted form did
  not run in Claude Code or in Git Bash ([#7689](https://github.com/microsoft/apm/issues/7689)
  confirmed); the quoted form ran in both and in PowerShell.
  [#7699](https://github.com/microsoft/apm/issues/7699) (a home folder with a space) was not tried.
- A one-line command with no script needs no care.

### Plugins and LSP servers

- **Our `basedpyright-lsp` installs from this repo as it is**, by its path
  (`TheodoreAD/power-user-linux-setup/config/claude-plugins/basedpyright-lsp`). APM copies it to
  `~/.agents/plugins/` and turns it on in `settings.json`.
- A test plugin's hook ran and its MCP server was listed by Claude Code, also in `claude -p`, where
  APM's own warning says plugins are reported not to load.
- `claude plugin list` does not show such a plugin, though it is loaded.
- **An LSP server can also be declared without a plugin**, under `dependencies.lsp`. Claude Code
  listed it as loaded.
- It is a copy: an edit in the checkout needs another `apm install -g`. Today the plugin is loaded
  in place.

### Agents and instructions

- Agents were written for Claude Code, Codex and Copilot. Gemini refused one that names a Claude
  model.
- Instructions go to `~/.claude/rules/`, and `apm compile -g` writes `~/.codex/AGENTS.md` and
  `~/.gemini/GEMINI.md`. It left a hand-written `~/.claude/CLAUDE.md` alone.

### Network

- Seen: `github.com` and `api.github.com` for packages, the MCP registry when one is used, nothing
  else. Watched with a logging proxy and a hook on Python's sockets; a program that ignores both
  would not show.
- **No telemetry**, seen or in the source.
- **The version check** asks `api.github.com` before the first command of the day. There is no
  usable switch: `PROXY_REGISTRY_ONLY=1` stops it and also blocks every git install, and
  `APM_E2E_TESTS=1` is for tests. A fresh `last_version_check` file stops it (`~/.cache/apm/`, on
  Windows `~/AppData/Local/apm/cache/`), so a task can touch that file first.
- When an anonymous request to GitHub fails, APM asks `gh auth token` for the user's token. On
  Windows that reached the real login from a temporary home.

### Installing APM itself

`uv tool install apm-cli==1.0.2` works on both: our existing `uv-tool` method. It brings 62 packages
on Linux and 63 on Windows, about 90 MB there. A run with nothing to do took 8 to 17 seconds on
Windows for the real manifest and under 2 in WSL.

## What fails or bites

1. **Windows can hang forever.** Installing a registry server whose variable was not set waited for
   input although stdin was closed; it was stopped by hand. Python on Windows calls the null device
   a terminal, and that is all APM checks. `CI=1` avoided it. `APM_NON_INTERACTIVE=1` did too,
   without CI's other effects.
2. **Registry servers are not pinned**, and Codex can get a secret in plain text.
3. **One edited file stops the whole update**, and one edited MCP entry stops the install.
4. **It does not take over from the `skills` CLI.** Windows refuses. **Linux exits 0 and owns
   nothing:** the links stay, and a later uninstall removes nothing. The old install has to be
   removed first.
5. **No condition for an OS** in the manifest.
6. **Young and moving:** 1.0.0 came out 2026-12-18, and one person wrote most of it.

## Design

### Who owns what

- **`setup.toml` stays the one source.** An enabled package may carry `apm` (a package reference,
  with an optional list of skills), `mcp` and `lsp` entries. Tags and `platforms` work as they do
  for everything else.
- **PULSE writes `~/.apm/apm.yml` from them**, through `tasks/deploy.py`, so a hand edit shows as a
  diff before it is replaced. APM owns the lock file and everything it installs.
- **`[packages.apm]`** installs the tool: `method = "uv-tool"`, both platforms, one exact version.

### What it replaces

- `skills` and `method = "skill"`: `_install_skill`, `_skills_command` and the rest of the `skills`
  CLI code in `tasks/ai.py`, and the CLI among the npm globals
- `claude_plugins`: `_apply_declared_plugins`
- `claude_hooks`: `_apply_declared_hooks`. `config/claude-direnv-hook.zsh` becomes a small package
  folder with a hooks file.

### What stays in PULSE

- **`~/.agents/AGENTS.md` and its copies.** It is assembled from fragments per platform and split
  for Antigravity's size limit, and APM does neither.
- Permissions, status line, default mode and the other keys of `settings.json`: APM has no place for
  them.

### How it runs

- `inv ai.install-skills` writes the manifest and runs `apm install -g`; `inv ai.update-skills` runs
  `apm update -g --yes`. Both set `APM_NON_INTERACTIVE=1` and touch `last_version_check` first.
- When an update stops on an edited file, show the file and ask before `--force`.
- MCP servers are declared by hand and pinned. A registry name is refused by the task.

### Stages, each usable alone

1. **Skills, in WSL**: add `[packages.apm]`, the manifest writer and the takeover step, and run the
   whole setup in the disposable distro.
2. **Skills, on the real machines.** The takeover removes only what `~/.agents/.skill-lock.json`
   lists, after showing it. The Windows PC has 15 of our 22 skills and one from another source, so
   its list is read from the machine first.
3. **The plugin and the direnv hook.** Remove `basedpyright-lsp@power-user-linux-setup` first, or it
   loads twice.
4. **MCP servers**, starting with one of our own.
5. **The words**: `config/agents-md/agent-knowledge.md`, `tasks/home.py`, `docs/`, and by plans
   filed for them `agent-skills`, `repo-tasks` and `scaffoldapy`. `agent-skills` needs no change to
   its layout, and stays installable with the `skills` CLI or `gh skill` for everybody else.

### Getting back

1. Take everything out of `~/.apm/apm.yml` and run `apm install -g`. This removed all 46 paths, the
   MCP server and the plugin, and kept what was not APM's (run on both systems).
2. `git revert` the stage, then `inv ai.install-skills`. The `skills` CLI installed all 22 again
   after APM's uninstall (run in WSL).
3. `uv tool uninstall apm-cli`, and delete `~/.apm` and `~/.apm-local`.

### A marketplace

Not needed to install, and nobody can block one here: with APM or Claude Code it is a
`marketplace.json` in our own repository. It can be added to `agent-skills` at any time.

## Not verified

- The LSP server answering in a session, and hooks and plugins in a session that is logged in: a
  temporary home has no login.
- The `skills` CLI itself on Windows: Node was not on the path, so its junctions were made by hand.
- Codex, Copilot and Gemini reading what was written for them.

## Attachments

The trial's scripts, to run again when APM's version moves or stage 1 is built. Put them in
`<empty dir>/kit/`, the last one as `kit/audit/sitecustomize.py`. Then make the certificate the
local git server uses, install APM, and name the scenarios:

```shell
openssl req -x509 -newkey rsa:2048 -nodes -days 30 -keyout kit/key.pem -out kit/cert.pem \
  -subj "/CN=lab.localhost" -addext "subjectAltName=DNS:lab.localhost"
python3 kit/lab.py t0 -- uv tool install apm-cli==1.0.2
python3 kit/trial.py whole update edited pin hooks plugin
```

On Windows, `bin/gh.cmd` with `@exit /b 1` (`bin/gh` with `exit 1` on Linux) keeps the user's GitHub
login out of it. Leave out the scenario `registry` there: it is the one that hangs.

- `lab.py` — local only, 4 KB, sha256
  47d77d70b241fae6665a5bccc0b837b2f073b87b0a59832c4dca10b52db06026, attached 2026-12-28, in
  ~/plans/_attachments/github.com/TheodoreAD/power-user-linux-setup/2026-12-20-replace-npx-skills-with-apm
- `trial.py` — local only, 19 KB, sha256
  76fa57c184de4f6b3e80125812906415b946e61686e4cd70edf394907b226b51, attached 2026-12-28, in
  ~/plans/_attachments/github.com/TheodoreAD/power-user-linux-setup/2026-12-20-replace-npx-skills-with-apm
- `fixtures.py` — local only, 5 KB, sha256
  5a572e37d642a6dbd3ed58ec3201aad929f6ec1286d7d2c76227ed9e7c83ab4b, attached 2026-12-28, in
  ~/plans/_attachments/github.com/TheodoreAD/power-user-linux-setup/2026-12-20-replace-npx-skills-with-apm
- `gitserve.py` — local only, 2 KB, sha256
  693428307cee639de034e662c34a0de5e9e041fff6a535ed447fccdb03a90b55, attached 2026-12-28, in
  ~/plans/_attachments/github.com/TheodoreAD/power-user-linux-setup/2026-12-20-replace-npx-skills-with-apm
- `audit-sitecustomize.py` — local only, 650 B, sha256
  a2795510049750552efef2b751250acaa7ef700a12c2f63ab8d405be331a9b34, attached 2026-12-28, in
  ~/plans/_attachments/github.com/TheodoreAD/power-user-linux-setup/2026-12-20-replace-npx-skills-with-apm
