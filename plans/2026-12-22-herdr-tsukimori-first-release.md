---
status: idea
updated: 2026-12-22
---

# The first release of herdr-tsukimori, rehearsed and iterated as its own mini-feature

## Context

The owner (2026-12-22), asked whether the pull request and release skills are good enough to use on
`herdr-tsukimori` as they are: "run the release rehearsal first. i don't mind if we iterate a bit on
this to get the first release generation right, it could be a sort of separate mini-feature, since
it's special."

A first release is special because nothing precedes it: there is no previous tag to range from,
every file is new (so every pull request reads as "surface" and breaking), the release pull request
rolls up the whole history, and the sync pull request merges a `main` that holds only a seed commit.
The rehearsal of 2026-12-22 ran it once and showed a 3,699-word release pull request, a refused
`collect`, and a flag that fired on every item; the skills have changed since (compact names list,
merge method by head, length warnings), and none of that has been run through a release again.

## Evidence

What the first rehearsal measured, and what changed since, is in
`plans/2026-12-21-herdr-tsukimori-move-as-pull-requests.md` ("CI, protection and release rehearsed"
and "Close-out"). The real repository is at 39 merged pull requests on `develop`, nothing on `main`
but the seed, no tag, protection applied.

## Plan

1. **Rehearse on a throwaway repository first.** Make one from the real repository's current
   `develop` and `main` (a public throwaway, since CI and the rulesets need the host), apply
   `protect.apply
   --model gitflow`, and run the whole release through repo-tasks' gitflow tasks:
   `release-start --bump
   minor`, `release-finish --body-file` with a description from
   `pr_scribe.py describe --rollup`, merge by commit (now `pr_scribe.py merge`'s own choice for a
   `release/*` head), `release-finalize`, the `sync/v0.1.0` pull request merged by commit, notes
   from release-herald as a draft. Measure the release pull request's visible words, whether the
   sync merges clean, `semver.verify` on every branch.
2. **Iterate on the skills until the first release reads right.** Each finding is fixed where it
   belongs (agent-skills, repo-tasks) and rehearsed again; the owner does not mind several rounds.
   Candidates already known: `collect` defaulting `--previous` to the root commit, the surface flag
   quiet when there is no previous release, the release pull request carrying a proposal of the
   notes (`plans/2026-12-22-release-pr-carries-the-release-note-proposal.md` in the agent-skills
   store folder), and the back-merge having its own format
   (`2026-12-22-pr-scribe-formats-by-merge-intent.md`, same folder).
3. **Unhappy paths, as the owner asked for earlier ("do unhappy paths as well")**, each tried once
   on the throwaway: a sync that conflicts, a release candidate cycle (`rc1`, `rc2`), a hotfix into
   an open release, abandoning a release branch, `release-finalize` run before the merge, a
   squash-merged release refused.
4. **Then the real release**, only when the owner says go (the backlog plan, item 1): the same
   commands on `herdr-tsukimori`, notes as a draft, topics still off. A draft release is the safety
   net; publishing it is the owner's.

## Done when

The rehearsal's release pull request description is short enough to read (target: under 500 visible
words; the notes proposal is a separate comment and is not counted), the proposal reads as the
release a user will see, the sync merges clean, every unhappy path in step 3 ends in a printed
recovery and not a surprise, and the findings are fixed in the skills and not worked around in a
script.

## Progress

The next session starts from
`plans/2026-12-22-finish-the-skills-then-herdr-then-hand-over-to-herdr-tsukimori.md`, which orders
this plan's remaining work (its phase A) before the transfer.

**Round 1, 2026-12-22 (on `herdr-tsukimori-rehearsal-92da0da818c3`, reset to a copy of the real
repository).**

- **The reset worked without deleting the repository**: lift both rulesets, delete the draft release
  and the tag, `git push --force` `main` and `develop` from the real repository,
  `inv protect.apply --model gitflow
  --main-checks check,guard --develop-checks check`. Release
  run: `release-start`, `release-finish` (PR #43), `pr_scribe merge 43 --wait 600` (a real merge
  commit, two parents), `release-finalize` (tag `v0.1.0`, sync PR #44), sync merged, `develop` at
  `0.2.0.dev0`.
- **Release pull request size**: 3,699 visible words in the first rehearsal, 1,796 with the compact
  names list, 968 once new files stopped listing their keys and the members' `Rejected:` trailers
  left the rollup, 509 once the member index stopped counting (agent-skills `7a5a225`, `2c3bfe2`).
  What remains is the list of 28 new files in the changes section.
- **Built in agent-skills**: new files listed without keys; a rollup keeps only `Co-Authored-By:`;
  the member index is not counted; release-herald `collect` runs from the first commit when no
  earlier tag exists and raises no surface signal for a first release (`17231ec`, checked live on
  the rehearsal).
- **Built later in round 1**: `describe --kind back-merge` (automatic for a `sync/*` head) fills a
  back merge from its residue; run against the rehearsal's real sync branch it names the four
  version files and `check` passes (agent-skills `9481c0f`). `merge` already merges a `sync/*` head
  by commit, and the PR title becomes the merge commit's subject (`Release 0.1.0 (#43)`), which
  covers the decided subject for the release and leaves the back merge's to be named at
  `describe --title`.
- **Still open after that**: `release-finalize` writes its own one-line body for the sync pull
  request, so it has to call `describe` (or accept a body file) before `pr_scribe merge` accepts it.
- **Found, not yet built** (each is in a plan in the agent-skills store folder or repo-tasks):
  - `release-finalize` opens the sync pull request with a one-sentence body, and `pr_scribe merge`
    refuses it ("not a pr-scribe description"), so the sync was merged with `gh pr merge --merge`.
    The back-merge kind in `2026-12-22-pr-scribe-formats-by-merge-intent.md` is the fix. Its merge
    commit also carries the host's "Merge pull request #44 from …" subject, not the decided
    `Merge v0.1.0 into develop`.
  - `inv gitflow.release-start --help` runs the task instead of printing help (it left the clone on
    `develop`), and `release-finish` from the wrong branch ends in a Python traceback. Both belong
    in repo-tasks.
  - pr-scribe's pull request cache is keyed by repository: a rehearsal repository has none of the
    real repository's pull requests, so the rollup lists only `#38 (unknown)` until
    `--repo
    TheodoreAD/herdr-tsukimori` points it at the real ones.
  - The release proposal comment, the per-kind formats, folded empty sections and the unhappy paths
    of step 3 are all still ahead.

## Open questions

- [DECISION: DECIDED 2026-12-22, the owner: the proposal is a separate, persistent comment on the
  release pull request, not part of its description; "the release note proposal can be whatever size
  the release is, sometimes these can get quite large. there should be platform limits for this."
  The description keeps the usual pull request format and the 500-word warning; the proposal is
  outside it. A release candidate cycle refreshes the proposal for every candidate. Details: the
  release-pr-carries-the-release-note-proposal plan in the agent-skills store folder. (decided
  2026-12-22)]
  - The question as it stood: Is the target for the release pull request 500 words with the notes
    proposal folded under it, or should the proposal not count toward the length a reviewer reads,
    since it is the thing being reviewed?
- [DECISION: DECIDED 2026-12-22, the owner: reuse the existing public throwaway repositories rather
  than creating one per trial ("i would rather not create one for every trial"). The rehearsal
  reuses herdr-tsukimori-rehearsal-92da0da818c3, reset to a clean copy before each round; the other
  throwaways and the gitflow twin stay as they are. The only risk is the reset leftovers, so each
  round starts by listing branches, tags, releases and rulesets and expecting the clean set.
  (decided 2026-12-22)]
  - The question as it stood: Does the rehearsal repository get kept for the next release's
    rehearsal, or is a new throwaway made each time? Deleting one needs the owner (the backlog plan,
    item 4).

## Recommended direction

Reuse the existing public throwaway herdr-tsukimori-rehearsal-92da0da818c3 (decided 2026-12-22),
reset to a clean copy of the real repository before each round: delete its draft release, tag and
branches, lift the two rulesets for the force-push and re-apply them with protect.apply. The owner's
rule: no new repository per trial. The proposal is a separate pull request comment (decided
2026-12-22 in the agent-skills plan), so the description stays the usual pull request format and the
proposal is bounded by the host's comment limit.

## Migrated to

Done: `v0.1.0` was cut on 2026-12-22 (#57, tag at `7ec04b3`, sync #58) with its notes as a draft.

- **The rehearsal's reset recipe and its checks**: repo-tasks' `contributing/release-flow.md`,
  "Rehearsing a release on a throwaway repository".
- **The proposal comment, the kinds of description, the folded sections**: the pr-scribe and
  release-herald skills in agent-skills.
- **Publishing the draft**: `owner-backlog` in herdr-tsukimori's plans, kept in the plans store.

Not migrated: the word counts of each round, which only led to the limits the skills now check.
