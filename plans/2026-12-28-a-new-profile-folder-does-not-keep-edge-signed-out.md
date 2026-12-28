---
status: landed
updated: 2026-12-28
source_repo: a private repo
source_session: 695b67fe-430e-4056-a766-584422d386ca.jsonl
source_moment: 2026-12-28T09:21:00Z
---

# A new profile folder does not keep Edge signed out

## Context

The global rule "Making a picture or a page for the user" says a hidden browser started by hand gets
`--user-data-dir=<a new scratchpad folder>`, or is one signed into nothing, so that the user's
logins are not copied into temp. On Windows the first half is not enough: a headless Edge started
that way still ended up signed in, with sync set up and saved logins in the new folder.

## Evidence

- Launch, once, Windows 11:
  `msedge.exe --headless=new --user-data-dir=<new empty folder> --window-size=1600,1300
  --force-dark-mode --virtual-time-budget=8000 --screenshot=<png> http://127.0.0.1:<port>/...`;
  transcript line with `--screenshot=$shot`.
- Afterwards, in that folder: an account recorded in `Default/Preferences`, a `sync` section, a
  `Sync Data` folder, and `session-harvest`'s `closing.py list` counted 5 saved logins. 13 MB.
- Likely cause, not proven: Edge signs a new profile in with the Windows account and syncs it.

## Settled, 2026-12-28

The user ruled Edge out for agents altogether (desk card 33), so no flag or policy is looked for.
The rule is in `config/agents-md/collaboration.md`, its evidence in
`contributing/global-agents-md.md`.

## Migrated to

- The rule: `config/agents-md/collaboration.md`, "Making a picture or a page for the user".
- What was measured and why the wording changed: `contributing/global-agents-md.md`, same heading.
- The other repos that drive Edge: plans filed for each in the store.
