---
status: landed
updated: 2026-12-28
source_repo: personal/agent-skills
source_session: 5ad733f2-1c58-4cef-a705-69efadbc76ad.jsonl
source_moment: 2026-12-27T17:04:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Other agents miss rules and skill descriptions

## Context

Found 2026-12-27 while doing step 1 of agent-skills' plan
`plans/2026-12-27-our-skills-with-other-agents.md` (the user wants Codex, Copilot, Antigravity and
Cursor usable by about 2027-01-27). Seen on the Windows machine, in the agents themselves, from a
clean clone of a public repo. All three changes are to what this repo installs.

1. **Codex 0.179.0 gives the model our skills by name only.** Its feature `omit_skill_descriptions`
   is stable and on by default. Asked whether a PyPI package is maintained well enough to depend on,
   it never opened `research-library`; the same run with `--disable omit_skill_descriptions` opened
   it and ran its script. `codex debug prompt-input` shows all 20 descriptions come back uncut with
   the feature off (15,819 characters; its budget is 2% of the model's window).
2. **Antigravity CLI 1.6.4 cuts the global rules.** `~/.gemini/GEMINI.md` is 56,539 bytes and the
   cap is 24,000 bytes per rule file (`builtin/skills/agy-customizations/docs/rules.md`). The agent
   quoted a `<truncated 32576 bytes>` notice: nothing after "Regenerating a file from a canonical
   source" reaches it, so the Google Drive rule, the shell rules, verification and collaboration are
   all missing.
3. **Copilot CLI 1.0.129 gets no global rules on Windows.** `copilot instruction list` shows only
   the repo's `AGENTS.md`; `also_deploy_to` writes `~/.copilot/copilot-instructions.md` on Linux
   only, by the decision of 2026-11-25, which the goal of 2026-12-27 overtakes.

## Open questions

[DECISION: What GEMINI.md loses goes into a plugin's rule files (ffd620d, rules_overflow). (decided
2026-12-28)]

The question as it stood: how Antigravity gets all the rules. `@[label](path)` includes are expanded
before the cap, so they do not help. A second rule file at a global place is untested; a short
`GEMINI.md` that says to read `~/.agents/AGENTS.md` in full first is followed only if the agent does
it; rules under 24,000 bytes means cutting well over half.

## Recommended direction

- Codex: `[features]` `omit_skill_descriptions = false` in `config/codex.toml`, and into the
  `~/.codex/config.toml` already on this machine, which was seeded once.
- Copilot: drop `platforms = ["linux"]` from its `also_deploy_to` entry.
- Antigravity: try a second global rule file first, and look at what `agy` then says it was given.
  Whatever the way, `inv deploy` should warn when a copy is over an agent's cap.

Done means seen in each agent: the description listed, the last heading of the rules quoted back.

For Cursor nothing was measured: auto mode refused running it without a sandbox, and it has none on
Windows.

## Migrated to

- `config/codex.toml`, `setup.toml` (`rules_overflow`, Copilot on Windows) and `tasks/deploy.py`.
- Cursor, unmeasured, and Antigravity's budget stay open in
  `plans/2026-12-27-counter-pins-release-and-other-agents.md`.
