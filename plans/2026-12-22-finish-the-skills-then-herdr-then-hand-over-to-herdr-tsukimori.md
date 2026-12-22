---
status: planned
updated: 2026-12-22
---

# Finish the skills, then Herdr here, then hand over to herdr-tsukimori

## Context

The owner (2026-12-22): "give me a prompt and/or change the plans accordingly so the next effort
finishes whatever is left for the agent skills and repo tasks repos, then in this repo for herdr,
then transfers everything to the herdr repo, so we can finally start working from there on herdr and
resume other things in this repo that are not related to herdr directly."

This is the one plan a fresh session starts from. It orders the work and points at the plans that
hold the detail; it does not repeat them. The detail and the findings so far are in
`plans/2026-12-22-herdr-tsukimori-first-release.md` (Progress section: the rehearsal's reset recipe,
round 1, what is built and what it found) and in
`plans/2026-12-21-herdr-tsukimori-move-as-pull-requests.md` (step 12, "close the loop here", and the
close-out).

**Who does it, changed by the owner's prompt of 2026-12-22, which wins where this plan differs.**
One driver session in this repository coordinates several: a new session in agent-skills does A2 to
A5 and C3's skill text, one in repo-tasks does A1 and A6, one in herdr-tsukimori does C1 and C2 once
A and B are done. The driver does A7, B, the rest of C3 and C4, runs every rehearsal, and edits no
other repository (the rehearsal repository excepted). D is a new session of its own here, started
when C is done and not waited for; its questions go to the owner. The owner confirmed cutting
`v0.1.0` (tag, merge, sync) once A and B are done and a rehearsal passes. The contract between the
repositories, the sessions and the progress are in
`plans/2026-12-22-release-tools-contract-for-the-first-release.md`.

**Where things stand.** `TheodoreAD/herdr-tsukimori` holds all the mods with their history as 39
merged pull requests, protection and CI on, no tag, no release, no topics; the owner has it open as
a Herdr space (`~/projects/personal/herdr-tsukimori`, do not reset or switch it from another
session; work in a scratch clone). The mods still live in this repository too, and
`inv herdr.install-mods` installs from here. The rehearsal repository is
`herdr-tsukimori-rehearsal-92da0da818c3`, reused each round (reset recipe in the first-release
plan). agent-skills and repo-tasks are pushed and clean, and the installed skills on this machine
are current as of `9481c0f` (agent-skills).

**Progress, 2026-12-22.** A and B are done. C1 is running in the herdr-tsukimori session. C3 is
built on the local branch `herdr-from-its-own-repo` (one checkpoint commit, never pushed) and waits
for the commit of the real `v0.1.0`. C4 is done except for retiring this plan, the first-release
plan, the move plan and the contract: the other eleven Herdr plans are in the stores of
herdr-tsukimori and agent-skills, and the ones named below are retired here.

## The order

**Phase A: agent-skills and repo-tasks, until a rehearsed first release reads right.** Each fix is
made where it belongs (edit, gate, commit by pathspec, push, `npx --yes skills update -g -y` for a
skill), then rehearsed again on the reused throwaway. Do them in the order the rehearsal needs them:

1. `release-finalize` (repo-tasks) opens the sync pull request through pr-scribe
   (`describe --kind
   back-merge`, which exists) or takes a body file, so `pr_scribe merge`
   accepts it. Also make the merge commit subject the PR title for a `sync/*` head (the release's
   already is, `Release 0.1.0 (#43)`).
2. The release note proposal comment, as decided in `release-pr-carries-the-release-note-proposal`
   (agent-skills store folder): a persistent second comment, titled, refreshed on every push to the
   release branch together with the description, frozen at the merge, sized by the host's limits,
   refreshed for every candidate; `release-herald collect --proposed`, `publish --notes-from-pr`.
   First look at what Kubernetes, Rust, Home Assistant and GitHub's generated notes do and write
   down what was taken.
3. The other kinds in `pr-scribe-formats-by-merge-intent`: hotfix, revert, dependency bump,
   regeneration (owner-chosen); kind derived from the head name, overridable; the open question
   "which other combinations" stays the owner's and does not block.
4. Folded empty sections and the bundle shape (overview under 100 words, one line per member,
   enforced by `check`) from `pr-scribe-short-descriptions-and-folded-empty-sections`.
5. release-herald's ranked changelog (type, then importance), the Internal group, the hidden data
   block, from `release-herald-ranked-changelog-and-data-block`; and a `check` that enforces more
   than links and missing sections.
6. repo-tasks: `gitflow-tasks-help-runs-the-task-and-guards-end-in-tracebacks` (find why `--help`
   runs `release-start`; decide the exit convention; test every task's `--help`), and the trunk
   release candidates plan only if a rehearsal needs it.
7. The unhappy paths, each once on the throwaway, each ending in a printed recovery: a sync that
   conflicts (check the residue shows the resolution), a release candidate cycle, a hotfix into an
   open release, an abandoned release branch, `release-finalize` before the merge, a squash-merged
   release refused.

_Done when:_ a rehearsal's release pull request description is under about 500 visible words, its
proposal comment reads as the release a user will see, the sync merges through pr-scribe, every
unhappy path ends in a printed recovery, and the findings are fixed in the skills and not worked
around.

**Phase B: Herdr in this repository, the work that needs no one.** Anything it changes in a mod is
recorded for Phase C.

1. `plans/2026-12-21-herdr-tests-structure-and-move.md` steps 3, 7 and 8: the headless render as a
   gate test, a `/code-review high` of the mods, the CI security audit.
2. `plans/2026-12-22-herdr-session-timeline-stale-and-missing-for-old-sessions.md`: the watchdog is
   in (`3d5c19c`); add the slow-read log in the app, and retire the plan when the cause is named or
   after a week with no stall.
3. `plans/2026-12-21-herdr-helpers-javascript-port.md` and `herdr-deploy-and-look.md`: what the
   running app can prove without the owner (loading the ported mods, the restore test on a copy of a
   snapshot). The checks that need the owner's eyes stay in `herdr-deploy-and-look.md` for the
   owner.

**Phase C: hand over to herdr-tsukimori.** Only after A is done and B is committed.

1. Carry every mod change made here since the replay into `herdr-tsukimori` as pull requests
   (gitflow, features squash, descriptions through pr-scribe), until
   `tests/unit/test_herdr_deployed_mods.py` and the gate pass identically in both.
2. Cut `v0.1.0` there: the real run of the rehearsed flow, notes and the proposal comment as a
   draft. This plan reads the owner's request above, which asks for the transfer once the skills and
   the Herdr work are done, as the go for the tag, the merge and the sync; the owner earlier said
   the real release waits for their go, so say in the final report that it was cut under this
   reading. Publishing the draft release, adding the `herdr-mod` and `herdr-layout` topics and
   choosing the default branch stay the owner's (`plans/2026-12-22-herdr-move-owner-backlog.md`,
   items 1 to 3). Recommended for the default branch: `develop`, so a clone shows the work and pull
   requests aim right, while the tag on `main` is what the installer reads; awaiting the owner's
   veto.
3. Switch this repository's installer: `inv herdr.install-mods` takes the tsukimori mods and layout
   from `herdr-tsukimori` at the `v0.1.0` tag (a pin, like the Estro layout's), then delete the
   moved files and their tests from here, each in its own commit (move plan step 12). Update
   `AGENTS.md`, the docs and the `herdr-mods-taudelta` skill's
   `references/power-user-linux-setup.md` (agent-skills) to say mods are authored in
   `herdr-tsukimori`.
4. Re-file the Herdr plans that now belong there (`herdr-deploy-and-look`, the helpers port, the
   timeline, the tests-and-structure plan, whatever is left) into the store folder for
   `herdr-tsukimori` with `plans.py new --for personal/herdr-tsukimori` (that repo's plans go to the
   store), and retire the originals through `guide retire`. Retire the move plan, the first-release
   plan and this one, migrating what lacks a home (the reset recipe and the lessons go to
   repo-tasks' `contributing/release-flow.md` and the dev vault note on gitflow).
5. Tell the owner the session can be cleared and that Herdr work now happens in
   `~/projects/personal/herdr-tsukimori`.

**Phase D: resume what is not Herdr in this repository.** Start from `plans.py list` in this
repository and the ones that were waiting: `2026-09-29-stable-tag-release-model.md`,
`2026-12-21-scoop-vs-self-updating-installers.md`,
`2026-09-07-agents-md-and-skills-on-native-windows.md`, and the credential-store plan filed here.
`docs/configuration.md`, `docs/updating.md`, the `2026-09-07` plan, `pyproject.toml` and the scoop
plan are uncommitted and belong to another session: leave them, and ask the owner before building on
them.

## What stays the owner's

Publishing the `v0.1.0` draft, the topics, the default branch, deleting the throwaway repositories
(needs `gh auth refresh -s delete_repo`), the Linux machine's identity and `inv ai.update-skills`.
Everything else in A to D is the agent's, with the gate passing and the plans recording it. Stop and
ask when: a step needs the owner's eyes on the running app, a decision contradicts something in
`~/vaults/dev/20-areas/principles.md`, or a fix would rewrite published history.

## The prompt for the next session

> Continue `plans/2026-12-22-finish-the-skills-then-herdr-then-hand-over-to-herdr-tsukimori.md` in
> power-user-linux-setup, phase A first. Run `plans.py absorb`, then read that plan and the Progress
> section of `plans/2026-12-22-herdr-tsukimori-first-release.md`. Work through A, B, C and D in
> order without asking, committing and pushing each repo's work as it passes its gate and recording
> progress in the plans. Reset and reuse `herdr-tsukimori-rehearsal-92da0da818c3` for every
> rehearsal; never create another repository. Use a scratch clone for `herdr-tsukimori`, not the
> owner's open one. Leave the other session's uncommitted files in this repository alone. Ask only
> about what the plan lists as the owner's, and finish by telling the owner the session can be
> cleared.

## Open questions

## Recommended direction

Run it as written. If Phase A grows past what one session can carry, stop at a rehearsal that
passes, write its result into the first-release plan's Progress section and start a second session
for the rest; do not carry A into C half done, because the real release is the one run that cannot
be repeated.

## Migrated to

A, B and C are done: the skills and the release tasks are finished and rehearsed, `v0.1.0` of
herdr-tsukimori is cut, the mods are gone from this repository (`c3caff0`) and its Herdr plans went
to that repository's plans. D, what is not Herdr here, runs as a session of its own from the plans
named under "Phase D"; it needs no plan above them. What stays the owner's is `owner-backlog` in
herdr-tsukimori's plans, kept in the plans store.
