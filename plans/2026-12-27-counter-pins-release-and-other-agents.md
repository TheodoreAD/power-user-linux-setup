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

- Raise repo-tasks once "plans" sends the number (0.18.0 is still an open pull request there).
- Release v0.3.0 (minor: new tasks and a new deployed plugin). Asked "plans" whether
  `CONTRIBUTING.md`'s clean-machine installs (step 2) run first or CI's gates are enough.

## Open

- Antigravity's budget for all rules is 20,000 tokens; past it rules become file pointers. Seen with
  agy 1.6.4: an empty repo gets everything inline; this repo, whose `AGENTS.md` is 30 KB, gets the
  continuation and `AGENTS.md` inline and only the path of `GEMINI.md`. Only shorter global rules or
  a shorter `AGENTS.md` change that, and shortening the global rules is for "plans" to approve.
  Nothing warns when the rules grow further.
- Cursor: nothing measured, and it has no sandbox on Windows.
