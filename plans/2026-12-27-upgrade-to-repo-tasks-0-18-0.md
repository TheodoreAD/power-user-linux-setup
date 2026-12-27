---
status: landed
updated: 2026-12-28
source_repo: personal/repo-tasks
source_session: f8f3431b-a7a0-4780-817a-3a3ccf47846f.jsonl
source_moment: 2026-12-27T18:34:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Upgrade to repo tasks 0 18 0

## Context

repo-tasks v0.18.0 was released 2026-12-27. `inv consumers.diff`, run from repo-tasks that day just
after the release (it reports itself as 0.19.0.dev0, the next development version; the files and
pins to move to are v0.18.0's), names this repository as behind:

- config files behind: pyrightconfig.json, zizmor.yml
- repo-tasks declared at v0.17.0, behind the v0.19.0.dev0 this was measured with

## Recommended direction

Move to v0.18.0 by this repo's own rules: the pin or lock, then `inv configs.pull`, then the gate.
What changes with the pull: `pyrightconfig.json` adds `src` to `extraPaths`; `pytest.ini` gets
`anyio_mode` only when a default dependency group brings AnyIO. `inv doctor` now warns when a
`ruff.toml` drops shipped `banned-api` entries. Release notes:
https://github.com/TheodoreAD/repo-tasks/releases/tag/v0.18.0

## Migrated to

- `pyproject.toml` pins repo-tasks v0.18.0 and `pyrightconfig.json` has `src`. Nothing else to keep.
