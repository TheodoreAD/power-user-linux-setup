---
status: landed
updated: 2026-12-28
source_repo: personal/agent-skills
source_session: 443c84bd-28d3-41a8-9877-1487ad11329d.jsonl
source_moment: 2026-12-27T17:11:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# A hidden browser gets its own profile folder

## Context

Found 2026-12-27 while sorting old temporary folders. An agent that starts Edge with `--headless`
and no `--user-data-dir` gets a profile in the temp folder that signs into the user's account and
copies their data in: of 161 such folders, 7 held a month of synced browsing history, one also
bookmarks and 99 saved logins. They lie there for weeks.

agent-skills now says so in `closing.py`'s list and counts what a profile holds, but that is after
the fact: a session starting a hidden browser loads no skill. The rule has to be in the instructions
every session reads.

## Recommended direction

Add to the fragment of `config/agents-md/` about making or looking at a picture or a page (and to
win-configs if it keeps its own copy):

> **A hidden browser started by hand always gets
> `--user-data-dir=<a new folder in the scratchpad>`**, and is preferably one signed into nothing
> (Playwright's Chromium). Without it Edge copies the user's saved logins and history into the temp
> folder.

## Migrated to

- `config/agents-md/collaboration.md` holds the rule, `contributing/global-agents-md.md` its
  evidence.
