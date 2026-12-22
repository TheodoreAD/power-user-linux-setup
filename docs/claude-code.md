# Claude Code environment

What this repo does specifically to make [Claude Code](https://claude.ai/code) (the CLI agent) work
smoothly on this machine — as opposed to `docs/ai.md`, which covers AI tools generally (install,
model choice, other agents).

## The core problem: no TTY

Claude Code's Bash tool runs commands non-interactively — there's no controlling terminal, so
anything that tries to prompt interactively (a `sudo` password, an SSH key passphrase) just fails
outright instead of waiting for input. Two independent instances of this are solved the same way:

## askpass-zenity — GUI dialog instead of a TTY prompt

`[packages.askpass-zenity]` in `setup.toml` writes `~/.local/bin/askpass-zenity`, a script that pops
a Zenity GUI password dialog and prints whatever was entered to stdout — the standard `*_ASKPASS`
program contract. It's wired up for two separate purposes:

```shell
export SUDO_ASKPASS="${HOME}/.local/bin/askpass-zenity"
export SSH_ASKPASS="${HOME}/.local/bin/askpass-zenity"
export SSH_ASKPASS_REQUIRE="prefer"
```

**sudo** — use `sudo -A` (not plain `sudo`) for every sudo call from Claude Code. `-A` tells sudo to
use `$SUDO_ASKPASS` instead of prompting on a TTY that doesn't exist. Plain `sudo` fails with
`sudo: a terminal is required`.

**git over SSH** — `SSH_ASKPASS` + `SSH_ASKPASS_REQUIRE=prefer` fixes a related but separate
failure: this machine's SSH keys are passphrase-protected, so a key that is not already in an agent
needs a passphrase, and with no TTY that fails as `Permission denied (publickey)` —
indistinguishable from an actual auth problem. `SSH_ASKPASS` makes `ssh` pop the same Zenity dialog
instead of failing. **No HTTPS/token workaround is needed — just run `git fetch`/`git push`
normally.**

That covers a locked key. It does **not** cover the other cause of the identical error, which is
more likely in an agent session: being pointed at the wrong agent. A desktop session runs two, and a
shell inherits its `SSH_AUTH_SOCK` from a snapshot taken once at session start — which survives a
reboot that emptied the agent it names. `inv ssh.check` distinguishes the two in one command; see
[ssh.md](ssh.md#which-agent-a-shell-talks-to). Reaching for `ssh-add` on a publickey error, without
checking which agent is in play, prompts for a passphrase that may not be needed at all.

`SSH_ASKPASS_REQUIRE=prefer`, deliberately not `force`: `force` would hijack passphrase prompts in a
normal interactive terminal too (popping a GUI dialog even when you're sitting at a real shell that
could just prompt you inline) — a regression to the normal workflow. `prefer` only engages the GUI
dialog when there's no usable TTY, which is exactly the Bash-tool case; an interactive terminal
session is unaffected.

The dialog blocks on user input — if nobody's at the machine to enter the passphrase, the git
command times out rather than hanging forever.

The askpass script itself shows the caller's actual prompt (`$1` — sudo passes something like
`[sudo] password for user:`, ssh passes `Enter passphrase for key '...':`) instead of a hardcoded
string, so the dialog text is accurate regardless of which one triggered it.

## direnv auto-activation in the Bash tool — `[packages.claude-direnv-hook]`

A second consequence of the Bash tool's execution model (see "The core problem: no TTY" above),
separate from the askpass issue: direnv (`[packages.direnv]`, e.g. a project's `.envrc` activating
its Python `.venv`) doesn't auto-activate for Claude Code's Bash tool the way it does in a real
terminal, even after `direnv allow`. Two things stack:

1. Each Bash tool call runs as `zsh -c 'source <captured-shell-snapshot> && ... && eval "<cmd>"'`.
   direnv's normal hook (`eval "$(direnv hook zsh)"` in `~/.zshrc`, from `[packages.direnv]`) fires
   on `precmd` — a real interactive prompt cycle — which never happens in this non-interactive,
   one-shot `zsh -c`. Writing the export to `~/.zshenv` instead doesn't help either: `.zshenv` _is_
   sourced unconditionally, but the snapshot sourced right after it carries its own hardcoded
   `export PATH=...` (captured from whatever shell state existed when the snapshot was taken), which
   clobbers it before the real command runs.
2. Separately, this environment can carry stale `DIRENV_DIR`/`DIRENV_WATCHES` inherited from before
   `direnv allow` was ever run (e.g. baked into a GUI app's launch environment), which makes
   `direnv export` silently no-op even when invoked correctly — `unset`ting those first forces a
   correct recompute.

What does reach a Bash call is `CLAUDE_ENV_FILE`. Claude Code hands each `SessionStart` and
`CwdChanged` hook a file path in that variable, keeps one file per event
(`~/.claude/session-env/<session>/sessionstart-hook-0.sh`, `cwdchanged-hook-0.sh`), and sources all
of them before every Bash command, **after** the snapshot. So a hook that writes the environment
there wins over the snapshot's `PATH`, where an export in `~/.zshenv` loses to it.

`[packages.claude-direnv-hook]` deploys `config/claude-direnv-hook.zsh` to
`~/.claude/direnv-hook.sh` and declares it for both events with the `claude_hooks` field, which
`inv ai.install-skills` merges into user-level `~/.claude/settings.json`:

```json
{
  "hooks": {
    "SessionStart": [
      { "hooks": [{ "type": "command", "command": "zsh ~/.claude/direnv-hook.sh" }] }
    ],
    "CwdChanged": [{ "hooks": [{ "type": "command", "command": "zsh ~/.claude/direnv-hook.sh" }] }]
  }
}
```

Each run writes the **whole** environment, not `direnv export`'s diff: it unsets the venv and direnv
variables, writes a `PATH` with any `*/.venv/bin` entry inherited from the launch shell removed,
then appends `direnv export zsh` for the current directory. A diff would not be enough, because
every event's file is sourced: from a directory with no `.envrc` the diff is empty and the
session-start repo's venv would stay in force. Resetting first makes the most recent file decide.

**Measured 2026-11-25** in a throwaway WSL distro
(`inv wsl-distro.install --name pulse-test
--no-set-default`), Claude Code 2.1.332, direnv 2.32.1.
Headless sessions started in repo `a`, then the Bash tool probed `a`, `cd`'d to repo `b`, probed,
`cd`'d to a directory with no `.envrc`, probed. "Clean" launches from a shell where direnv never ran
(an IDE or GUI start); "stale" launches from a shell still carrying `b`'s environment.

| **mechanism**                           | **clean: a / b / plain**           | **stale: a / b / plain**               |
| --------------------------------------- | ---------------------------------- | -------------------------------------- |
| **none**                                | nothing / nothing / —              | b / b / b (the frozen venv everywhere) |
| **`~/.zshenv` direnv line (removed)**   | VIRTUAL_ENV right, python **none** | VIRTUAL_ENV a, python **b**            |
| **repo-tasks' per-repo hook (retired)** | a / b / none ✓                     | a / b / **b's VIRTUAL_ENV and python** |
| **`[packages.claude-direnv-hook]`**     | a / b / none ✓                     | a / b / none ✓                         |

The `~/.zshenv` line is the worst of them because it looks right: `VIRTUAL_ENV` names the current
repo while `python` resolves somewhere else. It was in `[packages.claude-code]`'s snippet from
2026-09-18 until this replaced it, and the measurement that justified it was taken with the per-repo
hook still active. The per-repo hook, `inv agents.wire-claude-hook` from repo-tasks, wrote
`.claude/settings.json` into each repo with an absolute `CLAUDE_ENV_FILE` path, which published the
home directory in committed files and missed the stale case above.

What it covers and what it doesn't:

- **Every repo with an allowed `.envrc`**, with no per-repo step. A fresh clone still needs
  `direnv allow` (part of `inv dev-env.setup`); until then the directory gets no venv, silently.
- **A `cd` that Claude Code tracks**, i.e. one that sticks between calls. A `cd` out of the project
  is reset unless that directory was added (`--add-dir`, `additionalDirectories`).
- **Not `cd <other repo> && <command>` in one call**: the environment is the one written before the
  call, for the directory it started in. Use the tool's own directory option, or the other repo's
  `.venv/bin` by absolute path, as `~/.agents/AGENTS.md` says.
- **Not Windows.** The PowerShell tool reads only plain assignments from `CLAUDE_ENV_FILE` and drops
  any value containing `/` or `\`, so it cannot carry `PATH`. Windows uses `[packages.venv-shims]`
  instead, below.

## Project venvs on native Windows — `[packages.venv-shims]`

The PowerShell tool starts every call with `-NoProfile`, ignores `CLAUDE_CODE_SHELL_PREFIX`, and
cannot receive `PATH` through `CLAUDE_ENV_FILE`. A `PreToolUse` hook can rewrite the command, and
the rewrite is applied, but permission rules are then matched against the rewritten text, and a
`PATH` assignment made an allowed `uv run invoke` call come back denied. So Windows uses shims:
`python.ps1`, `pytest.ps1`, `inv.ps1` and `invoke.ps1`, copies of `config/venv-shim.ps1`, in
`~/.local/share/venv-shims`, first on the user PATH.

Each shim walks up from the current directory to the first `.venv\Scripts\<command>.exe`, sets
`VIRTUAL_ENV`, puts that `Scripts` first on `PATH` for the rest of the call, and runs it. With no
`.venv` it runs the next copy on `PATH`, skipping any venv's `Scripts` inherited from the launch
environment. The command text never changes, so permission rules see exactly what was typed, and the
same shims serve any PowerShell, not just Claude Code's.

```powershell
uv run invoke deploy.all --name venv-shims     # writes the four shims
uv run invoke windows.configure-path           # puts their folder first on the user PATH
uv run invoke windows.check-path               # read-only
```

Restart terminals and Claude Code afterwards: a running program keeps the PATH it started with.
Measured 2026-11-26 from a fresh registry PATH: PULSE and repo-tasks each got their own `pytest`
(9.2.0 and 9.1.1) and `inv`; a directory with no `.venv` got uv's interpreter and the user-wide
`inv`, and `pytest` said it was not found. Limits: only PowerShell resolves `.ps1` from PATH, so
`cmd.exe` and programs that spawn `python` directly bypass the shims, and a venv activated in the
launching shell comes earlier on PATH than the shims and wins.

Hooks are read when a session starts, so an existing session needs a restart to pick them up.

## Python code intelligence — `[packages.basedpyright-lsp]`

Claude Code takes language servers from plugins, and with one enabled it gets two things: the
server's diagnostics handed back after every edit of a file the server covers, and an `LSP` tool for
definitions, references and call hierarchy in place of grep round trips. `basedpyright-lsp` is a
plugin in this repo's own marketplace, `config/claude-plugins/`, that runs basedpyright's server:

```text
uv run --no-sync --color never --directory ${CLAUDE_PROJECT_DIR} --with basedpyright basedpyright-langserver --stdio
```

- **`--directory ${CLAUDE_PROJECT_DIR}`**: the session's project, so its `pyproject.toml` settings
  apply. Claude Code does not document the server's working directory, so it is not relied on.
- **`--with basedpyright`**: a project that already has basedpyright keeps its own version, because
  uv adds the overlay only when the environment does not satisfy it. Anything else gets the latest
  from uv's cache.
- **`--no-sync`**: starting a language server never changes a project's `.venv`.
- **`uv` as the command**: the same on Linux and Windows. No shim is involved, because Claude Code
  starts a language server directly rather than through a shell.

`inv ai.install-skills` registers the marketplace and installs every plugin a package declares in
`claude_plugins`, through `claude plugin marketplace add` / `install`, at user scope. The CLI writes
`enabledPlugins` and `extraKnownMarketplaces`; PULSE only decides which calls to make. A plugin the
user disabled stays disabled. A clone that moved gets its marketplace re-registered. Only a plugin
this mechanism installed is ever uninstalled (manifest:
`~/.local/state/power-user-linux-setup/claude-plugins-applied.json`). The marketplace is a local
directory, so the plugin loads in place from this checkout, and a pull is live at the next session.

Measured 2026-11-26 on Windows, in headless sessions writing a file with a type error:

- **In a project pinning basedpyright 1.30.0** (`uv run --with basedpyright basedpyright --version`
  answers 1.30.0 there), the session got the `reportAssignmentType` diagnostic back, and the LSP
  tool found both references, in 247 ms.
- **In a directory with no project**, the session got the same result.

**Diagnostics on a file in another repo are not evidence.** One server runs per session, rooted at
the session's project, and a plugin's server config takes a single fixed `workspaceFolder` with
nothing that picks a root per edited file. So when a session edits a file in a different repo, that
file is resolved against this project's environment and settings: measured 2026-11-27, a scaffoldapy
test came back with `Import "copier" could not be resolved` and a cascade of `reportUnknown*`
warnings, while scaffoldapy's own gate ran basedpyright over the same file with 0 errors and 0
warnings. A scratch script picks up this project's strict `reportAny` errors the same way. In
another repo, its own `inv quality.precommit` is the type check to believe.

`claude --debug-file <path>` logs every server start and protocol message, and `/plugin` → Errors
shows a server that failed to start.

## Installing the CLI

`[packages.claude-code]` installs the `claude` binary itself via `inv tools.install`, using
Anthropic's native installer (`curl -fsSL https://claude.ai/install.sh | bash`) — a `script`-method
entry, same as Oh My Zsh. This is the officially recommended method: it needs no Node.js, ships a
signed per-platform binary, and auto-updates itself in the background (`~/.local/bin/claude`
symlinked into `~/.local/share/claude/versions/`). Don't use
`npm install -g @anthropic-ai/claude-code` for a fresh install on this machine — it still works but
is the legacy path; PULSE only needs to `curl`-install once and then leaves auto-update to Claude
Code itself.

## `~/.agents/AGENTS.md` — global instructions, declaratively managed

`[packages.agents-md]` writes `~/.agents/AGENTS.md` (the cross-tool, cross-project instructions file
every agent CLI on this machine can read) from `setup.toml`, and copies it to `~/.claude/CLAUDE.md`
via the `wrapper-script` method's `also_deploy_to` field. The sudo/ssh guidance above, plus
Bash/allowlist discipline, lives there in agent-readable form, so every session on this machine
picks it up automatically without needing to rediscover it.

**Those destinations are copies, not symlinks, since 2026-09-07.** Claude Code skips a
`~/.claude/CLAUDE.md` that is itself a symlink or hard link in Cowork sessions, and on Windows there
is no admin-less way to link a _file_ at all — so a plain copy is the one wiring every agent, every
platform and every checkout treats identically. The cost is drift, which `inv verify.all` checks by
comparing content rather than by looking for a link, and `inv deploy.all` repairs.

**The real file moved there on 2026-09-04**, from `~/AGENTS.md`, which no agent ever read and which
was retired on 2026-09-09. `~/.agents/AGENTS.md` is a path several agents read on their own — Goose,
Warp, Cline and Kimi Code, each verified against its own source or documentation. Claude Code is not
one of them: it reads nothing under `~/.agents/`, which is why it gets a copy. See `docs/ai.md`.

**The file is assembled, not copied.** `[packages.agents-md]` sets `assembled_from = "agents_md"`,
and every package declaring an `agents_md` fragment contributes whole `##` sections to the result,
ordered by a sparse `order` — the same any-section pattern as `zshrc`/`zshenv`, for a file where
section order carries meaning. The fragments split the content **by subject** — `git.md`, `bash.md`,
`research.md`, `verification.md`, `collaboration.md`, `agent-knowledge.md`, each owning the one `##`
cluster named after it, plus a `preamble.md` for the title and legend. What a rule _assumes_ is a
label on its heading instead of a file it lives in: `[Claude Code]` for a rule that describes one
harness, `[needs <thing>]` for one that holds because PULSE installed that thing. Which fragment
owns what, and why dependency is a label rather than a directory, is `config/agents-md/README.md`.

Edit the fragment that owns the rule, then `inv deploy.all --name agents-md`, rather than
hand-editing the deployed file directly — it is fully PULSE-owned (same as any
`wrapper-script`-method entry) and regenerated end to end, so the `<!-- PULSE::agents-md/… -->`
markers in it are provenance, not an ownership boundary: nothing outside a block survives either.
Both `deploy.all` and the install-time writer in `inv tools.install` go through the same deploy
writer, so an edit made to the deployed file directly is shown as a diff and asked about (default:
keep it) rather than silently overwritten — but it still only lives on this machine until it's
ported into a fragment. The copies in each agent's own path are rewritten by the same command.

Several conventions live there too, deliberately global rather than repeated per-repo — see
`config/agents-md/agent-knowledge.md` for the exact wording:

- **A repo has `AGENTS.md` and no `CLAUDE.md`.** Claude Code reads a repo's `AGENTS.md` itself since
  2.1.277, but only while no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the
  working directory or above it — so a `CLAUDE.md`, even a symlink to `AGENTS.md`, is what switches
  that off. The home directory is the exception: Claude Code reads nothing under `~/.agents/`, so
  `~/.claude/CLAUDE.md` is a copy of `~/.agents/AGENTS.md`.
- **Cross-session memory policy.** Durable, repo-specific knowledge belongs in that repo's
  `AGENTS.md`, not Claude Code's auto-memory system (`~/.claude/projects/.../memory/`) — memory is
  invisible to every other contributor, every other agent tool, and every code review; `AGENTS.md`
  is version-controlled and visible to all three.
- **Bash tool / CLI allowlist discipline.** Don't `cd` out of a project — the Bash tool's cwd is
  already the project root, so just run plain commands, and don't reach for a directory-scoping flag
  (`git -C`, `npm --prefix`, etc.) as a substitute either, since for subcommand-tree tools that
  breaks the allow-rule match the same way `cd &&` does. Also prefer several simple, separate Bash
  calls over one chained/piped/env-prefixed command. Both come from the same mechanism:
  `inv allowlist.*` (see [`cli-allowlist.md`](cli-allowlist.md)) generates permission rules that
  match on a literal command _prefix_, and a `cd x && cmd`/`cmd1 && cmd2`-style compound string
  can't match a prefix rule that was written for the plain command alone — so it prompts every time
  even when every individual piece is already allowlisted.

## `~/.claude/settings.json` — permissions merged in by `inv allowlist.apply`

Unlike `~/.claude/CLAUDE.md` above, `~/.claude/settings.json` is _not_ fully PULSE-owned — it's a
partial merge. `inv allowlist.apply` (see [`cli-allowlist.md`](cli-allowlist.md) for the full
pipeline this is the last step of) rewrites only the `permissions.allow`/`permissions.ask` arrays,
tracking what it wrote via a local manifest so it never touches a rule you added by hand, or any
other key in the file (`theme`, `effortLevel`, `cleanupPeriodDays`, ...). `cleanupPeriodDays`
specifically — governs how long session transcripts/tasks/shell-snapshots/backups are kept — is set
to `365` here (default is `30`) as a deliberate preference, reviewed and confirmed while building
the allowlist pipeline, not something PULSE enforces or will change on your behalf.

## `.agents/skills/` — `inv ai.install-skills`

`.agents/skills/` is the cross-tool location for Agent Skills, read natively by every agent PULSE's
survey checked except Claude Code, which discovers skills only from `~/.claude/skills/` and
`<project>/.claude/skills/`. So the skills are installed once and Claude Code is linked to them:

- `inv ai.install-skills [--dir PATH]` — ensures `.agents/skills/` exists, then installs every skill
  declared via a `skills` field anywhere in `setup.toml` (see below) through the `skills` CLI with
  `--agent universal --agent claude-code`: one real copy per skill in `~/.agents/skills/` and one
  relative link per skill in `~/.claude/skills/`, nothing in any other agent's directory. Defaults
  to `~`; part of the standard `inv setup`/`inv wsl.install` chain.
- `inv ai.update-skills` — `skills update --global`, which refreshes every installed skill from the
  source its lock entry records. `inv upgrade` runs it after upgrading the CLI itself.

`~/.claude/skills/` stays a real directory with one link per skill, never a link to the whole of
`~/.agents/skills/`: Claude Code keeps skills synced from a claude.ai account in its `synced/`
folder, and those must not land where every other agent reads. A new Python project's own
`AGENTS.md`/`.agents/skills` scaffold isn't this task's job —
[`scaffoldapy`](https://github.com/TheodoreAD/scaffoldapy) stamps that at generation time instead.

## Declaring skills to install — the `skills` field

Any `setup.toml` package entry can carry a `skills` list, checked by `inv ai.install-skills`
regardless of that entry's own `method` — same any-section pattern as `zshenv`/`zshrc`/`zprofile`.
Two sources:

- **`{ source = "npx", repo = "<owner>/<repo>", names = [...], agents = [...] }`** — the one this
  repo uses. Skills published on GitHub, installed via the real `skills` CLI
  (`[packages.node].global_packages`, [skills.sh](https://skills.sh)):
  `skills add <repo> --global --skill <names...> --agent <agents...> --yes`. `names` omitted
  installs every skill the repo has, which is what `[packages.agent-skills]` does — so a skill added
  upstream arrives without editing `setup.toml`. `agents` defaults to `["claude-code"]`. The one
  real copy of each skill lands in `~/.agents/skills/<name>`, and the CLI links each selected
  agent's own directory at it per skill — `~/.claude/skills/<name>` on Linux, a junction on Windows,
  a copy if neither works. The CLI prints its own security-risk assessment (Socket/Snyk-style) per
  skill at install time — worth actually reading before adding an entry, since an installed skill
  runs with full agent permissions, same trust level as any other content read into an agent
  session.
- **`{ source = "local", path = "skills/<name>" }`** — for a skill authored _in this repo_. **Not
  used by anything today**, and there is no `skills/` directory: every skill moved to
  [`agent-skills`](https://github.com/TheodoreAD/agent-skills) by 2026-08-28
  (`plans/2026-08-26-agent-artifact-authoring-decoupling.md`). The mechanism is kept as the escape
  hatch for a skill that genuinely cannot be published, and since 2026-09-07 it is the **same
  installer** as an `npx` entry — the `skills` CLI accepts a directory as a source, so PULSE hands
  it the absolute path and the CLI does the rest, including writing the per-skill entry into each
  selected agent's directory. PULSE used to copy the tree itself with a `.pulse-source` marker; that
  was a second implementation of something the tool already did, and a narrower one. Before reaching
  for this at all, check the bar the published repo sets: a skill that assumes something about one
  machine should declare that assumption, not stay unpublishable because of it.

Add a skill to install without attaching it to some other tool's entry by giving it its own
`[packages.<name>]` block with `method = "skill"` and nothing else but `skills`.

**Caveat found live (2026-08-23): don't run `inv ai.install-skills` from an agent session (or any
other non-interactive context) if you only need the permissions/statusline side effects.** The
npx-source install confirmation (`_install_remote_skill`'s `ui.ask(...)`) defaults to **proceed**,
not skip, when `not yes` — unlike the statusline-overwrite prompt above, which defaults to decline.
Per "The core problem: no TTY" up top, an agent's Bash tool is always non-interactive, so `ui.ask()`
always returns that default with no real prompt ever shown. Running the full `skills` task from
inside an agent session would therefore silently install every declared-but-not-yet-installed
npx-source skill with no approval gate at all — exactly the scenario this doc's own
security-risk-assessment paragraph above assumes a human is present to read. To apply just a new
`claude_permissions_allow` rule or statusline change without touching skill installation, call
`tasks.ai._apply_static_claude_permissions()` (or `_apply_declared_statusline()`) directly instead
of the `skills` task.

The `npx` source was first validated end-to-end against a real package
([caveman](https://github.com/JuliusBrussee/caveman), an ultra-compressed communication-style skill)
long before this repo's own skills used it. Caveman itself ended up living in `~/.agents/AGENTS.md`
instead, not as an installed skill: a skill loads conditionally on a trigger, and this behaviour had
to be unconditional and reach every agent tool, so the always-on `AGENTS.md` version replaced it
outright. It was dropped on 2026-11-25 in favour of a lighter rule, "Writing a reply" in
`config/agents-md/collaboration.md`: no fluff, but not compressed telegraphese either. That test —
unconditional and cross-tool means `AGENTS.md`, sharp trigger and cheap to miss means a skill — is
now written up in the `skill-authoring-taudelta` skill.

## Declaring static permission rules — the `claude_permissions_allow` field

A second any-section field, same pattern as `skills`: any package entry can carry
`claude_permissions_allow`, a list of literal Claude Code permission-rule strings, checked
regardless of that entry's `method`. `inv ai.install-skills` merges every declared rule into
`~/.claude/settings.json`'s `permissions.allow` — same safe-merge shape as `tasks/allowlist.py`'s
`apply` (every other key untouched, `.json.bak` written before any real change, only rule strings
this mechanism wrote previously are ever removed) but through its own, separate manifest
(`~/.local/state/power-user-linux-setup/claude-static-permissions-applied.json`) — **deliberately
not routed through the CLI-allowlist pipeline** (see [`cli-allowlist.md`](cli-allowlist.md)): that
pipeline exists specifically to classify CLI tool risk from `--help` output, and these are static,
hand-declared rules with nothing to classify. Keeping the manifests separate means neither mechanism
can ever remove a rule the other one owns, even though both write to the same file.

`[packages.research-library]` is the example: `Read`/`Glob`/`Grep` allowed, unprompted, for
everything under `$RESEARCH_HOME` — deliberately treating that curated, read-only library like
project files rather than gating every lookup, which is the entire point of building a shared
library instead of fetching things ad hoc.

**GitHub Copilot, if present, gets checked but not written to.** `inv ai.install-skills` looks for a
`github.copilot-*` VS Code extension and, if found, prints a note rather than guessing: research
turned up `chat.tools.terminal.autoApprove` (terminal commands — already handled by
`inv allowlist.render --target=copilot`) and `chat.tools.urls.autoApprove` (URL fetches), but no
confirmed, documented Copilot setting for path-scoped _file-read_ auto-approval the way Claude's
`Read(pattern)` rules work — only a global, all-or-nothing
`github.copilot.chat.agent.autoApproveFileChanges` boolean, which governs edits, not reads, and
isn't scopable to one directory. Shipping a guessed key into a real settings.json seemed worse than
an honest "nothing applied, here's why." Revisit if a scoped-read key is ever confirmed.

## Declaring the permission mode and scratch directories — `claude_default_mode`, `claude_auto_mode`, `claude_additional_directories`

Three more `settings.json` keys `inv ai.install-skills` syncs, all declared on
`[packages.claude-code]` (the mode is a single scalar read directly, like `claude_statusline`; the
directories are an any-section list merged through their own manifest,
`~/.local/state/power-user-linux-setup/claude-additional-directories-applied.json`, like
`claude_permissions_allow`):

- `claude_default_mode = "auto"` → `permissions.defaultMode`. Absent → set; matches → no-op; a
  different explicit value → ask before replacing (declines by default, `-y` confirms). The allow,
  ask and deny rules resolve first, and anything unmatched that isn't read-only goes to auto mode's
  classifier instead of a prompt. It was `acceptEdits` from 2026-08-24, after an audit of what auto
  mode's own note does to tool use (the `session-bash-audit` skill's `references/research.md`); it
  moved back on 2026-11-25 because the machine ran auto for 96% of its Bash calls anyway, and the
  threat model it is judged against is a mess a rebuild or revert recovers. The decision and the
  research behind it are in `plans/2026-11-08-auto-mode-as-default-with-slim-rules.md`.
- `claude_auto_mode` → the top-level `autoMode` block, written whole, same three outcomes. It names
  the user's own GitHub account as trusted source control and lifts the classifier's "Merge Without
  Review" block for that account only, so merging a PR on a sole-contributor repo is not a denial.
  Claude Code reads `autoMode` from user settings only, never from a project's. Check the effective
  config with `claude auto-mode config`.
- `claude_additional_directories = ["/tmp/claude-1000", "~/.claude/jobs"]` →
  `permissions.additionalDirectories`, `~` expanded. The harness's own scratch locations — the
  per-session scratchpad and background-job tmp — are outside every repo, so under `acceptEdits`
  every write there would prompt. Entries from a settings file grant file access only; nothing
  (`CLAUDE.md`, skills, hooks) loads from them, unlike `--add-dir`.

Read `cli-allowlist.md`'s `mode_covered` section for the matching change on the rules side: the
filesystem commands `acceptEdits` gates by path (`mkdir`, `cp`, `rm`, ...) no longer render as `ask`
rules, because an explicit `ask` rule would beat the mode's in-scope grant.

## Declaring the skill-listing budget — `claude_skill_listing_budget_fraction`

A third scalar on `[packages.claude-code]`, synced with the same three outcomes:
`claude_skill_listing_budget_fraction = 0.03` → `skillListingBudgetFraction`.

**The part nobody guesses is that the budget is model-dependent.** Claude Code sends the model a
listing of every skill's name and description, capped at `context_window_tokens × 4` **characters**
times this fraction. At the stock `0.01` that is 8,000 characters on a 200k-window model — against a
real listing on this machine of 18,109 characters over 30 entries. When it overflows, user and
project skills are demoted to name-only in ascending order of decayed usage, and the description is
**dropped whole rather than shortened**: a skill listed as `- plan-conveyor` with nothing after it
cannot be matched against a request, which is also what keeps it at the bottom of the ranking that
demoted it. Nothing errors, and the only visible sign is in `claude --debug-file`.

`0.03` gives 24,000 characters, clearing today's listing with room to grow by a third; `0.02` would
not clear it at all. **It is a ceiling rather than an allocation**, so on a session whose listing
already fits — every model in real use here — raising it changes nothing that is sent.

This is insurance against a latent failure, not a repair: 11 truncated listings have ever been
recorded on this machine, 2 of them in a real session, and none since 2026-08-31. Measure the
current state with `fitness.py budget` from the `skill-fitness` skill, which reads listings the
harness actually sent rather than probing for new ones. Two settings that look like alternatives are
deliberately not used — `disableBundledSkills` frees the budget by removing working features, and
per-skill `skillOverrides` buys the same headroom at the cost of a curated list to revisit whenever
the CLI ships or drops a bundled skill.

## Declaring environment variables — `claude_env`

A table on `[packages.claude-code]`, merged into `settings.json`'s `env` one variable at a time with
the same three outcomes. A variable it doesn't name is left alone. It holds the subagent defaults,
`CLAUDE_CODE_SUBAGENT_MODEL = "sonnet"` and `CLAUDE_CODE_SUBAGENT_EFFORT = "medium"`: without them a
general-purpose subagent inherits the session's model, so an Opus session starts Opus subagents. A
model or effort passed for one subagent still wins. The built-in Explore and Plan subagents ignore
the model variable.

## The statusline

PULSE ships a custom Claude Code statusline
([`config/statusline-command.sh`](https://github.com/TheodoreAD/power-user-linux-setup/blob/master/config/statusline-command.sh)),
installed by `inv setup` along with everything else. It is laid out to match this machine's zsh
prompt — same colours, same icons, same segments in the same places — so the line above your session
and the line below it read as one thing. See [zsh.md](zsh.md#the-prompt) for the prompt half.

Where a shell prompt tells you where you are, this tells you **what the session is costing**:

| segment               | what it shows                                                                    |
| --------------------- | -------------------------------------------------------------------------------- |
| directory, git status | as in the prompt — staged `+`, unstaged `!`, untracked `?`, ahead `↑`/behind `↓` |
| model                 | which model is answering                                                         |
| context window        | tokens used, in K, with a fill glyph `○ ◔ ◑ ◕ ●`                                 |
| 5h and 7d rate limits | how much of each window is spent                                                 |
| session cost          | dollars so far, rounded up                                                       |
| time                  | current time                                                                     |
| virtualenv / conda    | the active Python environment, if any                                            |

### The colours mean something

Four of those segments share one muted 256-colour scale — gray, green, orange, red, low to high —
chosen to stay readable rather than to shout. What differs is where each one's thresholds come from,
and two of them are the interesting part:

- **Context window is coloured by absolute token count, not by percentage of the window**: gray
  under 75k, green 75–150k, orange 150–300k, red at 300k and above. That is deliberate and it is not
  what most tools do. Anthropic's own usage page flags ">150k context" as more expensive regardless
  of window size, because cache read and write cost scales with tokens processed rather than with
  the fraction of the window you happen to be using. A percentage-based colour would go green on a
  big window at exactly the point the run gets expensive. The glyph still shows fill percentage; the
  colour shows cost.
- **Model is coloured by weight**, following the fallback chain rather than alphabet or preference:
  haiku gray, sonnet green, opus orange, fable red. A glance tells you whether the session has been
  bumped up a tier.
- **Each rate-limit window is coloured independently** by its own used percentage — gray under 13%,
  green to 50%, orange to 75%, red above. The 5h and 7d windows deplete at different rates, and
  averaging them would hide whichever one is about to bite.
- **Session cost**: gray under $5, green to $15, orange to $30, red above.

Icons come from powerlevel10k's own `nerdfont-complete` table — the same table the prompt uses — so
the two lines share glyphs rather than approximating each other. The git counts deliberately use
plain ASCII and Unicode (`+ ! ? ↑ ↓`, oh-my-zsh style) instead of Nerd Font glyphs, which are hard
to read at small counts.

This needs a Nerd Font in the terminal, which PULSE installs — see [fonts.md](fonts.md).

## Declaring the statusline — the `claude_statusline` field

`[packages.claude-statusline]` deploys the custom Claude Code statusline script
(`config/statusline-command.sh` → `~/.claude/statusline-command.sh`, a `wrapper-script`-method
entry, chmod 0o755 — same mechanism as `agents-md`/`pulse-proxy-start`) and declares
`claude_statusline = { type = "command", command = "bash ~/.claude/statusline-command.sh" }` on that
same package entry. `inv ai.install-skills` reads that value directly (not a scanned any-package
field like `claude_permissions_allow` above — there's only ever one statusline, so no merge/manifest
mechanism is needed) and syncs it into `~/.claude/settings.json`'s top-level `statusLine` key:
absent → set it; already correct → no-op; set to something else → ask before overwriting (declines
by default, same `ui.ask` convention used elsewhere, auto-skipped non-interactively).

Edit `config/statusline-command.sh` and re-run `inv tools.install` to change the script's behavior —
its own header comment documents the color palette, icon sources (powerlevel10k's nerdfont icon
table), and threshold rationale in full; this doc only covers how it's _deployed_.

## See also

- [AI tools](ai.md) — the agent-agnostic half: what every agent reads
- [CLI allowlist](cli-allowlist.md) — the permission rules behind the prompts
- [Fonts](fonts.md) — the glyphs the statusline draws with
