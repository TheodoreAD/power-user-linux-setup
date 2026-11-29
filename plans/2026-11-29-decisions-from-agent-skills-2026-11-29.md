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

None for the user. Item 3's wording waits for agent-skills to ship `scan --mode outgoing`, so the
rule names a command that exists.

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
