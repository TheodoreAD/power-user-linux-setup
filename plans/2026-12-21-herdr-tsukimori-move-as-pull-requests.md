---
status: planned
updated: 2026-12-21
---

# Moving the Herdr mods to herdr-tsukimori, replayed as pull requests

Nothing in this plan is implemented. The user's instruction: "don't implement anything, just plan
for now. when we're done we'll start a clean session."

## What the user asked for

The user, 2026-12-21, after being asked whether to create the repo public or private:

> would it make sense to keep pulling in commit history, sanitize if necessary (although I don't
> think there's anything sensitive to remove), then create many PRs along the way with meaningful
> commit bundles to simulate the evolution, even if the software isn't tested after each PR, as long
> as it all makes sense. this was tested as it evolved, so it shouldn't be rubbish. i don't care if
> the PRs are very close together when you end up doing this, we just need the PR descriptions and
> squash commits to work well, and then we can do releases. we should also figure out how releases
> work with the herdr auto detection/enrollment. the ci pipelines should be minimal, in the sense we
> want something but not blocking things, until we get towards the final state of today's code and
> introduce all the strict stuff. the repo can be public from the get-go, since we would be
> sanitizing things as we go. push back if any of this conflicts, and grill me for more before
> starting. also, don't implement anything, just plan for now. when we're done we'll start a clean
> session. make sure there are no leftover implementation tasks before the move that would affect
> quality gates.

And earlier the same day: "i'd like to simulate the whole pr flow with the new herdr repo so we can
also dogfood that into the pr window, which i plan to have as a major feature. maybe we'll have prs
even in the left hand side panel." The name is `herdr-tsukimori`. Look at hekate for the
pull-request flow ("actually don't do the move yet, look at hekate or whichever repo we started
using pull requests with").

## What was found (read-only, 2026-12-21)

- **The history to bring.** 178 of this repo's 1,561 commits touch the paths that would move, from
  2026-11-27 on. Most are mixed commits, so a path filter keeps only their Herdr part.
- **`git filter-repo` is not installed.** It has to be declared in `setup.toml` (a `uv-tool` entry,
  then `inv python.install-tools`), not installed by hand.
- **Author identities: nothing to rewrite.** All 244 commits that would move (178 touching the code,
  tests and docs, and the 15 Herdr plans' commits besides) are authored and committed with the
  GitHub noreply address, and none has a Gmail address in its message or in the tree. The repo as a
  whole has 1,139 older commits with a personal address, all before 2026-11-08; every repo switched
  to noreply on 2026-11-25. The user's decision, 2026-12-21: "the gmail address is not an issue ...
  we aren't going to try to sanitize the past, since my address is already out on the internet from
  various other sites anyway". So **the old history of this repo and the others is left as it is**,
  and the move needs no mailmap; the scan only asserts that the moved history has none.
- **The files that would move are clean of** the OS username, the computer name, a Gmail address and
  the real name (tree and commit messages). Home paths found are test fixtures (`/home/test`,
  `/home/tester`, `C:\Users\someone`). The GitHub login appears in URLs, which is public by nature.
- **Five private repos of the user's are named** in plans and docs that would move (13, 7, 6, 6 and
  3 files). Naming a private repo in a public one is a decision, not an accident; see question 4.
- **hekate's pull-request flow** (private repo, read 2026-12-21): default branch `develop`, released
  trunk `main`; features squash-merged by PR (merge commits and rebase off, head branch deleted); CI
  on `pull_request` and push to `main` only; the security audit is its own workflow that calls
  repo-tasks' reusable one, pinned to a commit; zizmor and actionlint lint the workflows; no
  dependabot. Branch protection could not be read there (a private repo on a free plan gets HTTP
  403), so the rules are habit, not enforced. The tasks that drive it are repo-tasks'
  `gitflow.feature-start/finish`. Written up in the `herdr-mods-taudelta` skill,
  `references/publishing-and-ecosystem.md`.
- **How Herdr finds a mods repo** (its installed guide, app 0.1.21): a public GitHub repo with the
  topic `herdr-mod` (or `herdr-layout`) appears at herdr.dev/mods "within the hour". Each folder
  carries a `RECIPE.md` and a `preview.png`. An installing agent reads every file, tells the person
  about network, `exec`/`hc` and out-of-folder reads, copies without overwriting, and never updates
  it later. There is no documented version or release channel for a mod; a layout records
  `cloned_from: {name,
  version}`.
- **What the ecosystem looks like**: the repos on GitHub tagged `herdr-mod` all use `main` as the
  default branch and mostly MIT; there is a curated `awesome-herdr` index, a plausible second place
  to be listed.
- **repo-tasks has no JavaScript test task.** `javascript.install`, `js_check` and `js_apply` cover
  Biome and `tsc`; the mod tests run today through a pytest wrapper in this repo
  (`tests/unit/test_herdr_mods.py`). A JavaScript-first repo needs its own answer.

## Where this conflicts, and what is recommended

1. **Default branch.** hekate's default is `develop`. Herdr's install path, and the catalogue, read
   the default branch, so a person adding `herdr.dev/mods/<owner>/herdr-tsukimori` would get
   whatever is on `develop`. Recommended: **`main` is the default and is what gets released; PRs
   squash into it** (trunk-based, repo-tasks' `trunkflow.cut` for releases), or gitflow with `main`
   still the default and every PR opened with `--base develop`. Trunk-based is simpler for a repo
   this size and removes a merge step that carries nothing. The replay is the same either way.
2. **Public from the start vs. the catalogue.** Public is fine, and gives branch protection and free
   CI. But the topic `herdr-mod` is what lists it, so **add the topic last**, when the final state
   and its recipes are in, never during the replay: half-evolved states must not be listed or
   installed.
3. **"Not tested after each PR" vs. the quality rules.** Acceptable for the replay, with two
   conditions. The squash commit still has to say what it is (see "Pull request descriptions"), and
   the final state has to pass the whole strict gate before the repo is announced. Intermediate
   states are labelled as replayed history in the first PR's description, so nobody reads them as
   releases.
4. **Dates.** A squash commit gets the merge date, not the original ones, and a PR's creation time
   is now. The replay will not look like three weeks of work in the PR window; the original dates
   survive only in the per-PR commits (kept on the branch, visible in the PR). The user said this
   does not matter.
5. **Minimal CI, then strict.** Agreed, with a cost: the strict tools (Biome, `tsc --checkJs` strict
   list, zizmor, the security audit, pinned actions) come on in one late PR, and a repo at that
   moment is judged against rules its early history never met. Fine, but the final PR must land
   green, and the order is: non-blocking checks first (informational, `continue-on-error`), blocking
   last.
6. **The private repo names are a history problem, not a tip problem** (the Gmail address is
   settled, see above). A fix to the current files does not change what a clone holds, so if any
   name is to go, the extraction rewrites it (`filter-repo --replace-text`, or dropping a plan file)
   and the scan runs over the result before the first push, not after.
7. **A machine-setup dependency in the other direction.** This repo's `inv herdr.install-mods`
   deploys the mods from `config/herdr-app/mods`. After the move it has to take them from the new
   repo at a pinned tag (`setup.toml` already pins clones to reviewed commits for the upstream
   mods). Order matters: the new repo must have a tag with the final state before anything is
   deleted here.

## Must be finished before the move (anything that would change a quality gate)

The point of the user's last sentence: the replay ends at "today's code" plus whatever is landed
first, so unfinished work either gets in before the move or is written down as an issue of the new
repo.

- [ ] The no-shell plan (`plans/2026-12-21-herdr-no-shell-launches.md`): steps 2 to 5 (poll gating
      on Herdr's agent status, registry match by folder, native `unlink`) and the same transcript
      reader in `herdr-sessions` (it still starts shell commands). Or descope them to issues, in
      writing.
- [ ] The module-structure review (step 4 of `plans/2026-12-21-herdr-tests-structure-and-move.md`),
      so the layout of `core`/`flows`/`views`/`shared` is the one the new repo starts its life with.
- [ ] The integration tier for `herdr-sessions`, and a test that builds a mod from its `RECIPE.md`'s
      checks ("Done when") if that is feasible, since the recipe is the second install path.
- [ ] The History tab's listing (`history.js`), the one remaining shell launch on a path that needs
      file times (decide: keep, or sort without times).
- [ ] What replaces the Python wrappers that bind the JavaScript to this repo's pytest
      (`test_herdr_mods.py`, `test_js.py`, `test_session_panel_ui.py`): a JavaScript test task in
      repo-tasks, or an `npm test`. See question 3.
- [ ] `RECIPE.md` and `preview.png` for every mod and layout that is to be listed (six parts each;
      what each runs and reads, listed exactly), a README, a licence, third-party notices for any
      art or fonts that are not ours (check the creature font and icons).
- [ ] The docs in `docs/herdr.md` and `contributing/session-panel.md` absorbed into the skills or
      the new repo's README, as the user asked ("the docs ... should generally end up absorbed into
      skills"), and the AGENTS.md rule about not looking at the user's other sessions removed (the
      user said it no longer applies).
- [ ] Plans retired or carried over: the 15 Herdr plans here, per plan-conveyor (each either
      migrated to the new repo's `plans/` after the sanitising pass, or retired with its content
      placed).
- [ ] Dropped, not blocking: xdist for the agent-skills suite (measured 2026-12-21: slower than
      serial and two tests collided on `git config`); its time is mostly git processes. A durations
      run is the next step if it is worth doing.

## The work, in order (all to be done in the clean session)

1. **Decisions.** The questions below, answered.
2. **Extraction, local only.** Install `git-filter-repo` through `setup.toml`. Clone this repo to a
   scratch directory (never filter in place). Filter to the Herdr paths (the moved set is listed in
   the decisions), rename paths to the new layout, `--replace-text` for any private repo name that
   is to go (to a shape: "a private sibling repo"), drop what is not to move. Keep each original
   commit message: they already carry the body and trailers the commit rules require.
3. **Scan before anything leaves the machine.** `plans.py scan --mode history` over the extracted
   repo, plus a count-only grep for the OS username, the computer name, Gmail, the real name, home
   paths and the private repo names (patterns built from the environment, not typed into a file).
   Show the user the result before step 5.
4. **Bundle.** Group the filtered history into pull requests by topic and time (target 25 to 40,
   each a coherent step: setup and seeding, the first mods, shared code, the Python port, the
   session panel pieces, tests, each plan's work). Produce a table (bundle, commits, title) for the
   user to edit before any PR exists.
5. **Create the repo** `TheodoreAD/herdr-tsukimori`, public, default branch `main`, squash-merge
   only with the squash message set to the PR title and body (so a PR description with trailers
   becomes the commit), head branches deleted on merge, no topic yet, a licence. Branch protection
   (a PR is required, force pushes off, the final required check) is switched on **after** the
   replay, not during.
6. **Replay.** For each bundle: a branch with that bundle's commits on top of `main`, a PR with a
   description in the form below, then a squash merge. Scripted; one task, saved with the extraction
   notes, not a throwaway. Open each PR as the real tooling would (repo-tasks'
   `gitflow.feature-finish` in PR mode, or `gh pr create`), so the PR window has realistic data.
7. **CI, in two layers.** Layer one, from the first PR: one minimal workflow, informational only
   (Node tests and Biome, `continue-on-error`), `permissions: contents: read`, least privilege, so
   the PR shows checks without blocking. Layer two, in the last PRs: the strict gate as blocking,
   the security workflow (repo-tasks' reusable audit pinned to a commit, plus a JavaScript
   dependency audit), zizmor and actionlint, pinned actions, branch protection on, then Dependabot
   reconsidered for a repo that takes pull requests. The tool survey (Snyk's free tier and others)
   is the security plan's job, not this one's.
8. **Releases and Herdr.** Decide the version scheme; cut the first release from the final state;
   write the README's install line (the person asks their agent to add the mod from
   `herdr.dev/mods/...`); check by following the guide's own install steps in a scratch app home
   (`HERDR_APP_HOME`); **then** add the topic `herdr-mod` (and `herdr-layout` for the layout), and
   watch for the listing; consider a PR to `awesome-herdr`. How a tag relates to the catalogue is
   not documented; find out by doing it once and record it in the skill.
9. **Close the loop here.** `inv herdr.install-mods` takes the tsukimori mods from the new repo at a
   pinned tag; delete the moved files and tests from this repo in their own commits; retire plans;
   update AGENTS.md and docs; the skill gets what was learned.

## Pull request descriptions (so the squash commits are good)

The squash commit is the PR title and body, so the body is the commit message and follows the commit
rules: first what changed, named the way a reader would search for it; then what it is for, what it
beat and what it cost; then the trailers on single lines (`Co-Authored-By`, `Plan:`, `Verified:`,
`Not-verified:`, `Rejected:`). A bundle's body is assembled from its commits' messages, not
invented. The first PR says the history that follows is replayed from another repo, which is why
dates and sizes look the way they do.

## Questions for the user (to settle before step 2)

1. Default branch and flow: `main` default with trunk-based PRs (recommended), or gitflow with
   `develop` as hekate has it?
2. ~~The Gmail address~~ Settled by the user: the past is not sanitised, in the old repos or the new
   one (and the moved history has none anyway). The private repo names stay a question for the new
   repo only (see 4).
3. How the new repo runs its tests and gate: a repo-tasks consumer with a new JavaScript test task
   in repo-tasks (family convention, needs the user's approval to change repo-tasks), or `npm`
   scripts only?
4. Which of the five private repo names may stay by name in the public repo, if any.
5. How many pull requests, and who names the bundles: automatic proposal for the user to edit
   (recommended), or the user's own grouping.
6. Licence for the new repo, and whether the art (creatures, icons, fonts) is all ours.
7. Is the replay to include the 15 Herdr plans, or only code, tests and docs?
