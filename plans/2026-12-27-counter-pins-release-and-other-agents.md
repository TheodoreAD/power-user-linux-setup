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

## Next

- Antigravity: `rules_overflow` (`tasks/deploy.py`) puts what `GEMINI.md` loses into a plugin. Gate,
  commit, `inv deploy.all --name agents-md`, then ask `agy` for the last heading of the rules.
- Raise repo-tasks once "plans" sends the number (0.18.0 waited for the user's yes).
- Release the project, so that the pins and the agent fixes reach the other machines.

## Open

- Antigravity's budget for all rules is 20,000 tokens; past it rules become file pointers. Seen with
  agy 1.6.4: an empty repo gets everything inline; this repo, whose `AGENTS.md` is 30 KB, gets the
  continuation and `AGENTS.md` inline and only the path of `GEMINI.md`. Only shorter global rules or
  a shorter `AGENTS.md` change that, and shortening the global rules is for "plans" to approve.
  Nothing warns when the rules grow further.
- Cursor: nothing measured, and it has no sandbox on Windows.
