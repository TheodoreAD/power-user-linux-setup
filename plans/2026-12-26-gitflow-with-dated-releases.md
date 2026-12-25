---
status: idea
updated: 2026-12-26
---

# Gitflow here: work on develop, dated releases from master

**Nothing is switched.** This is the design and the order of the steps. It waits for a yes.

## Context

The user, 2026-12-25:

> we should switch to gitflow for the more serious projects, since those have enough tests to
> matter, it's good to exercise our skills as well, which would allow different behaviors on the
> develop branch vs the main/release branches. we could have tests reserved for release time, like
> qa would test a release branch, and if problems occur fixes are shipped to the release branch and
> follow gitflow in general.

> doing pull requests and gitflow is something we want because we want continuous improvement on the
> tooling. [...] you may merge any pr to develop yourself if you believe it's good, don't wait on
> me, unless it's in a non-personal repo.

Four repos were chosen, this one among them. Settled in the first of them, and taken over here:
`develop` takes the work and is GitHub's default branch; the released branch moves only by a release
the user asks for; a merge commit where the commits are small and well described, a squash for a
branch of one concern whose session is finished; plans, notes and very small fixes go into `develop`
directly; descriptions of pull requests are read by sample (the first five, then numbers ending in 0
or 5, and every release).

## The advice

**Gitflow with dated releases** (way 1 below). `develop` is new and takes the work, `master` keeps
its name and takes releases only, and `stable` and the date tags go on exactly as they are, cut by
the same CI job. About 80% sure. What would change it is under "How sure".

The reason that carries it: **today a broken installer cannot be repaired alone.** `stable` can only
move forward along `master`, so a repair takes everything else on `master` with it: 452 commits on
2026-12-26. A hotfix branch ships the repair by itself.

## What is there

Checked on 2026-12-26, on GitHub and in the files.

**What names the branch, and what happens to it when `develop` becomes the default:**

| **What**                                    | **Today**                                                                   | **After, if nothing is changed**                                                                                                   |
| ------------------------------------------- | --------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **`devcontainer.yml`, the weekly schedule** | moves `stable` on Mondays, only when `github.ref` is `refs/heads/master`    | **GitHub runs a schedule on the default branch only.** The run is green on `develop`, publishes nothing, and `stable` stands still |
| **`ci.yml`, `security.yml`**                | on a push to `master`; `ci.yml` on every pull request too                   | direct pushes to `develop` are not checked                                                                                         |
| **`publish_on_push.yml`**                   | a push to `master` publishes the site                                       | the site shows the last release, which is wanted                                                                                   |
| **The ruleset "Main"**                      | covers the default branch, `main` and `master`; the owner bypasses it       | covers `develop` and `master`; the owner can still push to `master` by accident                                                    |
| **CodeQL's default setup**                  | default branch, and weekly                                                  | follows the default branch by itself                                                                                               |
| **`repo-tasks.toml`**, `[branches] trunk`   | `master`, read by `ci.status`                                               | still right. `ci.status` needs `--branch develop` to see daily work                                                                |
| **`mkdocs.yml`**, `edit_uri`                | `edit/master/docs`                                                          | an edit would be proposed against the released branch                                                                              |
| **`install.sh`**, the text on `--ref`       | "master gets the newest work"                                               | false                                                                                                                              |
| **`AGENTS.md`, `CONTRIBUTING.md`**          | "direct commits to `master`"                                                | sends agents to the wrong branch                                                                                                   |
| **Links to `blob/master/…`**                | in the docs here, `repo-tasks`, `scaffoldapy`, `herdr-tsukimori` and others | keep working, since `master` stays. They show the last release                                                                     |
| **Checkouts that are on `master`**          | the main one on each of the user's machines, where `inv deploy.all` runs    | `git pull` brings releases only, until someone runs `git switch develop`                                                           |

**What hangs on `stable`**: `install.sh`, `install.py`, `bootstrap-devcontainer.sh`, the lines in
`README.md`, `docs/index.md` and `docs/dev-container.md`, and every installed clone, whose only
refspec is `+refs/tags/stable:refs/tags/stable`. None of them names a branch, so none is touched by
a change of the default branch. If `stable` moved to a commit that does not follow from the old one,
`spowse self.update` would fail on every installed machine; the CI job refuses to do that.

**What reads the date tags**: the CI job that makes them, `--ref v2026.10.05` for a fixed install,
and, without anybody having meant it, `repo-tasks`: its `latest_release` takes `v2026.12.14` for
version 2026.12.14 (run here on 2026-12-26). See way 2.

**Skills**: `sessions.py`, `leftovers.py` and `decisions.py` read `origin/HEAD` and follow after
`git remote set-head origin -a`. `release-herald` finds gitflow by the branch `develop`, takes
`master` as the released branch, and orders the date tags rightly, `v2026.12.14.1` included.

### The installer, followed through

Run on 2026-12-26 in WSL with an empty home directory, up to the end of `bootstrap.sh`, then
`inv setup` and `inv self.update` as dry runs. All three exit 0; the install takes 12 seconds.

1. `raw.githubusercontent.com/…/stable/install.sh`: the same bytes as the tag's file.
2. `git clone --branch stable --depth 1`: a2fbf3209, the commit of `v2026.12.14`.
3. `bootstrap.sh`: uv from `astral.sh`, Python 3.14 and 3.11 to 3.13 through uv.
4. **`repo-tasks` from the tip of that repo's default branch**: e74cc6b, eleven days newer than the
   `stable` that installed it.
5. `inv setup`: what `setup.toml` names. Dry run only.
6. Later, `spowse self.update` pulls the tag.

`install.py` is not published yet: its URL answers 404 until `stable` passes the commit that added
it. The next promotion brings it.

[PITFALL: **step 4 is a joint with `repo-tasks`' own switch to gitflow.** On the day `develop`
becomes the default branch there, every fresh machine and container gets unreleased `repo-tasks`,
from today's `stable` and from every old date tag, and nothing here can be changed for those any
more. `bootstrap.sh` should name a ref, `@main` or a release tag. `@main` changes nothing today. It
has to be in `stable` before `repo-tasks` switches.]

## What a release is here

**A commit that a stranger's machine gets.** Nobody imports this repo, so there is no interface for
a version number to speak about. What counts is the day and whether it installs.

- **Who notices**: the user's own machines, through `spowse self.update` and `inv setup`; a fresh
  machine or container through the one-liner; readers of the site. GitHub counts 5 stars, no fork,
  and 11 visitors in two weeks. It also counts 4,414 clones by 914 addresses, which rise and fall
  with our own pushes and are probably CI and bots. So in practice: the user, and now and then
  somebody.
- **How often**: once a week at most, when there is something to ship, and at once for a hotfix. The
  last weeks had 118, 20, 31, 163 and 291 commits; a release of three weeks is too large to look
  through.

**What is tested, and when:**

| **When**                           | **What**                                                                                                                                                                                | **How long, measured**  |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------- |
| **A push to `develop`, any PR**    | the gate, the docs build, `install-smoke`, the Python 3.12 check                                                                                                                        | under a minute each     |
| **Weekly, on `develop`**           | the container build with `inv verify.all`, publishing nothing                                                                                                                           | 3 to 4 minutes          |
| **The release's PR into `master`** | all of the above on the release branch                                                                                                                                                  | 4 minutes, side by side |
| **The release branch, by hand**    | `install.sh --ref release/…` in the Linux VM and `install.py --ref release/…` in the Windows VM, each from its clean checkpoint, with a real `inv setup`; the one-liner in a WSL distro | not measured            |
| **The merge on `master`**          | the same CI once more, then the tags                                                                                                                                                    | 4 minutes               |

What no test covers: a GNOME desktop. The Linux VM has none
(`plans/2026-12-23-spowse-on-windows-and-test-vms.md`), and the container leaves those packages out.

**What becomes of `stable` and the dates**: they stay. `master` is what was released, `stable` is
the same commit once CI has proved it, usually four minutes later, and the date tag is its name for
good. The branch is `release/YYYY.MM.DD`; CI takes the tag's date from the day it publishes, so the
two can differ by a day, and the tag is the one that counts.

## How others do it

Read from their repositories on 2026-12-26.

- **[omarchy](https://github.com/basecamp/omarchy)** (a desktop setup with an installer, the closest
  one that is alive): the line of development is the default branch, now `quattro`. Versions are
  `v4.6.3`, with candidates for one to two weeks before a larger one (`v4.6.0-rc1` on 2026-11-27,
  final on 2026-12-05), and small releases days apart. A machine follows a channel, `stable`, `rc`,
  `edge` or `dev`
  ([`omarchy-channel-set`](https://github.com/basecamp/omarchy/blob/quattro/bin/omarchy-channel-set)).
  This is gitflow in all but the name, with a named branch per release.
- **[omakub](https://github.com/basecamp/omakub)** (its predecessor for Ubuntu, archived):
  development on `master`, and [`boot.sh`](https://github.com/basecamp/omakub/blob/master/boot.sh)
  checks out a **branch** called `stable`. Versions besides, `v1.5.0`. No `develop`: the shape this
  repo has today.
- **[oh-my-zsh](https://github.com/ohmyzsh/ohmyzsh)**: no release and no tag. Everybody follows
  `master`, and [`upgrade.sh`](https://github.com/ohmyzsh/ohmyzsh/blob/master/tools/upgrade.sh) can
  hold back commits that are too new.
- **[chezmoi](https://github.com/twpayne/chezmoi)**: development on `master`, a version every one to
  three weeks, and an installer that asks GitHub for the latest release. It is a program with an
  interface, which is why numbers fit it.

None of them has a branch `develop`. All that publish keep what a fresh machine gets apart from
where work happens, and so does this repo.

## Three ways

### 1. Gitflow with dated releases (advised)

`develop` for work, `release/YYYY.MM.DD` for testing, `master` for what was released. A push to
`master`, which only a release or a hotfix can cause, starts `devcontainer.yml`; its gates pass, and
the existing job cuts the date tag and moves `stable`.

- **Gains**: a hotfix without everything else. A place to test on real machines while work goes on.
  The site and the installer say the same thing, a gap accepted until now
  (`contributing/install-entry-points.md`). The pull requests and release notes the user wants as
  practice. Nobody who has it installed notices anything.
- **Costs**: `gitflow.release-*` and `semver.verify` do not fit, so a release is five plain steps
  ("How a release runs"). A back merge after each release. **`stable` no longer moves by itself**
  (question 1). Every machine's own checkout has to be put on `develop` once.

### 2. Gitflow with versions

The same branches, `X.Y.Z` in `pyproject.toml`, `v0.2.0` as the tag.

- **Gains**: all of `inv gitflow.*` as it is, candidates included.
- **Costs**: **the tools read the date tags as versions**, so `v0.2.0` counts as lower than
  `v2026.12.14`, and `semver.verify` and `release-start` refuse it. The published tags may not be
  deleted, so `repo-tasks` would need a setting first, or the numbers would have to begin above
  2026.12.14. A number also has to be chosen each time without anything it could mean; the dates
  were chosen over it for that reason on 2026-09-29. The tag would be cut by a person instead of by
  the job that ran the tests.

### 3. No `develop`: this repo has its two lines already

`master` is the place of work and `stable` the release, tested and dated. Missing are only the
release branch and the hotfix, and `devcontainer.yml` could publish from those too, with one changed
condition and a merge back into `master`.

- **Gains**: the smallest change: no new default branch, no machine to move, no link to look at. It
  keeps the weekly promotion.
- **Costs**: `release-herald`, `pr-scribe` and the shared rules know gitflow by the name `develop`,
  so this repo would be the exception in every one of them, and the family's rule is one way for
  all. `master` would mean "unfinished" here and "released" in the other three. The site stays ahead
  of the installer.

**This is the honest rival.** For the installer alone it would be enough. Way 1 wins because the
user wants the practice and the same way of working everywhere.

### How sure

- **That nothing breaks for an installed machine: 95%.** Rehearsed against a local remote on
  2026-12-26: after the default branch moved, an old `stable` clone and a fresh one both worked; two
  releases and a hotfix each moved `stable` forward and the old clone pulled them; the hotfix did
  not carry `develop`'s later work.
- **That way 1 is better than way 3: 80%.** It turns if releases become rare. Then `stable` ages as
  it did in September, and way 3 with its weekly move is better.

## How a release runs

1. On the user's word: `release/YYYY.MM.DD` from `origin/develop`, pushed.
2. The pull request into `master`, `pr-scribe describe --base master --rollup`. CI runs with the
   container; the VMs and WSL by hand. A fix is committed on the release branch.
3. After the user's yes: merge with a **merge commit**. A squash publishes, but leaves the next
   release without a common base (rehearsed).
4. CI on `master` cuts the date tag and moves `stable`. Check with
   `git ls-remote --tags origin stable`. Red: `stable` stays where it was, and the repair is a
   hotfix.
5. Back merge: `sync/vYYYY.MM.DD` from `develop` with `origin/master` merged in, merged into
   `develop` with a merge commit. Notes with `release-herald`, as a draft.

A hotfix is the same from step 2, on `hotfix/<topic>` cut from `origin/master`.

## The switch, step by step

The order keeps one thing true all the time: `stable` names a tested commit, and something that
works can move it.

**A trap that sets the order:** once a push to `master` publishes, a session that pushes to `master`
out of habit publishes to everybody. So `master` is locked (step 5) before a push there can publish
(step 6).

0. **Let the scheduled run of Monday 2026-12-28 go through first**, the old way. It publishes what
   has gathered since 2026-12-14, so that the first new release is a small one. Check that `stable`
   moved. If it is red, repair it and ask the user before starting the workflow by hand. _Way back:
   none needed, nothing is changed._
1. **On `master`, before anything else**: `develop` beside `master` in `ci.yml` and `security.yml`;
   in `devcontainer.yml` a `pull_request` trigger for `master`. (`bootstrap.sh` names a ref for
   `repo-tasks` already.) All of it is without effect while there is no `develop`. _Way back: revert
   the commit._
2. **Look**: `git log origin/master..master`, the open worktrees, open pull requests. Commits of
   another session are asked about. Tell the sessions.
3. **`develop` from `origin/master`, pushed.** CI runs on it. _Way back: delete the branch._
4. **Default branch to `develop`** (`gh repo edit --default-branch develop`), then
   `git remote set-head origin -a` and `git switch develop` in the main checkout here. From now on
   the schedule publishes nothing, and `stable` stands still until step 7; starting the workflow by
   hand on `master` still promotes. _Way back: `gh repo edit --default-branch master`, and
   `git push origin develop:master`, a fast-forward while there was no release._
5. **Lock `master`**: a ruleset for it alone, merge commits by pull request only, nobody exempt. Not
   `protect.apply` as it is: it would lock `develop` as well, and small things go there directly.
   "Main" stays and keeps `develop` from being deleted or rewritten. Don't turn on "delete branch on
   merge" with it. _Way back: delete the ruleset._
6. **On `develop`, as the first pull request**: `devcontainer.yml` starts on a push to `master`, and
   its weekly run tests `develop` and warns when `stable` is more than two weeks old; `AGENTS.md`,
   `CONTRIBUTING.md`, `docs/dev-container.md`, `contributing/install-entry-points.md` (its weekly
   schedule and the site's branch are both decided anew), `mkdocs.yml`'s `edit_uri`, the text in
   `install.sh`, `repo-tasks.toml`. _Way back: revert the merge._
7. **The first release**, on the user's word, as above. It brings step 6 to `master`, so its own
   merge is the first that publishes by push. _Way back: `stable` never goes backwards. A bad
   release is repaired by a hotfix; `--ref v…` installs an older one meanwhile._
8. **The user's other machines**: `git fetch`, `git remote set-head origin -a` and
   `git switch develop` in the checkout there. Until then they only see releases; nothing breaks.

Not rehearsed: what only GitHub does, which is the change of the default branch, the ruleset, and
the publishing run after a merge. A throwaway public repo with a copy of `devcontainer.yml` without
its container step would show it. Advised before step 4; it needs the user's yes, since it publishes
a repo.

## Open questions

1. [NEEDS CLARIFICATION: **Does `stable` move only when the user asks, or also by itself each
   week?** This changes a decision of 2026-09-29, made after `stable` had fallen three weeks and 231
   commits behind because it waited for somebody. "Only by a release the user asks for" brings that
   risk back. Advice: only when asked, with the weekly run's warning, and the driver offering a
   release when it shows. Without an answer: that.]
2. [NEEDS CLARIFICATION: **Way 1, 2 or 3?** Advice: way 1. Nothing is switched without an answer.]
   Questions 1 and 2 are with the user since 2026-12-26, put to them by the driver. A third, the ref
   in `bootstrap.sh`, was answered yes by the driver the same night.

## Where this stands

- **Done**: this page; the installer's dry run; the rehearsal on a local remote. The scripts of both
  were throwaway, and what they showed is above.
- **Done**: `bootstrap.sh` installs `repo-tasks@main` (f9a7eec), and a fresh install in WSL took it.
  It is on `master` and not in `stable` yet: the run of Monday 2026-12-28 carries it. **Until then
  `repo-tasks` has to keep `main` as its default branch**, or fresh machines get its unreleased
  work.
- **Done**: pull request 7, merged: agents merge their own pull request into `develop`, and whoever
  starts a session closes it. It reaches a machine with `inv deploy.all --name agents-md`.
- **Next**: the answers to questions 1 and 2. Then step 0 is a look at Monday's run, that `stable`
  moved and its `bootstrap.sh` names `@main`, and step 1 the first commit.
- **Gaps in the tools** are filed for `repo-tasks` in the plans store:
  `2026-12-26-gitflow-for-a-repo-with-dated-releases`.

## Close-out

When the first release and its back merge are through: the branches, how a release runs and the
answers move to `contributing/install-entry-points.md`, the short form to `AGENTS.md`, the item on
Monday's run leaves `plans/2026-12-22-what-is-left-after-the-herdr-move.md`, and this plan is
deleted.
