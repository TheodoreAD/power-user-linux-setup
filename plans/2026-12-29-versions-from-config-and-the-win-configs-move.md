---
status: idea
updated: 2026-12-29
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

## Open questions

[NEEDS CLARIFICATION: most third-party packages in setup.toml name no version, so they take the
newest at first install and `inv upgrade` or `scoop update` moves them. The user says latest is a
risk for third-party tools. Should the shipped defaults be pinned?]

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
