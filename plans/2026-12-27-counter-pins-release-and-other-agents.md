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
- Release v0.3.0 (minor: new tasks and a new deployed plugin): **held**, the user decides on the
  desk of "plans" (card 27) whether a WSL install plus CI is enough or the full installs of
  `CONTRIBUTING.md` step 2 run first. A WSL install can run after 06:00 on 2026-12-28.

## Open

- Antigravity's budget for all rules is 20,000 tokens; past it rules become file pointers. Seen with
  agy 1.6.4: an empty repo gets everything inline; this repo, whose `AGENTS.md` is 30 KB, gets the
  continuation and `AGENTS.md` inline and only the path of `GEMINI.md`. Only shorter global rules or
  a shorter `AGENTS.md` change that, and shortening the global rules is for "plans" to approve.
  Nothing warns when the rules grow further.
- Cursor: nothing measured, and it has no sandbox on Windows.
