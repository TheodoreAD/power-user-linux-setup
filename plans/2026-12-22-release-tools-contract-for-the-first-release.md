---
status: in-progress
updated: 2026-12-22
---

# Release tools contract for the first release

## Context

The contract between repo-tasks' gitflow tasks and the two skills they call, for phase A of
`plans/2026-12-22-finish-the-skills-then-herdr-then-hand-over-to-herdr-tsukimori.md`. This is the
master copy; each repository's brief in the plans store carries the same text. The sessions,
rehearsals and decisions of the effort are recorded under Progress.

<!-- contract:begin -->

## The contract (version 1, 2026-12-22)

Three programs take part in a gitflow release: `gitflow.*` (repo-tasks), `pr_scribe.py` and
`herald.py` (both agent-skills). This section is the same text in every brief. Only the driver
changes it: a session that needs it changed says so to the driver and doesn't work around it.

### Who provides what, and the order

1. **agent-skills provides** the commands in "What the skills provide". They are merged first.
2. **repo-tasks uses them** as "What the gitflow tasks do" says. It can be built at the same time
   against a fake script, because names, flags and exit codes are fixed here.
3. **herdr-tsukimori uses both**, and changes nothing in either.
4. **The driver rehearses** ("The rehearsal") after both have merged, and each finding goes back to
   its owner.

### Exit codes, the same everywhere

- **0**: done, or nothing to do.
- **1**: it ran, and a person or an agent has to act; every finding is printed, one line each.
- **2** (skills only): it could not run (wrong arguments, no pull request, the host refused), with
  one line on stderr.
- A `gitflow.*` task that refuses exits **1** with the reason and the recovery command, and no
  traceback.

### What the skills provide

Paths are `<skill>/scripts/<script>`. Every command runs from the repository's clone and takes
`--repo` as today (`pr_scribe.py --repo X <command>`, `herald.py <command> --repo X`).

- **`pr_scribe.py describe --base B --head H [--title T] [--kind K] --out F`** (exists; extended).
  - `K` is `auto` or one of `feature`, `back-merge`, `release`, `hotfix`, `revert`,
    `dependency-bump`, `regeneration`. `auto` reads the head: `sync/*`, `release/*`, `hotfix/*`,
    `revert-*`, `dependabot/*` and `renovate/*`; anything else is `feature`. `release` implies
    `--rollup`, which stays.
  - The kind is shown on the description's first visible line and stored in `prs:data`.
  - **A `back-merge` description passes `check` exactly as written, always**: no `<TODO>` may be
    left, also when no commit in the range has a `Co-Authored-By:`, when a surface name differs,
    when the merge conflicted, and when the target is an open release branch. It claims nothing that
    has not happened: CI has not run yet when it is written.
- **`pr_scribe.py seal F`** and **`check F`** (exist). `seal` re-reads the head, so a description
  written before a last commit is correct again after it.
- **`pr_scribe.py refresh N`** (new). Brings pull request N's description up to its current head:
  re-derives every computed part, keeps the author's words, edits the pull request only when
  something changed. Exit 0 when current or updated and `check` passes; 1 when the computed parts
  were updated but the author's words need work; 2 when N is closed or merged, or its description is
  not pr-scribe's.
- **`pr_scribe.py merge N`** (exists). The merge commit's subject for a `release/*`, `hotfix/*` or
  `sync/*` head is the pull request's title plus `(#N)`.
- **`herald.py collect --proposed VERSION --head BRANCH [--previous TAG] [--pulls-repo SLUG]`**
  (new). Collects for a release that has no tag, from the previous release (or the first commit) to
  the pushed branch. Prints the draft's path, as `collect --tag` does. `--pulls-repo` reads the pull
  requests from another repository that holds the same commits; only a rehearsal needs it.
- **`herald.py propose --pr N --notes-file F`** (new). Checks F, then creates or updates in place
  the one proposal comment on N, found by a hidden marker and never by its title. Visible title:
  `Release notes proposal for vX.Y.Z`, with the head and, in a candidate cycle, the candidate it was
  drafted at. 1 when `check` finds errors (nothing is posted); 2 when N is merged or closed, because
  the comment is frozen then.
- **`herald.py propose --pr N --refresh`** (new). Re-collects at N's current head and rewrites the
  computed parts (ranked changelog, data block, head and candidate), keeping the author's words. 0
  when current, updated, or N has no proposal; 1 when the words miss something now in the range,
  naming it; 2 as above.
- **`herald.py publish --tag T --notes-from-pr N`** (new; instead of `--notes-file`). The draft
  release's body is the proposal without its marker and title, with links pointing at the tag.
  Collects for T itself when nothing is cached. A draft unless `--live`, as today.
- **Size**: a proposal over the host's comment limit (65,536 characters) is shortened from the least
  important end of the ranking and says what it left out. It is never cut mid-text.

### What the gitflow tasks do

- **Finding the scripts**: `REPO_TASKS_PR_SCRIBE` and `REPO_TASKS_RELEASE_HERALD` (a script's path)
  if set, else the repository's `.agents/skills/` and `.claude/skills/`, else the same two under the
  home directory. Run with `sys.executable`. **Neither skill is a requirement**: without it a task
  does what it does today and prints one line saying what was skipped.
- **`release-finish` / `hotfix-finish --body-file F`**: after dropping the candidate suffix, when F
  is a pr-scribe description (it starts with `<!-- prs:v`), `seal F` and `check F` before opening; a
  failed check stops before the push. When the branch already has an open pull request it updates
  that one and marks it ready.
- **`release-candidate --open-pr [--title T] [--body-file F]`** (new, opt-in): opens the pull
  request as a **draft** for the candidate cycle, so each candidate's description and proposal have
  a home. `merge` refuses a draft, so a candidate can't be merged.
- **`release-candidate`**, when its branch has an open pull request, runs both refreshes after its
  push. A refresh's 1 or 2 is printed as a next step and never fails the task: the tag is already
  public.
- **`gitflow.release-push`** (new): pushes the current `release/*` or `hotfix/*` branch and does the
  same refreshes.
- **`release-finalize` / `hotfix-finalize`**: after building `sync/<tag>`,
  `describe --kind back-merge --base
  origin/<target> --head sync/<tag> --title "Merge <tag> into <target>"`,
  `check`, and open the pull request with it. The title is that one with or without the skill. If
  describe or check fails, the pull request still opens with today's one-line body and the next step
  names the command that repairs it, because the tag is public. The last steps printed are the
  sync's merge command and `herald.py publish --tag <tag> --notes-from-pr <N>`; it creates no
  release itself.
- **`--help`** prints help and runs nothing, for every task.

### The rehearsal: what proves they fit

Run by the driver on the reused throwaway repository, reset first, with the installed skills updated
and repo-tasks taken at the exact commit under test.

- **Happy path**: `release-start --bump minor`; `describe` and `release-finish --body-file`;
  `collect --proposed` and `propose`; `pr_scribe.py merge`; `release-finalize`; `pr_scribe.py merge`
  of the sync; `publish --notes-from-pr`. Passes when the release description is under about 500
  visible words, the proposal reads as the release a user will see, the sync merges through
  pr-scribe with no hand edit and the subject `Merge v0.1.0 into develop (#N)`, the draft's body is
  the proposal, and `semver.verify` passes on both branches.
- **Unhappy paths, once each, every one ending in a printed recovery that works**:
  1. A sync that conflicts: the recovery works, and the description's residue shows how it was
     resolved.
  2. A candidate cycle (`rc1`, `rc2`): the proposal and description follow each candidate, then
     freeze at the merge.
  3. A hotfix while a release is open: the sync goes into the release branch.
  4. An abandoned release branch: the next `release-start` works after following what is printed.
  5. `release-finalize` before the merge: refused, nothing tagged.
  6. A squash-merged release: refused, nothing tagged.

<!-- contract:end -->

## Progress

**Sessions** (all new, Opus 5.6 on high):

- `agent-skills-release-tools`, `3b930860-3e70-47aa-a26a-56cb942cb2fd`: started 2026-12-22, running.
- `repo-tasks-release-tools`, `a58c4bb1-4657-4e78-93a5-5fc9d3cb07cf`: started 2026-12-22, everything
  in its brief merged (`1a968f6`).
- `herdr-tsukimori-first-release`: started 2026-12-22 with the skill's `sessions.py`, in a tab of
  the repository's space; it works in a scratch clone.
- The session that wrote the plans ("Herdr tsukimori move") is not listed, so it can't be asked.
- "Herdr agent orchestration plan" is told at each milestone and gives no approvals.

**Merged and read by the driver**:

- agent-skills `de80f04`: a back merge's description passes `check` as `describe` wrote it.
- repo-tasks `84fb3e4`: `*-finalize` describes the sync through pr-scribe and prints the merge and
  publish commands. `f52e120`: `--help` never runs a task, refusals exit 1 without a traceback.

**Rehearsals** (on the reused repository, reset by the recipe in
`plans/2026-12-22-herdr-tsukimori-first-release.md`):

- **Round 2, 2026-12-22, the sync piece** (agent-skills `633048a`, repo-tasks `84fb3e4`): passed.
  `release-finalize` wrote and checked the sync's description, `pr_scribe.py merge 46 --wait 600`
  took it with no hand edit, the merge commit reads `Merge v0.1.0 into develop (#46)`, and
  `semver.verify` passes on both branches. The release pull request itself was merged plainly, since
  its description and proposal are later pieces. `release-finalize` before the merge refused and
  tagged nothing, but in a traceback (fixed since in `f52e120`).

- **Round 3, the unhappy paths** (repo-tasks `f52e120`): the hotfix went into the open release
  branch and left its candidate version alone; a squash-merged release was refused with nothing
  tagged. Two failed and went back to repo-tasks: an abandoned release branch stopped the next
  `release-start` with git's own error, and the recovery printed for a conflicting sync left
  `develop` on the released version.
- **Round 4, the whole flow** (repo-tasks `79e85da`, agent-skills `4a59d06`): the happy path passed
  from `release-start` to the draft release, whose body is the proposal with its links moved to the
  tag. The abandoned branch now gets both ways out printed, and giving it up works. The candidate
  cycle passed: `release-candidate --open-pr` opened a draft, both refreshes followed a pushed fix,
  a second candidate and `release-finish`, and `propose` refused after the merge. Found: repo-tasks
  warned at 971 words where pr-scribe counts 505, because it counted the member list (fixed in
  `1a968f6`); release-herald listed the sync's own commits as changes of the second release (sent to
  agent-skills).
- **Round 5, the two recoveries again** (repo-tasks `b58e794`, agent-skills `3953b34`): both passed,
  followed as printed. After a squash-merged release: revert on `main`, `release-finish`, a merge
  commit, `release-finalize`. After a conflicting sync: settle it by hand, run `release-finalize`
  again, and `develop` ends on the next development version; the description's residue names the
  file and the side kept.

The limit of about 500 visible words leaves out a release's one-line-per-member list, as `check`
does: for herdr-tsukimori's 39 pull requests it is 283 without the list and about 750 with it.

**Phase B is done**: the review's eight findings are fixed (`45fc967`, `9a72817`, `083f1ec`,
`0f49d85`, `366a839`, `f7edd52`, `64049bd`) and the mods are loaded in the running app without
errors.

- **Round 6, the last commits** (repo-tasks `1a968f6`, agent-skills `7aaaaaf`): the happy path
  passed whole, with no hand edit. The release description has 273 words beside its list, the
  draft's body is the proposal, and both branches verify. A second release with one direct commit
  then listed that commit alone: no sync commits (`a8b7a70`), and its declared impact counts in the
  description too (`eee8a94`). repo-tasks moved on to `8fb17e1` since, which changes one message and
  holds the rehearsal recipe in its `contributing/release-flow.md`.

**Phase A is done**, 2026-12-22. Not proven anywhere: a dependency bump opened by a real bot.

**Phase C runs**: the session `herdr-tsukimori-first-release` started from its brief on 2026-12-22.
It carries the eleven commits, moves the pin, adds the security workflow and makes the documentation
true for that repository (it still named this one's installer). Then it waits for the driver's go:
the driver compares both trees and reads the diffs before the release is cut.

**Next here** (C3): `inv herdr.install-mods` takes the mods and the layout from a clone of
herdr-tsukimori at `v0.1.0`; then the moved files and their tests go, each in its own commit.

- [DECISION: the briefs stay in the plans store for the whole job and are never absorbed, so the
  driver can keep them current; each session keeps progress in a plan of its own. (2026-12-22)]
- [DECISION: a pull request for the candidate cycle is opt-in (`release-candidate --open-pr`, a
  draft), because `release-finish` opens it only after the candidate suffix is gone, which would
  leave no place for a proposal per candidate. The default flow is unchanged. (2026-12-22)]
- [DECISION: no repo-tasks release is cut in this job. The rehearsal and herdr-tsukimori pin a
  commit; tagging a new repo-tasks version is on the owner's list. (2026-12-22)]

## Open questions

## Recommended direction

Change the contract here first, then every brief, then tell each session affected.

## Migrated to

Fulfilled by all three sides, and proven by six rehearsals and the real release.

- **The gitflow tasks' half**: repo-tasks' `contributing/release-flow.md` and `git-operations.md`.
- **The commands and exit codes of the skills**: `pr_scribe.py --help`, `herald.py --help` and the
  two skills' pages in agent-skills.
- **The rehearsal and its unhappy paths**: `release-flow.md`, the same section as the reset recipe.
- **What still isn't proven**, a dependency bump opened by a real bot: agent-skills'
  `plans/2026-12-22-pr-scribe-further-kinds.md`.

Not migrated: which session did what, which the history of the three repositories shows.
