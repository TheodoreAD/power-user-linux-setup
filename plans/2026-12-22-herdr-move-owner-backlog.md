---
status: idea
updated: 2026-12-22
---

# What only the owner can do after the Herdr move

## Context

The move of the Herdr mods into `TheodoreAD/herdr-tsukimori` and the rehearsals before it
(`plans/2026-12-21-herdr-tsukimori-move-as-pull-requests.md`) left a short list that an agent cannot
or should not do. The owner (2026-12-22): "clean up everything you can after this large effort, put
my actions as backlog ... don't try to correct minor committed mistakes, and don't worry about my
email address, we have already established we won't rewrite history for that."

## Backlog (the owner's actions)

1. **Cut the first release of `herdr-tsukimori`, `v0.1.0`, when you want it, after its rehearsal.**
   The rehearsal and the skill work it needs are in
   `plans/2026-12-22-herdr-tsukimori-first-release.md`; the real release waits for your go. You
   chose to leave the repository unreleased on 2026-12-22. It is a gitflow release through
   repo-tasks (`release-start
   --bump minor`, `release-finish`, a merge-commit merge,
   `release-finalize`, the sync merged by commit) with release notes from release-herald, as a draft
   first. Until a tag exists this repository's `inv herdr.install-mods` keeps installing the mods
   from its own `config/herdr-app/`, and nothing Herdr-related here can be deleted.
2. **Add the `herdr-mod` and `herdr-layout` topics only when you say you are very satisfied.** They
   are what makes Herdr's scraper enrol the repository.
3. **Decide the new repository's default branch.** It is `main`, which holds only the seed commit,
   so a visitor sees an empty README and pull requests default to `main` (where the guard refuses
   them). Making `develop` the default shows the work and aims new pull requests right; the cost is
   that `main` is no longer what a clone gets, until the first release.
4. **Delete the throwaway repositories** (public, all created 2026-12-21 and 2026-12-22):
   `herdr-tsukimori-rehearsal-92da0da818c3` (it holds a draft release and a `v0.1.0` tag),
   `repo-tasks-trunk-trial-4eab3828aa86`, `pr-scribe-trial-afa562a79dcc17b6`,
   `pr-scribe-trial-2014034f6059155f`. The token lacks `delete_repo`;
   `gh auth refresh -s delete_repo` opens a browser step only you can answer. **Keep
   `repo-tasks-gitflow-twin`**: repo-tasks' integration tests run against it.
5. **On the Linux machine**, set the git name in `identity.toml` to your profile name if it still
   carries the login (the Windows machine's global `user.name` and win-configs' README bootstrap are
   done), and run `inv ai.update-skills` there so the installed pr-scribe has the merge method
   (release, hotfix and sync heads merge by commit).
6. **Review the repo-tasks `v0.15.0` release notes** (published 2026-12-22 from a draft) if you want
   them changed; editing a published release is a `gh release edit`.
7. **Security settings on GitHub, by hand** (researched 2026-12-22; all free, no account needed). On
   `herdr-tsukimori`, under Settings, Advanced Security:
   - now: private vulnerability reporting (its `SECURITY.md` points to it and it is off) and
     Dependabot alerts, with its update pull requests left off;
   - before publishing the first release: immutable releases (Settings, General, Releases), so the
     tag people install from cannot be moved;
   - after the first release: CodeQL default setup, which needs code on `main`.

   On this repository: secret scanning with push protection, Dependabot alerts and CodeQL default
   setup, all off today.

## Not backlog, on purpose

- The author name on the 33 replayed squash commits and every later squash: decided, your name
  stays.
- The 50 old commits of `repo-tasks-gitflow-twin` that carry a personal address: decided not to
  rewrite.
- The `version.verify` typo in one repo-tasks commit subject: not corrected.

## Open questions

## Recommended direction

Do 1 and 3 together when the mods feel finished: release, make the default branch match, then switch
this repository's installer to the tag and delete its copy (the plan named above has the order).

The order the next session works in, ending with this hand-over, is in
`plans/2026-12-22-finish-the-skills-then-herdr-then-hand-over-to-herdr-tsukimori.md`; it leaves
items 1's publishing, 2 and 3 here to you.

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `owner-backlog`, with the release item reduced to publishing the draft.
