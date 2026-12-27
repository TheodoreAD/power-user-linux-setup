---
status: in-progress
updated: 2026-12-27
---

# Counter: pins, other agents, release

## Context

Orders from the session "plans", done by the repo's counter.

## Done

- herdr-tsukimori pinned at v0.5.0, deployed, all 13 mods pass `herdr-app check`. `decide.js` in the
  running mods is a newer develop build another session put there; it was kept.
- `docs/by-hand.md` links win-configs' by-hand list.
- Codex: `config/codex.toml` seeds `omit_skill_descriptions = false`; this machine's config set with
  `codex features disable`.
- Copilot: its instructions are written on Windows too; seen in `copilot instruction list`.

- Antigravity: `rules_overflow` (`tasks/deploy.py`) puts what `GEMINI.md` loses into a plugin;
  deployed here, and `agy` in an empty repo quotes the last heading of the rules.
- power-meter's branch merged (`1a4db0d`), pushed to `develop`, CI green.

## Next

- repo-tasks is at v0.18.0 (`55dd8fb`), in `uv.lock` and as this PC's uv tool. A reinstall of that
  tool needs `--with-executables-from invoke`, or `inv` and `invoke` are dropped.
- The hidden-browser profile rule is in `config/agents-md/collaboration.md` and deployed here.
- Release v0.3.0. The user decided (card 27, through "plans"): one real WSL install while no other
  heavy run is going; green with CI, release; on a failure, fix it and run what the failure calls
  for. The rule is now in `CONTRIBUTING.md`; the smoke test is planned in
  `plans/2026-12-27-minimal-install-smoke-test.md`, to be built later. Report to "plans" what the
  WSL install covered and how long it took.
- The WSL install uses a throwaway distro, `pulse-release-test`, made with `wsl --install` by hand
  (`wsl-distro.install` shuts all of WSL down if it resizes a disk). Remove it afterwards
  (`wsl --unregister pulse-release-test`). The user's own distro, `Ubuntu-24.04`, is never touched.

### Where the release stands

- `release/0.3.0` is cut and pushed (`0.3.0rc1`); the main folder is on that branch.
- Next: once `inv doctor` shows 0 workers spent, the WSL install of
  `install.sh --ref release/0.3.0 --yes`, then `inv wsl.install` again after a `wsl --terminate`;
  then `inv gitflow.release-finish` (pull request into `master`, merge commit),
  `inv gitflow.release-finalize`, the pull request back into `develop`, the release notes
  (`release-herald`), check `git ls-remote --tags origin stable`, `git checkout develop`, and here
  `spowse`/`inv deploy.status`.
- The script that waits and installs is `wsl_release_test.py` in the session's scratchpad; its log
  is `wsl-test.log` beside it.

## Open

- Antigravity's budget for all rules is 20,000 tokens; past it rules become file pointers. Seen with
  agy 1.6.4: an empty repo gets everything inline; this repo, whose `AGENTS.md` is 30 KB, gets the
  continuation and `AGENTS.md` inline and only the path of `GEMINI.md`. Only shorter global rules or
  a shorter `AGENTS.md` change that, and shortening the global rules is for "plans" to approve.
  Nothing warns when the rules grow further.
- Cursor: nothing measured, and it has no sandbox on Windows.
