---
status: idea
updated: 2026-12-19
---

# Herdr ideas carried over from win-configs

Three Herdr ideas, none built. win-configs' `herdr/README.md` kept them under "Ideas, not built" and
"Follow-up plan", and the plan that moved Herdr here (retired 2026-12-21) held them after the move.
They got their own plan on 2026-12-19, at the user's request, so that retiring the move plan loses
nothing.

## Context

- **One list of all my open PRs across repos.** It is one `gh search prs --author @me --state open`
  call, so a small custom panel would do. [Cockpit](https://github.com/quaresc/cockpit) does it, but
  for macOS and Linux only. None of the installed mods made such a search when grepped on
  2026-12-19. The session panel (`config/herdr-app/mods/session-panel/`) is a model for a panel
  whose Python helper prints JSON.
- **Report the Better Tabs naming fix upstream** to munza, with
  `config/herdr-app/patches/better-tabs-launch-names.patch` as the change.
  `plans/2026-11-27-herdr-mods-enterprise-patch-and-upstream-reports.md` covers other reports to the
  same upstream and does not mention this one, so the two can go together.
- **An orchestrator agent in the Herdr TUI** (not the desktop app): Claude in a `herdr` pane with
  the official skill (`npx skills add herdrdev/herdr --skill herdr -g`) and a brief to split work,
  start helpers with `herdr agent start <name> --kind claude --pane <id>`, delegate with
  `herdr agent prompt <name> "<task>" --wait --timeout 600000` and collect with `herdr agent read`,
  never approving a blocked helper's prompts for the user. Caveats as recorded then: agent state is
  read from the screen, so an unrecognised approval dialog can look idle; waits are unbounded
  without `--timeout`; no tmux inside panes.

## Open questions

[NEEDS CLARIFICATION: which of the three are still wanted, and in what order?]

[UNVERIFIED: that the orchestrator notes still describe `herdr` as it is now. They were written in
win-configs before the move and have not been checked since; `hc` has its own way of starting and
waiting on agents.]

## Recommended direction

Take the upstream report first if any: the patch exists, so it is only the writing. The PR list is a
small panel once it is wanted. Recheck the orchestrator's commands against the current tools before
building anything on them.

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `ideas-carried-over-from-win-configs`, whole.
