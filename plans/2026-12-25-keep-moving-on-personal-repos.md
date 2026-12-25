---
status: idea
updated: 2026-12-25
source_repo: personal/herdr-tsukimori
source_session: a6dc8d8c-01f5-429c-94be-e056bc6894c5.jsonl
source_moment: 2026-12-25T15:39:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Keep moving on personal repos

## Context

An agent asked before each merge of its own pull request into `develop`, in a gitflow repo of the
user's, although tests and CI had passed. The global rule covers commit and push to the default
branch of the user's repos, and says nothing about a pull request into an integration branch.

## Evidence

The user, 2026-12-25, after being asked whether to merge:

> is there a reason you don't merge the prs automatically when testing is ok?

> it's better to keep moving forward when working on my personal repos, especially on the develop
> branch

Already written into herdr-tsukimori's `AGENTS.md` (pull request 122).

Said again the same evening, to another session:

> doing pull requests and gitflow is something we want because we want continuous improvement on the
> tooling. [...] you may merge any pr to develop yourself if you believe it's good, don't wait on
> me, unless it's in a non-personal repo.

So the sentence in `config/agents-md/collaboration.md` that PR review gates nothing and that an
agent should not suggest one is out of date: in a repo with gitflow the pull request is wanted, as
practice for the tooling, and its own agent merges it.

## Open questions

- None.

## Recommended direction

Extend "Ending a turn with a next step": on the user's own repos, merge your own pull request into
the integration branch once its checks pass, without asking. Releases, hotfixes and publishing still
ask. `pr-scribe`'s "Who may merge" then has the owner's say-so for personal repos.
