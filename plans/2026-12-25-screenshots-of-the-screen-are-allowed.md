---
status: idea
updated: 2026-12-25
source_repo: personal/herdr-tsukimori
source_session: a6dc8d8c-01f5-429c-94be-e056bc6894c5.jsonl
source_moment: 2026-12-25T15:28:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Screenshots of the screen are allowed

## Context

An agent verified a fix in a running desktop app by its status output only, and asked the user to
look, because the window could show other sessions. The user's machine is a private development
machine, so this caution cost them a round trip.

## Evidence

The user, 2026-12-25, after "I didn't screenshot your window, since it can show private sessions":

> you can always screenshot the screenshot the screen, as long as those shots don't make it into
> git, this is my dev machine, not a public manchine

## Open questions

- Whether it covers client roots, which have their own stricter rules. Assume it does not.

## Recommended direction

One rule in the global agent instructions, under verification: an agent may screenshot the screen on
this user's development machine to check its own work; the image stays outside git and its contents
go into no file, commit or issue.
