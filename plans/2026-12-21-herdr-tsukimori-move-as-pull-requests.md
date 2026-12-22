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
- **Private repos named in what would move: three, in few places.** An earlier count in this plan
  ("13, 7, 6, 6 and 3 files") was wrong: it counted the whole `plans/` folder. Counted over only the
  code, tests, docs and the 15 Herdr plans: `ataraxia` in 2 plans (a pixel-art inspiration; one is
  today's tests plan), `nexus` in 3 plans (where a finding was raised), `hekate` in 1 plan (today's,
  as the source of the PR flow). `freshful-polite-mcp` and `ingesta` appear in none. In commit
  messages of those paths: 1 mention of `ataraxia`, 1 of `hekate`. With plans retired first (below)
  most of these go away on their own; the rest is two commit messages and a few sentences.
- **What herdr.dev actually records** (read from its public pages, 2026-12-21). One catalogue entry
  per mod folder, named `<owner>/<repo>--<folder>` (a repo with many mods is many entries). An entry
  shows the recipe's description, the owner, **"Updated <date>"**, a link to `RECIPE.md` and the
  files, and one install instruction: "Read ~/.config/herdr-app/AGENTS.md, then add this mod:
  herdr.dev/mods/<owner>/<name>". No version, tag or release is shown, so Herdr does not honour
  releases as far as the page says. It warns the person that agents read every file, that mods
  "aren't reviewed by Herdr" and to "check what it runs and which keys it changes". The only way to
  pin is a GitHub folder URL with a tag in it (`.../tree/<tag>/mods/<name>`), which the guide allows
  ("or a folder on GitHub").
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

## The extraction scan, run 2026-12-21 (scratch clone only, nothing created or pushed)

`git-filter-repo` through `uvx` (ephemeral; the `setup.toml` declaration the plan asks for is still
to add, and native Windows runs none of PULSE's packages), over a `--no-local` clone, keeping the
400 paths that exist at the tip under `config/herdr-app/`, `tests/herdr_mods*/`,
`tests/herdr_panel/`, `tests/unit/test_herdr*.py`, `test_js.py`, `test_session_panel_ui.py`,
`tasks/herdr*.py`, `tasks/creature_font.py`, `tasks/js.py`, and the three Herdr docs. Paths were
**not** renamed: the new layout is for the bundle table. Result: **174 commits** (175 after the
later rounds; 33 bundles, below) (2026-11-27 to 2026-12-21), 1.65 MiB packed. Nothing under `plans/`
moves, so the private repo names, which lived only in plans, are absent; the `--replace-text` rule
found nothing to rewrite (the filtered tip is the same commit with and without it).

- `plans.py scan --mode history` and `--mode tree`: 0 hits, with secret patterns.
- A count-only scan built from this machine (OS username, computer name, real name, every
  non-noreply email and its local part, real home paths, the private repo names) over the tree,
  every message, every added line and every identity: 0 everywhere except the author and committer
  **name** below. Positive control: the same filter plus the Herdr plans finds the private names (5
  files, 2 messages, 13 commits' diffs), so the scan can see them.
- Home paths in the tree are all fixtures (`/home/tester`, `C:\Users\someone`, `/home/dev`...). The
  GitHub login appears once, in `docs/herdr.md`, in URLs.
- Every author and committer email is the GitHub noreply address.
- **Every commit carries the real name as author and committer name** (348 identity lines), paired
  with the noreply address. The earlier finding covered the email only.
- [DECISION: Rewrite to the GitHub login, in the extraction (a --name-callback) and from now on
  everywhere: the global git user.name here is the login (2026-12-21; reverted 2026-12-22, see the
  decision on the author name below), and the win-configs README bootstrap defaults to it (commit
  30529b5). Published history of other repos is left as it is. Re-run on a fresh clone gave 174
  commits, all 348 identity lines the login with the noreply address, and 0 hits for the real name.
  (decided 2026-12-21)]
  - The question as it stood: leave the author name as it is, as "past history is not sanitised"
    would say, or rewrite it to the GitHub login in the same extraction (a `--name-callback`, free
    now and impossible after the first push)?
- [DECISION: Our code and icons are ours; one file is a derivative. Icons: 68 of the 69 SVGs match
  nothing among 22,041 third-party SVGs on this machine, and none of 68 shares geometry with any of
  the 1,284 SVGs in `munza/herdr-mods` (the sidebar commit says "icons/ are original 16px strokes").
  Code: against the two upstream mods they replace, 15 of 694 substantive lines of the sidebar and 3
  of 293 of the toolbar are shared, and the ones inspected are `git rev-parse` and `rev-list`
  invocations, one builder idiom and two sort-option entries, so API usage and not copying. The
  derivative is `layouts/estro.json`: 12 values changed and 25 added against upstream's
  `estro/layouts/estro.json` (commit `35425e6`, 2026-11-26), which is Apache-2.0 with a `NOTICE`
  file, Copyright 2026 Tawsif Aqib. It needs a notice (draft below). `layouts/estro-issues.svg` is
  not upstream's (upstream uses `mods/branch-issue/icons/issue.svg`); an earlier note here called it
  identical to a third-party file, and that match was our own deployed copy. The font is built by
  `tasks/creature_font.py`. Lucide, Tabler, Feather and Octicons were not among the files compared.
  (decided 2026-12-21)]
  - The question as it stood: where do the roughly 70 SVG icons under the three mods' `icons/` come
    from, and under what licence? Their names (`grip-vertical`, `panel-right`, `pull-request`) read
    like a public icon set. The font `tsukimori-spirits.ttf` is built by `tasks/creature_font.py`,
    so it is ours.

### Third-party notice for the Estro layout (draft for the new repo's `THIRD-PARTY-NOTICES.md`)

> **Estro layout**: `layouts/estro.json` is derived from `estro/layouts/estro.json` in
> <https://github.com/munza/herdr-mods> (commit `35425e6`), Copyright 2026 Tawsif Aqib, licensed
> under the Apache License, Version 2.0 (the full text is in `LICENSES/Apache-2.0.txt`). **This copy
> has been changed**: the sidebar and tab-bar slots point to `tsukimori-sidebar` and
> `tsukimori-toolbar` instead of `better-sidebar` and `better-tabs`, the sidebar footer is its own
> block, a forest slot and a Session panel button are added, the issues button uses
> `layouts/estro-issues.svg` and the `issues` mod, and the status line is a row. The upstream notice
> reads, in part: "Herdr Mods — Better Changes, Better Files, Better Sidebar, Better Tabs, Branch
> PR, and Branch Issue. Copyright 2026 Tawsif Aqib." That layout was itself cloned from Herdr
> Desktop's `main` layout, <https://github.com/herdrdev/herdr-app>, Apache License 2.0. The mods the
> layout names are installed from their own repositories at pinned commits and are not redistributed
> here.

Apache-2.0 section 4 asks for four things: a copy of the licence, a prominent notice on each changed
file, the upstream attribution notices that pertain to the derivative, and the licence kept on the
original parts. A JSON layout has no comment syntax, so the notice sits in this file and in the
README next to the layout's entry; whether that counts as "prominent" is the one judgement call.

- [DECISION: Keep `layouts/estro.json` and ship it with the notice above. A rewrite was weighed and
  not taken: against an upstream layout 9 in 10 of whose values ours repeats, a rewrite that keeps
  the arrangement is plausibly still a derivative, one that does not changes the look in use today,
  the mods and the layout agree on node ids (`panel-body`, `sidebar-footer`, the node the toggle
  hides) that nothing in the gate checks and only the running window shows, and the installer seeds
  the layout once, so a rewrite would reach only a fresh install. The saving was one notice file.
  (decided 2026-12-21)]

## The bundle table, draft of 2026-12-21 (to edit before any pull request exists)

The 174 commits of the extraction (paths not yet renamed, authors rewritten to the login) in 32
consecutive bundles, by topic with the time window as tie-breaker, each title read against the lines
its commits change (six titles were corrected after that read, and the last column is what it
showed). Consecutive because a replay cannot reorder: a later commit builds on an earlier one. Each
row becomes one pull request into `develop`, squash-merged, with a description sealed by the
pr-scribe skill and marked as replayed history.

| **#** | **Dates**                | **Commits** | **Title**                                                              | **Where the lines are**                                | **First commit** |
| ----- | ------------------------ | ----------- | ---------------------------------------------------------------------- | ------------------------------------------------------ | ---------------- |
| 1     | 2026-11-27               | 3           | Seed Herdr's settings; install the Estro layout and mods from pins     | layouts 47%, tasks 27%                                 | `45187df`        |
| 2     | 2026-11-28               | 3           | herdr-sessions: save every two minutes, restore from the palette       | herdr-sessions 62%, tasks 17%                          | `9097b52`        |
| 3     | 2026-11-28 to 2026-11-30 | 5           | docs/herdr.md for Linux and Windows; Restore once after a boot         | docs 92%, herdr-sessions 5%                            | `6b880d7`        |
| 4     | 2026-12-19               | 3           | session-panel: the session timeline, and a Session button in Estro     | session-panel 84%, docs 9%                             | `2e7c659`        |
| 5     | 2026-12-19 to 2026-12-20 | 12          | session-panel: a Plans tab with Start, ready and waiting plans         | session-panel 85%, docs 12%                            | `3dd10b5`        |
| 6     | 2026-12-20               | 3           | Sidebar patches: projects, panels kept by folder, renamable headers    | tasks 38%, tests:unit 38%                              | `889286c`        |
| 7     | 2026-12-20               | 4           | The forest: themes, pixel forest, spirit font, animated agent states   | app-config 43%, tasks 22%                              | `3e6d4d3`        |
| 8     | 2026-12-20               | 5           | Spirit polish, token use in the timeline, LF line endings for patches  | app-config 45%, session-panel 14%                      | `0bd3444`        |
| 9     | 2026-12-20               | 3           | Tooling: run a mod headless, reload one, picture a part of the window  | tasks 42%, tests:herdr_panel 36%                       | `c828a27`        |
| 10    | 2026-12-20               | 6           | session-panel: the timeline as cards with an explorer, a seed spirit   | session-panel 75%, tests:unit 15%                      | `c87aba2`        |
| 11    | 2026-12-20               | 10          | session-panel: commands as steps, subagents, replies first             | session-panel 72%, tests:unit 16%                      | `a888c36`        |
| 12    | 2026-12-20               | 7           | session-panel: a turn's cost as a growing creature; status facts       | session-panel 80%, tests:unit 9%                       | `48a859f`        |
| 13    | 2026-12-20               | 3           | Upstream mods at a reviewed commit; herdr-sessions names tabs          | docs 56%, herdr-sessions 26%                           | `61e3820`        |
| 14    | 2026-12-20               | 7           | session-panel: header pills, headed turns, level glyphs and spacing    | session-panel 82%, docs 13%                            | `d8c7048`        |
| 15    | 2026-12-20               | 9           | session-panel: replies flow from prompts; a longer creature ladder     | session-panel 82%, docs 8%                             | `d54edf5`        |
| 16    | 2026-12-20               | 7           | Creatures redrawn larger; nine forest animals that sleep and wake      | app-config 76%, tests:unit 10%                         | `a71795e`        |
| 17    | 2026-12-20               | 5           | Rename mononoke to tsukimori; fireflies and kodama in the forest       | tsukimori-forest 80%, themes 8%                        | `61da90a`        |
| 18    | 2026-12-20 to 2026-12-21 | 6           | A JavaScript gate: Biome, JSDoc types and tsc from a lockfile          | app-config 91%, session-panel 6%                       | `da19b7b`        |
| 19    | 2026-12-21               | 5           | Forest sprites step at 550 ms; the JavaScript gate becomes repo-tasks' | tsukimori-forest 57%, tests:unit 18%                   | `770363d`        |
| 20    | 2026-12-21               | 6           | session-panel: the shell-command core in JS, held to Python by goldens | tests:herdr_mods 96%, session-panel 4%                 | `2b3c728`        |
| 21    | 2026-12-21               | 9 (1 merge) | herdr-sessions: the JavaScript port, with no Python helper             | tests:herdr_mods 89%, herdr-sessions 10%               | `1ee3b6d`        |
| 22    | 2026-12-21               | 2           | Shared modules: one source, a synced copy in each mod, with a gate     | herdr-sessions 35%, shared 26%                         | `62effad`        |
| 23    | 2026-12-21               | 8 (1 merge) | tsukimori-toolbar replaces upstream Better Tabs                        | tests:herdr_mods 72%, tsukimori-toolbar 26%            | `365bce5`        |
| 24    | 2026-12-21               | 7 (1 merge) | session-panel data layer in JavaScript; the sidebar core beside it     | session-panel 40%, tests:herdr_mods 27%                | `4208b11`        |
| 25    | 2026-12-21               | 6 (1 merge) | tsukimori-sidebar replaces upstream Better Sidebar                     | tsukimori-sidebar 65%, tests:herdr_mods 30%            | `8555f12`        |
| 26    | 2026-12-21               | 8           | Parse transcripts in slices that pause before the engine's limit       | session-panel 30%, tests:herdr_mods 26%                | `d0199c9`        |
| 27    | 2026-12-21               | 2           | Docs: mod work moves into the herdr-mods skill; old patch history goes | docs 67%, contributing 33%                             | `aa0ebe0`        |
| 28    | 2026-12-21               | 9           | session-panel: read via herdr-core with a line cursor, stay on screen  | session-panel 44%, tests:herdr_mods 40%                | `614374f`        |
| 29    | 2026-12-21               | 2           | Docs: the keep, cut and add decisions get a home in contributing/      | contributing 96%, docs 2%                              | `05f8eab`        |
| 30    | 2026-12-21               | 3           | Tests: architecture rules once, one view harness, integration tier     | tests:herdr_mods 80%, tests:herdr_mods_integration 19% | `a35a379`        |
| 31    | 2026-12-21               | 4           | No shell: the engine's fs, a shared append reader, a line-cursor namer | herdr-sessions 34%, session-panel 25%                  | `13c9c38`        |
| 32    | 2026-12-21               | 2           | Tests: herdr-sessions over real files; mods checked by herdr-app       | tests:herdr_mods_integration 82%, tests:unit 18%       | `3b83f86`        |
| 33    | 2026-12-21               | 1           | tsukimori-sidebar: sessions under a space take one indent              | tsukimori-sidebar 100%                                 | `693d773`        |

- **Sizes** run from 2 to 12 commits (bundle 5, the Plans tab, is the biggest). Merge them or split
  them by moving a start hash; nothing else changes.
- **Four commits are merges** (bundles 21, 23, 24, 25: the feature branches of the JavaScript
  ports). A squash replay cannot carry a merge commit, and does not need to: the branch's own
  commits are already in the bundle, in order.
- **The hashes belong to the scratch clone.** They are stable while only new commits are added at
  the end, and all change at the layout rename or if the path list or the name callback changes, so
  the bundles are anchored by title and position and the hashes are re-read then.
- **Dates.** A squash commit gets the merge date. Each description states the original dates (a
  range per row above), since the history of "when" is otherwise lost.
- **Reviewer's skip list, from the last column.** Bundle 18 is mostly a lockfile and a reformat;
  bundles 20, 21, 23, 24 and 25 are mostly golden files under `tests/herdr_mods/`, which the
  description says to skip with the command that regenerates them. Three bundles are mostly tooling
  and tests (6, 9, 30) and one is docs (3, 27, 29).
- [DECISION: The scaffolding is not a bundle. The repository starts with one **seed commit on
  `main`** carrying the licence, a README stub, `.gitattributes`, `.gitignore` and `SECURITY.md`;
  `develop` is cut from it; the 32 bundles are pull requests into `develop`; and three more follow
  them: the README and docs, a minimal CI (non-blocking first), and the strict gate (blocking last),
  as the "minimal CI, then strict" decision already says. The release PR then carries the final
  state into `main`. "The first mod" needs no decision: it is `herdr-sessions`, bundle 2, since
  history says so. (decided 2026-12-21, by the recommended direction and awaiting the user's veto)]

## Rehearsal of the replay on two throwaway repositories, 2026-12-22

All 32 bundles were replayed as squash-merged pull requests into a `develop` cut from a seed commit
on `main`, once in each of two public throwaway repositories (pr-scribe's
`--synthetic --from-commits`, `describe`, `seal`, `check`, `open`, `merge`), a script outside the
repo doing the cherry-picks. The second run is the clean one: 32 squash commits on `develop`, no
merge commits, the tree equal to the extraction's tip except the four seed files, about 70 API
calls, the core rate limit at 4927 of 5000 afterwards. What it found, each of which changes the real
replay:

- **A title is at most 72 characters, and 25 of the 32 were longer.** They are shortened in the
  table above; the detail belongs in the summary.
- **A `Plan:` trailer names a plan the new repository does not track**, because plans do not move,
  and the check refuses it. The replay drops the line from each description's trailers; the old
  history still carries it.
- **A bare `Co-Authored-By: Claude <noreply@anthropic.com>` is refused** (no model or version). The
  replay drops those and, when none is left, signs with the model that runs it.
- **A bundle holding a merged feature branch (21, 23, 24, 25) cannot be cherry-picked in order**:
  its side commits clash with the mainline commits replayed before it (add/add, and modify/delete in
  24). The fallback keeps every commit's message and ends with one commit that sets the tree to the
  original merge result. **That commit must keep the seed files**: the first version reset to the
  extraction's tree and deleted `LICENSE`, `README.md`, `.gitattributes` and `.gitignore` in bundle
  21, and its own "tree matches" check agreed because it compared against a tree that never had
  them. The check is now "the tree differs from the original only by the seed files, and every seed
  file is still there": the second half is needed because a file missing from both sides leaves no
  diff, which a test proves by removing the line that restores them.
- **`--from-commits` makes unreadable descriptions**: it pastes every commit body into the summary,
  and bundle 21 came out at 413 lines. The squash message already carries the bodies for an agent
  reading `git log`; the description a reviewer opens needs a short summary instead.
- **With no workflow in the repository, `merge` says so and merges on the description alone.** That
  is right for the replay and wrong the day the minimal CI exists, so the replay runs before it.

[DECISION: The real replay writes a short summary by hand for each bundle (a paragraph of what it
adds, why it is a stretch of its own), and the squash message is that summary plus a dated list of
the replayed commits' subjects. **The commit bodies are not kept in the squash**: they stay in this
repository's history, which the earlier text here said the squash would carry. Measured on the third
rehearsal, 33 descriptions are 193 to 915 visible words, median 342, where the pasted-bodies version
was 135 to 406 lines and up to 2,650 words. The summaries are `scripts/herdr_bundle_summaries.json`.
(recommended 2026-12-22, awaiting the user's veto: the user asked for descriptions short enough to
review, and did not say what happens to the commit bodies)]

The script is `scripts/herdr_replay.py`, with `tests/unit/test_herdr_replay.py`, and is deleted with
the move like `scripts/herdr_extract.py`. It reads this table for the titles and first commits, so
the table stays the one source; `--check` validates titles and boundaries and writes nothing;
`--setup` makes the seed commit (`--seed-dir` takes the real files); the git half is tested offline
and the publishing half is the rehearsed pr-scribe calls. The hand-written summaries are wired in
(`--summaries`).

The two throwaway repositories stay public, with the 32 replayed pull requests each (the first also
holds the earlier trial's), and one unpublished draft release in the first. The token cannot delete
a repository, so removing them is the owner's.

## CI, protection and release rehearsed, 2026-12-22

In the second throwaway repository, after the 32 bundles: a minimal CI and a release guard added as
a pull request, branch protection on both branches, then four release pull requests. What it found:

- **A workflow runs on the pull request that adds it** (`pull_request` reads the merge ref), so the
  CI pull request is its own first test. A green `check` took 5 s.
- **`merge` does what the plan needs.** It refused a red check (`checks failed on <sha>: check`,
  exit 2), and with a running check it printed "waiting on check" and merged after 26 to 30 s.
- **The guard works**: a pull request into `main` from an ordinary branch showed
  `mergeable=MERGEABLE state=BLOCKED` with the guard red; one from `release/*` merged.
- **A squash-merged release breaks the next one.** The squash commit on `main` is not an ancestor of
  `develop`, so the merge base stays the seed commit and release 0.2.0 came out `CONFLICTING`
  (`DIRTY`) as soon as `develop` touched a file `main` already held. A plain back-merge of `main`
  into `develop` conflicts for the same reason; only `git merge -s ours origin/main` (keep
  `develop`'s tree, record `main` as a parent) worked, and it is a pull request of its own after
  every release.
- **A release merged with a merge commit needs none of that.** Release 0.2.1 merged with
  `gh pr merge --merge`, `develop` ended 0 ahead and 1 behind with equal trees, and the next release
  pull request was `MERGEABLE`.
- **Strict "require branches to be up to date" on `main` leaves that next release `BEHIND`**, since
  `main` holds the previous merge commit. Require the checks on `main` without `strict`; the release
  branch is the state that `develop`'s checks already ran on.
- **A rollup description grows with every bundle.** 36 pull requests made 599 lines and 35 KiB
  against GitHub's 65,536-character body limit, and the real repository adds three pull requests
  before its first release. Not a problem for the first release, a limit to watch.
- **Head branches pile up** (49 remote branches after the replay) until "automatically delete head
  branches" is on, and `release/0.1.0` was still there after its merge with it on.
- **The seed's `.gitattributes` earns its place**: the CRLF check passed on a Windows checkout only
  because `* text=auto eol=lf` normalises on commit.
- **Name the guard job `guard`.** Its required-check context is the job's name, and the rehearsal's
  was a sentence.

## The third rehearsal, and the real run, 2026-12-22

A third throwaway repository took the whole path as it should go: 33 bundles replayed with the
hand-written summaries (all 33 trees equal the extraction's plus the seed, 193 to 915 visible words
a description), then the pull requests the replay does not hold, branch protection, a release and
its notes. The real repository, `TheodoreAD/herdr-tsukimori`, then took the replay. What it changed:

- **The extraction dropped three tags and the replay stopped fetching them.** `git filter-repo`
  keeps the source's tags, here three `vYYYY.MM.DD` promotions of `stable`; a fetch from a path
  follows them, and repo-tasks then read the newest as the latest release of the new repository
  (`develop holds 0.1.0.dev0, which is not above v2026.12.14`).
- **A merge can fail on a pull ref GitHub has not made yet**
  (`couldn't find remote ref
  pull/1/head`): the replay retries that one message six times.
- **The new repository could not import the old one.** `tasks/herdr.py` and four tests imported this
  repository's `deploy`, `util` and `cli`. The first pull request after the replay makes it stand on
  repo-tasks: `tasks/` is the invoke root, `tasks/deploy.py` is a 40-line copy of what the mods
  need, installing upstream mods stays here (it is machine setup), `js.py` and its namespace test
  are gone, `pull-types` moved into `herdr`. 885 JavaScript tests and 75 Python tests pass.
- **Real Linux CI found three repo-tasks defects no Windows run could**: an unquoted
  `--format=%(refname)` (bash rejects it, cmd does not), `semver.verify --branch` in a pull
  request's detached checkout, and temporary bump configs that bump-my-version 1.8 resolves against
  their own directory. All fixed there with tests, and the lock now follows what consumers resolve.
- **`protect.apply` and `protect.status` exist** (repo-tasks) and did on a real repository what the
  JSON recipe did by hand: two rulesets after two runs, a direct push to `develop` refused, a
  feature into `main` BLOCKED by the guard.
- **A release through the gitflow tasks, end to end**: `release-start --bump minor`,
  `release-finish`, the release pull request merged with a merge commit, `release-finalize` (tag
  `v0.1.0` on that merge commit), the sync pull request merged with a merge commit, `develop` back
  on `0.2.0.dev0` and `main` an ancestor of it. `semver.verify` passes on every branch in CI.
- **release-herald and a first release**: it needs `--previous` (the root commit works). Filed with
  the other findings in the agent-skills plans, not changed here.

The pull requests after the replay, in order, each with its own description and the gate green:
standing on repo-tasks (27 files), the informational CI, the guard, the blocking CI with the version
rules, then `AGENTS.md`.

**Where the real run stands (2026-12-22).** `TheodoreAD/herdr-tsukimori` is public with the 33
replayed pull requests merged (34 commits on `develop`, every tree equal to the extraction plus the
seed, no tags, no topics, history scan 0 hits), then the five pull requests above (#34 to #38, 39
commits on `develop` in all, none a merge commit), pinned to the repo-tasks `v0.15.0` tag, which was
released for the purpose (the GitHub release is a draft). `protect.apply --model gitflow` ran on it
and `protect.status` reports the rulesets as wanted (two rulesets; merge, squash and no rebase;
branches deleted on merge). CI is green on Linux, and `check` and `guard` are the required checks.
No release has been cut in it: the first, `v0.1.0`, waits for the owner, as do the topics.

[DECISION: **A commit may carry the owner's name; the email stays the noreply address.** GitHub
gives a squash commit the author name of the account profile, not the login, so all 33 squash
commits of the replay, those of every throwaway repository and those of the gitflow twin's pull
requests carry the owner's real name. The extraction had rewritten it to the login and the squash
undid that; `gh pr merge` can set the author **email** only. The owner (2026-12-22): "I don't mind
my name being on the commits, since it's been on my profile for a long time probably ... the email
part was more important to prevent spam". So the 33 commits stay as they are, the post-replay pull
requests go on, and the earlier line above that made the login the global git name is reverted: this
machine's global `user.name` is the profile name again (read from `gh api user`, never written into
a repo), and win-configs' README bootstrap derives it that way again. The Linux machine's name lives
in its local `identity.toml`, not in any repository. To see the names in a clone:
`git log --format=%an origin/develop | sort | uniq -c`.]

**Not done, on purpose:** the layout still has the old paths (`config/herdr-app/...`); the rename is
its own pull request. `docs/herdr.md` and the two `contributing/` pages still speak as this
repository. No topic is on the repository. This repository's `inv herdr.install-mods` still installs
the mods from its own `config/herdr-app/mods`, so nothing here is deleted until the new repository
has a tag and this takes the mods from it. [DECISION: The new repository uses repo-tasks' gitflow
and trunkflow as they stand, with one change where they do not make sense: release and hotfix pull
requests into `main` are merged with a merge commit and every other pull request is squashed. The
repository allows both methods and a ruleset limits each branch to its own: `allowed_merge_methods`
of `["squash"]` on `develop` and `["merge"]` on `main`, which a throwaway repository confirmed (a
merge commit into `develop` and a squash into `main` were both refused by the host). `main` requires
its checks without `strict`. (the owner, 2026-12-22: "use gitflow and trunkflow as we've already
worked out in repo-tasks, unless something there doesn't make sense")]

Why the one change: a local lab of release strategies (filed as a plan for repo-tasks, with the
table) shows a squash-merged release leaves the next release conflicting, `sync/<tag>` repairs that
only while `develop` has not re-edited the same lines, and on a first release into a nearly empty
`main` it conflicts on every file; a merge commit is clean in every case. The private repository
that uses repo-tasks' gitflow has never released, so none of this had run for real.

`pr-scribe merge` only squashes, so a `--method merge` is owed to it, and repo-tasks' `*_finalize`
should notice a squashed release; both are filed as plans for those repositories.

**Corrected 2026-12-22, after repo-tasks built it and ran it against real git:** the `["squash"]`
ruleset on `develop` above is wrong. The pull request that syncs a release back into `develop`
(`sync/<tag>`) has to be a merge commit too: squashed, `main` never becomes an ancestor of
`develop`, and the next release conflicts on its version line (repo-tasks now refuses to start a
release from a `develop` that does not contain `main`, and says so). A ruleset matches the target
branch and not the head, so `develop` has to allow both methods: **`["squash", "merge"]` on
`develop`, `["merge"]` on `main`**, and whoever merges picks a merge commit for a `sync/*` head and
a squash for a feature. `pr-scribe merge` is owed the head-based pick, not only a flag. The replay's
own pull requests are unaffected (a replay has no sync), and the first release's sync is merged by
hand with `gh pr merge --merge`. repo-tasks' `contributing/git-operations.md` has the commands and
the ruleset JSON.

## Close-out, 2026-12-22

The owner (2026-12-22): "clean up everything you can after this large effort, put my actions as
backlog. you may solve anything you like from this session in the other repos. investigate anything
unclear and settle it. don't try to correct minor committed mistakes ... continue with the herdr
plans that need no input." What that settled:

- **The owner's actions are the backlog** in `plans/2026-12-22-herdr-move-owner-backlog.md`: the
  first release, the topics, the default branch, deleting the throwaway repositories, the Linux
  machine.
- **repo-tasks:** the gitflow and trunkflow plan is retired (its rationale was already in
  `contributing/`; the lab's table and the two rejected syncs were the one part that was not, and
  went into `release-flow.md`). The unexplained deletion in the plans store was that plan's
  absorption copy, the repo holds the plan, and the removal is committed. The test that failed on
  this machine (`test_set_dev_exactly_at_a_tag_is_that_release`) failed because `write_text` made a
  CRLF file that `set_dev` rewrote as LF; the test now writes LF.
- **agent-skills:** pr-scribe's `merge` takes the method from the head (`release/*`, `hotfix/*` and
  `sync/*` by merge commit, the rest squashed) and waits for a pull ref GitHub has not made yet. The
  other filed plans (release-herald's first release and ranked changelog, pr-scribe's length budget)
  carry open design questions and stay filed; they are not built.
- **The real `herdr-app check` of every deployed mod passes**, here and in the new repository's
  clone (`tests/unit/test_herdr_deployed_mods.py`, 5 passed, none skipped; `herdr-app` is installed
  on this machine). The replay's one "not verified" is closed. The deploy-and-check and the
  `herdr-sessions` integration tests that `plans/2026-12-21-herdr-tests-structure-and-move.md` lists
  as still to do already exist; what is left there is the headless render as a gate test, the
  `/code-review high` of the result and the CI security audit.
- **The mods exist in two repositories until the installer switches.** [DECISION: mod work stays in
  this repository until the switch (the owner, 2026-12-22: "we only work here for now, i'm only
  working on some reserach in the other repo"). Changes made here are carried into `herdr-tsukimori`
  before `v0.1.0`.]
- **Plans for the new repository are routed to the central store**, as decided on 2026-12-21 (see
  "Questions settled"); plan-conveyor's config now records it
  (`repos.personal/herdr-tsukimori =
  store`), so `where` no longer asks.

**Later the same day**, so a fresh session starts from the plan and not from the transcript:

- **Where things are.** The new repository's working clone is `~/projects/personal/herdr-tsukimori`
  on `develop` (the owner has it open as a Herdr space with Claude running in it: do not reset or
  switch it from another session). `main` there holds only the seed commit. 39 pull requests are
  merged and none is open; CI (`check`) and the guard are green and required. Its `AGENTS.md`
  carries the rules.
- **Issue forms** (`bug`, `idea`, `question`, blank issues off) landed as #39. They take effect on
  the default branch, which is still `main`; the default-branch question is in the backlog plan.
- **pr-scribe now writes the names that moved as one bullet per file**, names inline, and 16 merged
  descriptions were re-sealed that way with `pr_scribe.py update` (897 to 448 words for the
  largest). Descriptions written from now on use it; the squash commit messages were not touched.
- **agent-skills** (pr-scribe `merge` method, length warnings at 150 and 500 words, private
  `package.json` names, compact names; release-herald's per-file rule and error message) is pushed
  and installed on this machine through `npx skills update -g -y`. What the filed plans did not
  build is listed at the end of each:
  `plans/2026-12-22-pr-scribe-short-descriptions-and-folded-empty-sections.md` and
  `2026-12-22-release-herald-ranked-changelog-and-data-block.md` in the agent-skills store folder.
- **repo-tasks `v0.15.0`** is tagged and published; the new repository pins it.
- **The first release is its own plan:** `plans/2026-12-22-herdr-tsukimori-first-release.md` (a
  rehearsal on a throwaway repository first, iterating on the skills as needed, then the real one on
  the owner's go), with two plans in the agent-skills store folder behind it: a release pull request
  that carries a proposal of the release notes, and pull request formats by the intent of the merge
  (back merge, release, hotfix, revert and the rest).
- **What a next session here can do without asking the owner**: the headless render as a gate test,
  a `/code-review high` of the mods, the CI security audit
  (`plans/2026-12-21-herdr-tests-structure-and-move.md` steps 3, 7 and 8). Whatever it changes in a
  mod it carries into `herdr-tsukimori` before `v0.1.0`.
- **Not mine, left alone**: `docs/configuration.md`, `docs/updating.md`, the `2026-09-07` agents-md
  plan, `pyproject.toml` and `plans/2026-12-21-scoop-vs-self-updating-installers.md` are uncommitted
  in this repository and belong to another session.

## Plans named in the replayed history, 2026-12-22

The owner's rule: a plan is not mentioned in a commit unless the repository tracks it. The new
repository tracks none. In the extraction, 82 of 174 commits carry a `Plan:` trailer, 19 prose lines
name `plans/<file>.md` (`plans/` was mentioned in 86 messages in all), across 15 distinct plans of
which 9 are already deleted from the source repository. The replay already drops the trailer from
each description. The squash commits still carry the prose, and the tree has a few: three
`os-commands.js` comments and one line of `contributing/herdr-keep-cut-add.md`.

[DECISION: The extraction rewrites it out: a `Plan:` trailer line is removed from every message, and
a prose `plans/<file>.md` becomes "a plan of the repository this was extracted from". This is done
in the same re-extraction as the layout rename, since the hashes change then anyway, and the three
comments and the one doc line are reworded in a pull request of the new repository. (the owner,
2026-12-22: "the plans we use should not be mentioned in the commits unless they are in the repo")]

How a plan that gets deleted is cited, whether a repository should name its work tracker in a
setting, and whether plans need an id: not decided here, filed as its own design for `agent-skills`
(`work-tracker-references-and-retired-plans`).

## Where this conflicts, and what is recommended

1. **Default branch: not decided; the user asked for a proper think.** The user's reasoning: if
   Herdr always takes the latest `main` and ignores releases, then `main` must be sacred, and every
   merge to it should be a release, unless something can make Herdr take only the latest tag; if
   not, work on `develop` until a release is decided. Nothing found makes Herdr take a tag (see
   "What herdr.dev actually records"), so the premise holds. The two models that satisfy it:
   - **A. `main` is the default and is only ever a release; `develop` is where PRs land.** A merge
     into `main` is a release by construction (one merge, one tag, one GitHub Release), so "a
     release for every `main` merge" is free. repo-tasks already has
     `gitflow.release-start/finish/finalize` and `hotfix-*`. Costs, and what answers each: (1)
     GitHub opens pull requests against the default branch, so a PR must be opened with
     `--base develop`: the tasks do that, a template says so, and a small workflow fails any PR into
     `main` whose head is not a `release/*` or `hotfix/*` branch; (2) "Fixes #n" only closes an
     issue when it merges into the default branch, so issues close at the release (which is when a
     user can have the fix), by the release PR body listing them; (3) Dependabot and scanners look
     at the default branch, so Dependabot is pointed at `develop` (`target-branch`) and the scanning
     workflows run on both; (4) a visitor browsing GitHub sees the last release, so the README says
     development happens on `develop`; (5) a hotfix branches from `main`, merges to `main`, and is
     back-merged to `develop` (tasks exist). None of these is a blocker; (1) is the one that needs
     the guard, because it fails silently otherwise.
   - **B. Trunk-based: PRs squash into `main`, a tag and a GitHub Release on every merge.** Simplest
     history and no guard, but `main` is then where work happens, so it is only sacred if every
     merge is strictly gated, the batch-and-decide release the user described is gone (each merge
     ships to whoever asks Herdr next), and the replay must not auto-release dozens of half-evolved
     states.
   - **Recommendation: A.** It matches what the user said they want (work on `develop` until a
     release is decided), makes `main` literally the published state, and leaves the replay
     untouched: PRs go into `develop`, `main` stays at the first commit, and one release PR carries
     the final state. To confirm before step 5: whether the catalogue's "Updated" date moves with
     pushes to `develop` (it should not if it follows the default branch); watch it once the topic
     is on.
2. **Public from the start vs. the catalogue.** Public is fine, and gives branch protection and free
   CI. But the topic `herdr-mod` is what lists it, so **add the topic last**, when the final state
   and its recipes are in, never during the replay: half-evolved states must not be listed or
   installed.
   - [DECISION: The repository never gets the topic `herdr-mod` or `herdr-layout`, and is never
     submitted or registered anywhere Herdr scrapes, until the owner says they are very satisfied
     with it. A first release, a finished README and green CI are not that signal. Every step that
     reaches the topic, in this plan or a later one, waits for that word. (the owner, 2026-12-22:
     "not add the tags that make herdr scrape and enroll the repo until we are very satisfied with
     it")]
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

## What the user decided (2026-12-21)

- **Test runner: a repo-tasks consumer, and repo-tasks gets a JavaScript test task.** "i'd like repo
  tasks to be equipped with absolutely everything needed as it has for python, it should be
  'batteries included', so we minimize the amount of custom scripting code in each repo." Approval
  to plan the change; implementing it in repo-tasks is its own release (v0.14) in the clean session.
- **Contribution policy, in the README from the first commit.** "most people will contribute by
  asking things in the github issues that we implement/respond to with agents ... i don't want to
  review code, and all the proposals need to go through my private skills/plans/other knowledge
  infrastructure." Nobody minds invoke. See "Contributing by issue" for what has to be true to do
  this safely.
- **A site built with Zensical**, drawing on this repo's docs site and the `repo-pitch` skill, which
  gets improved while the site is built. "come up with everything the site should have based on the
  notion we are making the best UX possible for a full-agentic dev approach."
- **Keyboard shortcuts** for the mods: "we also need to think about keyboard shortcuts for our
  stuff, i completely forgot about that."
- **Plans: retire what can be retired before the move**, as a separate pass ("we should retire
  anything we can for cleanliness before the move, on a separate note").
- **Private repo names: rewrite them** (leaning), which of them is now a short list (see above).
- **Past history is not sanitised** (the old Gmail address; settled above).
- **The repo is public from the start.** Branch model: the user asked for a proper think; the
  analysis and the recommendation (A) are item 1 under "Where this conflicts".

## Must be finished before the move (anything that would change a quality gate)

The point of the user's instruction: the replay ends at "today's code" plus whatever is landed
first, so unfinished work either lands before the move or is written down as an issue of the new
repo.

- [x] **repo-tasks, batteries included for JavaScript**, released as v0.14.0 and in use here on
      2026-12-21 (`javascript.test`, `coverage`, `lock-check`, `audit`, `versioned` roots; leftovers
      in repo-tasks' `plans/2026-12-21-javascript-batteries-follow-ups.md`; the pytest wrapper
      `test_herdr_mods.py` is deleted). What was asked for (a repo-tasks release the new repo's gate
      depends on, so it comes first): a `javascript.test` task (`node --test` over the declared test
      directories, a slow-file report), its gate step, coverage (Node's built-in), a dependency
      audit (npm's audit or OSV against `package-lock.json`, the JavaScript counterpart of
      `uv audit
      --locked`), a lockfile-in-sync check, an install check, version bump and tag
      for a `package.json` repo in `gitflow` and `trunkflow`, the docs tasks it already has. What
      stays Herdr-specific and therefore local to the new repo, as a thin `tasks/herdr.py`:
      `herdr-app
      check`, syncing the shared modules, the outline and the screenshot, and
      deploying into an app home. Needs the user's go-ahead at the time to change repo-tasks.
- [x] The no-shell plan, done and retired 2026-12-21: native `unlink`/`mkdir` and the shared
      line-cursor reader in `herdr-sessions` are built; a shell starts only for a transcript over 64
      MB, for the process table on a cache miss, and for `hc connect`. Measured in the app: one
      PowerShell launch a minute while the panel is visible, where it was 41 a poll. Poll gating,
      `hcCall` and the requests to Herdr are not done, with reasons, in
      `plans/2026-12-21-herdr-no-shell-leftovers.md`.
- [x] The module-structure review (step 4 of `plans/2026-12-21-herdr-tests-structure-and-move.md`),
      so the layout of `core`/`flows`/`views`/`shared` is the one the new repo starts its life with.
      Done 2026-12-21: the four architecture tests are one `support/architecture.js`, the sidebar
      and toolbar view harness is one `support/view-world.js` with one `gpui-kit` stand-in, and the
      14.5 s real-`hc` test is the integration tier (`tests/herdr_mods_integration/`). The two Host
      fakes stay, decided: `memory-files.js` is the model of `hc` that the unit tests read through,
      checked against the real program by the panel's integration test (its `SHAPES` block), and
      `tests/herdr_panel/session-host.mjs` is already a Host over real files for the headless run.
- [~] The integration tier for `herdr-sessions` is built
  (`tests/herdr_mods_integration/
      herdr-sessions/`, real files, real `hc`, the real shell
  above 64 MB), and a gate test loads each own mod deployed into a scratch app home with the real
  `herdr-app check` (`tests/unit/test_herdr_deployed_mods.py`). Left: a test that builds a mod from
  its `RECIPE.md`'s checks ("Done when") if that is feasible, since the recipe is the second install
  path; it waits for the recipes to exist.
- [x] The History tab's listing: removed 2026-12-21 (nothing drew it, and file times are the one
      thing a mod cannot get without a launch); `core/history.js` stays for the tab.
- [ ] The Python wrappers that bind the JavaScript to this repo's pytest (`test_herdr_mods.py`,
      `test_js.py`, `test_session_panel_ui.py`) are replaced by the repo-tasks tasks above, in the
      new repo's gate; here they stay until the files are deleted.
- [ ] A **capability manifest** per mod, checked by a test (see "Contributing by issue" and the
      security notes), and `RECIPE.md` and `preview.png` for every mod and layout that is to be
      listed (six parts each; what each runs, reads and binds, listed exactly), a README, a licence,
      third-party notices for any art or fonts that are not ours (check the creature font and
      icons).
- [ ] The keyboard-shortcut scheme designed (see below), since the recipes must say which keys a mod
      changes and the catalogue asks people to check exactly that.
- [ ] The docs in `docs/herdr.md` and `contributing/session-panel.md` absorbed into the skills or
      the new repo's README and site, as the user asked ("the docs ... should generally end up
      absorbed into skills"), and the AGENTS.md rule about not looking at the user's other sessions
      removed (the user said it no longer applies).
- [x] **The plan-retirement pass**, done 2026-12-21: five landed plans retired (their open checks
      are in `plans/2026-12-21-herdr-deploy-and-look.md`, their rationale in
      `contributing/herdr-keep-cut-add.md` and `docs/herdr.md`);
      `plans/2026-12-21-herdr-helpers-javascript-port.md` retires when the no-shell work deletes
      `shared/os-commands.js` (three comments cite its probe table); the setup-shape plan and five
      ideas stay open and go to the plans store at the move. The original wording: (separate commit
      series, before extraction). The 15 Herdr plans are 8 `idea`, 5 `in-progress` and 3 `planned`
      (this plan and the two measuring plans among them). Each is retired per plan-conveyor with its
      content placed (skill, docs, or the new repo's issues), or kept open. Why keep plans out of
      the new repo at all: its proposals are meant to go through the user's private plans
      infrastructure, a public `plans/` folder would carry working notes and names that the
      extraction then has to clean, and a plan's add-and-retire pair is churn in a replayed history.
      Recommended: the new repo has **no `plans/` folder**; the few plans still open after the pass
      are routed to the private plans store for that repo (plan-conveyor supports a repo that cannot
      hold `plans/`), and extraction lists only the paths that exist at the tip, so retired plans
      are left out of the filtered history.
- [ ] Dropped, not blocking: xdist for the agent-skills suite (measured 2026-12-21: slower than
      serial, two tests collided on `git config`); its time is `git` processes in the plan-store and
      plan-sync tests, which a durations run showed at 4 to 11 s each.

## Work packages that came with the answers

### Contributing by issue (README, SECURITY.md, issue forms)

The README says from the first commit: contributions are requests in GitHub issues, answered and
implemented by agents under the owner's private planning; pull requests from outside are not
reviewed as code and are closed or used as a specification; the maintainer does not read diffs. That
is a legitimate policy and it has one serious consequence to design for:

- **Prompt injection.** An issue is text from a stranger that an agent with write access will read.
  So: an agent never acts on an issue until the owner has labelled it (a label only the owner can
  apply is the gate), treats its text as data (never as commands to run), runs without secrets in
  its environment, cannot merge, and every change still passes the strict gate. Written in
  SECURITY.md and in the policy.
- **"I do not read code" needs a backstop that is not reading.** The mods are "trusted JavaScript
  with command and network access" and Herdr does not review them. So a **capability manifest** is
  checked mechanically: each mod declares what it may run (`exec`/`hc` and which programs), read
  (which folders), reach over the network, and bind (keys); a static check fails the build when the
  code uses a capability that is not declared (a new `exec` call, a new import of `fetch`, a path
  outside the declared folders). That is what lets an installing agent, and a person, trust the list
  in the recipe, and it is the most credible thing the repo can show.
- **Issue forms** (bug, idea, question), with the fields an agent needs and a person does not mind
  giving: the mod, Herdr app and core versions, the OS, the output of `herdr-app status`.

### The site (Zensical, GitHub Pages)

Built from the same sources as the repo, with generated pages checked for drift
(`docs.generate-check`), so it cannot go stale. What it holds, for an agent-first workflow:

1. **Home**: the pitch (the `repo-pitch` skill), a screenshot, and the install instruction as one
   copyable line: "Read ~/.config/herdr-app/AGENTS.md, then add this mod: herdr.dev/mods/...".
2. **Gallery**: each mod and layout with its preview, what you see, how each agent status looks.
3. **Install, update, remove, pin**: the prompts to give an agent, including pinning to a tag with a
   GitHub folder URL, since Herdr itself never updates a copied mod.
4. **Trust**: per mod, a table generated from the capability manifest (runs, reads, network, keys),
   the audit results and dates, the dependency lock and SBOM, how to verify (`herdr-app check`), how
   to rebuild from the recipe.
5. **Keyboard shortcuts**: generated from the shipped `keys.json`, with the conflicts against
   Herdr's defaults checked and shown, and how to merge them.
6. **Ask for something**: how issues work, what the labels mean, what is answered by whom.
7. **For agents**: a page per mod in plain Markdown, `llms.txt` and `llms-full.txt`, a
   machine-readable index (`mods.json`: mods, versions, capabilities, keys, the Herdr versions each
   was tested on), stable URLs.
8. **Compatibility**: tested Herdr app and core versions, Windows, Linux and macOS status, with what
   was verified and what was not.
9. **Releases and changelog**: generated from the squash commits and PR descriptions.
10. **Performance**: the launches-per-poll and open-a-row numbers, and why they matter on Windows.
11. **Troubleshooting**: the failures that say nothing, in a user's words.
12. **Roadmap**: the PR window as the next major feature, and what is planned.
13. **Policy pages**: contributing, security reporting, licence and third-party notices.

The `repo-pitch` skill is improved while doing this (what a project page and README must carry for
an agent reader), which is also the first user of the skill's own guidance.

### Keyboard shortcuts

What Herdr does: `keys.json` has sections (`global`, `terminal`, `layout:<name>`, others), an action
is `command` or `command:arg`, and a mod ships the keys it expects in its own `keys.json`, which the
person's agent merges, asking before replacing a key the person uses. Herdr's defaults and the
user's own already take `alt-1..9`, `alt-h/j/k/l`, `alt-shift-h/j/k/l`, `ctrl-1..9`,
`ctrl-shift-b/n/t/k/p/o/e/w`, `alt-up/down`, `ctrl-tab` and more. Plan: inventory every command each
mod exposes (the toolbar's `next-panel`, `previous-panel`, `button:*`, the session panel's actions,
the sidebar's), propose one scheme (a modifier family that Herdr does not use, the same shape on
Windows and macOS), ship it as a `keys.json` per mod and a `layout:estro` section, add palette
entries (`mod.json` `palette`) for what has no key, test that no shipped key collides with Herdr's
own defaults (read from the installed `keys.json`), and list them on the site and in each recipe's
"Watch out".

## Work package: PR descriptions and release notes as a skill with code behind it

**Widened 2026-12-21:** the user asked for the whole path from commit message to release, over
gitflow and trunkflow, with the gate, CI and merge, cached as Markdown, for corporate use and later
Jira and mail. That is `plans/2026-12-21-source-control-workflow-skills-and-library.md` **in
agent-skills**, where the user told the work to move ("feel free to move the plans and development
to agent-skill ... for the pr and release and commit skills"); it owns the design and the staging.
Two corrections to what follows: release notes are an extension of `release-herald` (which already
collects PRs and artifacts), so no `release.notes` task is added to repo-tasks; and this package is
its first slice, not a separate skill.

The user, 2026-12-21: "the point is to have many prs, both small and large, so we can test our skill
at writing pr descriptions and commit messages and titles that help make git history awesome for
agents." The audience is "not me, but some agent or human reviewer that needs to make sure
everything makes sense and not review things that would just waste time", and "usable in a very
serious setting, like an enterprise with high value customers where the scrutiny is high". It
becomes "an optional part of the gating and push process we have with our skills in general, perhaps
linked to repo tasks, but not necessarily." Approval given: "modify any repo you need from here to
get to your goals" (repo-tasks and agent-skills included). "We'll have to talk a lot more about
this", so this section is the start of that conversation, not its end.

**What a description holds, in this order** (the user's list, plus what a serious reviewer needs):

1. **Summary**: what changed and why, in the words a reader would search for.
2. **Breaking changes**: explicit, with "None" written out when there are none, and the semver level
   the change implies.
3. **Configuration changes and user actions**: required, then recommended; what a consumer does on
   their side, in order, and how to roll back.
4. **What the reviewer should look for, and what they can skip**: risk hotspots (a new capability, a
   permission or key change, deleted tests, a large generated diff) first; formatting-only, lockfile
   and generated files named as safe to skip, with the command that regenerates them.
5. **A table of what changed**, one row per kind, with files and lines: **business logic** (code,
   and comments or docs separately), **infra and deploy** (containers, manifests), **scripts and
   tasks**, **CI**, **generated code and docs**, **tests**, **configuration and data**,
   **dependencies and lockfiles**; each split by **shipped** (reaches a consumer) against **dev-time
   or CI-time**. More categories as the repos need them.
6. **Verification**: what was run and what was not, never claimed beyond what ran.
7. **Trailers** in the commit rules' form (`Co-Authored-By`, `Plan`, `Verified`, `Not-verified`,
   `Rejected`), and a **machine-readable block** (a fenced JSON or YAML section) carrying the same
   facts for agents: impact level, breaking items, config keys touched, categories and counts.

**What the code does and what the agent writes.** The deterministic parts are computed, so they are
never wrong or forgotten: the change table from the diff and per-repo path rules (a small config in
the repo, with sensible defaults); detection of candidates for breaking changes (a removed or
renamed export, mod or layout name, shared-state key, command or setting, a changed default key
binding, a bumped minimum Herdr version, a changed schema) and for configuration changes; the
hotspots; the semver level. The agent writes the summary, the reasons, the user actions and the
reviewer notes, **and the code checks the result**: every section present, "None" stated, the
declared impact not lower than the detected one (a removed public name with "not breaking" fails),
the table totals equal to the diff, trailers on one line. A checker is the gate; a generator is a
convenience.

**Where it lives.** A skill in `agent-skills` (name in the family's style) with its Python under the
skill's `scripts/`, plus thin wrappers in repo-tasks (`pr.describe`, `pr.check`, `release.notes`) so
a repo gets it from the shared composite and writes no scripting of its own. Optional by design: a
repo opts in in `repo-tasks.toml`; the checker can run as a step of the push process the skills
already define, and in CI as a check on the pull request.

**Squash message.** The PR description is the source of truth, but a `git log` read by an agent
should not carry tables. So the merge task (`gh pr merge --squash` with an explicit subject and body
file) writes the **commit-worthy subset** (summary, breaking changes, configuration and actions,
trailers) and the full description stays on the PR. This refines "squash message = PR title and
body" in the order of work: the repo's squash default is the PR title and a message that the tool
supplies.

**Release notes.** The same structure, aggregated over the PRs since the last tag: breaking changes
first, configuration and actions to take, then features and fixes, then **every artifact the CI
built for consumers** (images, packages, per-mod archives with checksums, an index file, SBOM and
build provenance), with how to verify each, aside from the Pages site. The semver bump is proposed
from the PRs' declared impact and checked against the detected one.

**Order.** After repo-tasks and before the replay: the replay's 25 to 40 pull requests are the first
real test of the skill and its checker, their descriptions generated by it from the old commits
(labelled as synthetic where the "what to look for" part is reconstructed), and what they show is
fed back into the skill before the first real release.

## Semver (settled, with the contract written down)

The user: "let's keep semver ... semver signals breaking changes in a more well known way". No
objection. What has to be written down, since it is what the checker detects: **the public surface
of a mods repo is the mod and layout names, the commands and palette entries a mod exposes, the keys
it binds, its settings keys, the shared-state keys other mods read, and the minimum Herdr version in
the recipe.** A change to any of those is breaking (major once at 1.0.0). Start at `0.1.0`: before
1.0.0 a minor may break, which is honest while the PR window is still being designed, and `1.0.0` is
cut when the surface is declared frozen. Calendar versions stay available if this proves wrong; the
tags are the only thing that would have to change.

## The work, in order (all to be done in the clean session)

1. **Decisions.** The questions at the end, answered.
2. **repo-tasks.** The JavaScript batteries, released, as a separate piece of work with its own
   plan.
3. **Cleanliness here.** The plan-retirement pass, the module-structure review, the remaining
   no-shell work and the other items of the checklist above.
4. **Extraction, local only.** Install `git-filter-repo` through `setup.toml`. Clone this repo to a
   scratch directory (never filter in place). Filter to the Herdr paths that exist at the tip,
   rename paths to the new layout, `--replace-text` for any private repo name that is to go (to a
   shape: "a private sibling repo"), drop what is not to move. Keep each original commit message:
   they already carry the body and trailers the commit rules require.
5. **Scan before anything leaves the machine.** `plans.py scan --mode history` over the extracted
   repo, plus a count-only grep for the OS username, the computer name, Gmail, the real name, home
   paths and the private repo names (patterns built from the environment, not typed into a file).
   Show the user the result before step 7.
6. **Bundle.** Group the filtered history into pull requests by topic and time (target 25 to 40,
   each a coherent step: setup and seeding, the first mods, shared code, the Python port, the
   session panel pieces, tests). Produce a table (bundle, commits, title) for the user to edit
   before any PR exists.
7. **Create the repo** `TheodoreAD/herdr-tsukimori`, public, with `main` the default branch (model A
   if confirmed) and `develop` created from the first commit; squash-merge only, with the squash
   message set to the PR title and body (so a PR description with trailers becomes the commit), head
   branches deleted on merge, no topic yet, a licence, the README policy, SECURITY.md, issue forms.
   Branch protection (a PR is required, force pushes off, the final required check) is switched on
   **after** the replay, not during.
8. **Replay.** For each bundle: a branch with that bundle's commits on top of `develop`, a PR into
   `develop` with a description in the form below, then a squash merge. Scripted; one task, saved
   with the extraction notes, not a throwaway. Open each PR as the real tooling would (repo-tasks'
   `gitflow.feature-finish` in PR mode), so the PR window has realistic data. Nothing is released
   during the replay.
9. **CI, in two layers.** Layer one, from the first PR: one minimal workflow, informational only
   (Node tests and Biome, `continue-on-error`), `permissions: contents: read`, least privilege, so
   the PR shows checks without blocking. Layer two, in the last PRs: the strict gate as blocking,
   the base-branch guard, the capability-manifest check, the security workflow (repo-tasks' reusable
   audit pinned to a commit, plus the JavaScript dependency audit), zizmor and actionlint, pinned
   actions, branch protection on, and Dependabot (pointed at `develop`) reconsidered for a repo that
   takes pull requests. Which scanners to add (Snyk's free tier and others) is the security plan's
   question, not this one's.
10. **First release.** Release PR `develop` to `main`, a tag, a GitHub Release, the version scheme
    settled (calendar like this repo's tags, or semantic). Then check by following the guide's own
    install steps in a scratch app home (`HERDR_APP_HOME`); **then, only once the owner says they
    are very satisfied** (the decision under "Public from the start vs. the catalogue"), add the
    topic `herdr-mod` (and `herdr-layout` for the layout), watch for the listing, see whether the
    catalogue's "Updated" date follows `main`, and consider a PR to `awesome-herdr`. Record what was
    learned in the skill.
11. **Site.** The Zensical site and its generated pages, as PRs of the new repo.
12. **Close the loop here.** `inv herdr.install-mods` takes the tsukimori mods from the new repo at
    a pinned tag; delete the moved files and tests from this repo in their own commits; retire this
    plan; update AGENTS.md and docs; the skills get what was learned.

## Pull request descriptions (so the squash commits are good)

The squash commit is the PR title and body, so the body is the commit message and follows the commit
rules: first what changed, named the way a reader would search for it; then what it is for, what it
beat and what it cost; then the trailers on single lines (`Co-Authored-By`, `Plan:`, `Verified:`,
`Not-verified:`, `Rejected:`). A bundle's body is assembled from its commits' messages, not
invented. The first PR says the history that follows is replayed from another repo, which is why
dates and sizes look the way they do.

## Questions settled (2026-12-21)

1. **Branch model: A** (`main` is the default and only releases, `develop` takes the pull requests,
   a guard fails a pull request into `main` that is not a release or hotfix).
2. **Plans go to the central store.** "this kind of work touches many other repos and the redaction
   can become a bother, i want to be able to plan dogfooding my private repos to this project." The
   new repo has no `plans/` folder; open Herdr plans are routed to the store for that repo with
   plan-conveyor. Consequence for the PR window: it must show pull requests of private repos too,
   and link to plans in the store, so the dogfooding is a requirement of the design and not an
   afterthought.
3. **Bundles: proposed by me, none edited by the user.** "propose bundles that make sense as a
   feature, or that arrive at some recognizable checkpoint ... many prs, both small and large." The
   proposal is a table of bundles with their size and why that boundary, produced in the clean
   session and mixing small fixes and large features on purpose.
4. **Licence: MIT.** The art needs no notices: "the creatures and the forest are everyone's
   friends".
5. **Version scheme: semver**, see above.
6. **repo-tasks and any other repo may be changed** to reach these goals.

## Still to settle in the clean session

- The name and the first rules of the PR-description skill (see the package above), and where in the
  push process its optional check sits.
- The bundle table: drafted above; its two open points (the scaffolding in the first bundle, and
  which is the first mod) are for the user.
- The security audit and which scanners to run in CI (Snyk's free tier and others): its own
  research.

## Migrated to

The move is finished: TheodoreAD/herdr-tsukimori holds the mods with their history, `v0.1.0` is cut,
and `inv herdr.install-mods` installs from it (`7ba732c`, `c3caff0`).

- **What the owner still wants from it** (recipes, keyboard shortcuts, the site, contributing by
  issue, no topics before the owner's word, the semver contract): the plan `after-the-first-release`
  in that repository's plans, kept in the plans store.
- **The owner's own list**: `owner-backlog`, same place.
- **How a move and a first release are rehearsed**: repo-tasks' `contributing/release-flow.md`.
- **What the move taught**: the development notes kept outside this repository.
- **The scripts that did it**: `git show 58071a7^:scripts/herdr_extract.py` and `herdr_replay.py`.

Not migrated: the bundle table and the rehearsal logs, which describe pull requests that exist now,
and the package on descriptions and release notes, which became the pr-scribe and release-herald
skills.
