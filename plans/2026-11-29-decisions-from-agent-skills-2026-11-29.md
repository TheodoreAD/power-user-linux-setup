---
status: idea
updated: 2026-11-29
source_repo: personal/agent-skills
source_session: 4c7ce63f-99c4-4230-9f5b-a78644ce587a.jsonl
source_moment: 2026-11-29 # the backlog sort, after "Take the leans" and the four answers that followed
source_plan: plans/2026-09-26-agent-plugins-and-claude-side-install.md
---

# Decisions from agent-skills that land in power-user-linux-setup

## Context

Settling agent-skills' plan backlog on 2026-11-29, the user decided four things whose implementation
is this repo's: the machine setup, the global instructions' fragments, and the Linux machine's own
config. Each one is recorded in the agent-skills plan that owns it, named below, and filed here
because the change is made here.

## Evidence

The user's own words, from the agent-skills session above:

1. **The claude.ai skill and plugin sync** (`syncClaudeAiSkills`, `syncClaudeAiPlugins`): "i don't
   want any sync with a particular vendor without understanding all the dependencies it creates and
   why i need it". agent-skills' `plans/2026-09-26-agent-plugins-and-claude-side-install.md`.
2. **Someone else's Claude Code plugin:** "depends on the plugin, if installing for evaluation no,
   if it becomes part of the user-wide experience yes". Same plan.
3. **Where scanning happens:** the user took that plan's lean. One scan per push becomes the
   documented confidentiality gate for repos, as it already is for stores, replacing scan-before and
   scan-at commit time. agent-skills'
   `plans/2026-09-29-scan-has-no-outgoing-mode-for-a-repo-push.md`. That plan measured two sessions
   skipping the per-commit scan.
4. **This Windows machine's hostname** goes into the Linux machine's `[private] extra`, so a scan on
   Linux catches it. The user chose "stop it recurring" over a history purge. agent-skills'
   `plans/2026-11-29-published-history-holds-machine-identifiers.md`.

5. **A disposable Linux test environment, as a standing permission.** The user, 2026-11-29: "you may
   test anything you need linux-side by installing things with power-user-linux-setup in wsl,
   cloning the repos in wsl under ~/projects and going wild there, we can always tear it down and
   recreate with the scripts." That is a cross-repo preference, so it belongs in a fragment under
   `config/agents-md/`, where every session on the Windows machine sees it. The fragment should also
   say what WSL cannot stand in for: the Linux machine's own transcript history, which corpus
   measurements need.

## Open questions

None for the user. All that is left, items 4 and 5, are two config lines on the Linux machine.

## Recommended direction

1. **Pin the sync off** in `setup.toml`, through whatever mechanism manages Claude Code's settings
   there, with a comment quoting the user's reason. Turning it on is a later decision, once what it
   installs, what reads it and what it would replace are written down.
2. **Plugins:** add no `setup.toml` package kind until a plugin is adopted user-wide. Evaluation
   installs are done by hand. When one is adopted, it is declared like any other install.
3. **The scan rule:** once `plans.py scan --mode outgoing` exists, change the confidentiality
   fragment in `config/agents-md/` to prescribe one scan of the outgoing range before every push to
   a repo that is or might become public. It replaces the scans before and at each commit. Keep the
   `--mode history` audit as it is.
4. **The Linux machine's `[private] extra`:** add this Windows machine's hostname. It is printed by
   `plans.py scan --list-terms` on the Windows machine, so this plan does not spell it.
5. **The Linux machine's `archive_stores`:** the user decided 2026-11-26 to leave the six client
   stores under `~/plans-clients/` without a git identity, as an archive. agent-skills shipped a key
   recording that (`01b94f0`), and it was verified in WSL 2026-11-29. On the Linux machine, run
   `plans.py config set archive_stores '["<root>", …]'` with the six roots `doctor` lists there,
   then `doctor`. The six rows should move from `problems` to "archived by choice". If PULSE manages
   the plan-conveyor config, put the key in that template instead.

## Progress 2026-11-30

Done from an agent-skills session on the Windows machine, with the user's approval to work here:

- **Item 1, done in `a59707f`:** `claude_account_sync` in `[packages.claude-code]`, applied by
  `inv ai.install-skills`. Verified in WSL: both keys set on the first run, "already up to date" on
  the second, and a fresh `claude -p` session listed no `anthropic-skills:` entries. The Windows
  machine's own pin is filed for win-configs, which owns its settings.json.
- **Item 2, nothing to build:** `claude_plugins` (`_apply_declared_plugins`) already declares
  adopted plugins from this repo's own marketplace, and evaluation installs stay manual. That is the
  rule as decided.
- **The WSL permission, done in `32b6b53`:** "Checking Linux-side behaviour from the Windows
  machine" in `config/agents-md/bash.windows.md`, with its evidence section, deployed on the Windows
  machine.
- **Items 4 and 5 remain:** PULSE does not deploy the plan-conveyor config (`[packages.plan-store]`
  says it lives in `~/.config/plan-conveyor/config.toml`), so both are edits on the Linux machine
  itself.
- **Item 3, done in `80ef841`:** agent-skills shipped `scan --mode outgoing` (`d5376d7`), and the
  public-repo rule now prescribes it before every push in place of `--mode staged` before every
  commit. It is deployed on the Windows machine.
