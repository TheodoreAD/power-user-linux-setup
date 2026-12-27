---
status: in-progress
updated: 2026-12-27
---

# Gitflow here: work on develop, versions from master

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

## What the user decided

Both answers came on 2026-12-27, passed on by the driver session.

**Question 563, how this project releases:**

> we want to use gitflow with semver, period. we adapt the rest. we can install dev builds locally
> if we want speed. we need to adapt our way of working to the professional standard so i can use
> the same tools at work.

This is against the advice this plan gave, which was gitflow with dated releases.

**Question 564, when computers get new versions:**

> not sure what the newest versions of the setup means. if we are talking about agent skills and
> orchestration and herdr i want the results installed right away. if that needs power user linux
> setup to do it, that can run from the develop branch locally as we develop. i don't want to wait
> for features on this machines which is the heart of all our opeartions and ideas.

The driver's reading: the user's own machine follows `develop` and gets results at once. Every other
machine and the one-line installer follow released versions. The Monday run no longer promotes by
itself: it tests, and reminds when a release is due. That replaces the decision of 2026-09-29.

**Later the same day, to this session, about the Monday run and its reminder:**

> i don't know if i want all the scheduling, it makes me need to remember more things, and my mind
> is already encumbered with too many.

So nothing runs on a schedule, and the switch no longer waits for a last weekly release.

**Named to the driver before they happen**, with what cannot be undone: the default branch, the
protection on GitHub, the first release. Pull requests into `develop` are merged once green.

## The design

[DECISION: **the versions stay below 1.0, and the first is `0.2.0`.** For the user 1.0 is "a very
polished product", and this one has not settled its audience or its operating systems. A minor may
break something, a patch never does. Their words and the reason for 0.2.0 are in
`contributing/install-entry-points.md`.]

[DECISION: **a version tag publishes, not a push to `master`.** `inv gitflow.release-finalize` puts
`vX.Y.Z` on `master` after the merge and pushes it. That starts `devcontainer.yml`, whose three
gates run on the tagged commit, and `publish-stable` then moves `stable` to it. So a session that
pushes to `master` out of habit publishes nothing, which the earlier design had to guard against. A
red gate leaves the tag without `stable`; the repair is a patch.]

[DECISION: **the old date tags stay**, as promised to whoever pinned one. No new ones are made.
`[tags] not-versions` in `repo-tasks.toml` hides them from everything that reads versions.]

[DECISION: **`semver.verify` runs in CI, but not on a version tag.** `devcontainer.yml` calls the
same gate on `vX.Y.Z`, where the check takes the tag for a branch holding a released number and
fails. The tag would be permanent and `stable` would not move. `tasks/stable.py` compares tag and
version there.]

[DECISION: **no schedule and no reminder.** Whoever finishes work worth releasing offers the
release.]

| **Event**                        | **What runs**                                                                 | **What it publishes**              |
| -------------------------------- | ----------------------------------------------------------------------------- | ---------------------------------- |
| **A push to `develop`, any PR**  | the gate, the docs build, `install-smoke`, the Python 3.12 check              | nothing                            |
| **A pull request into `master`** | the same, and the container build                                             | nothing                            |
| **A tag `vX.Y.Z`**               | all three gates on the tagged commit                                          | `stable`                           |
| **A push to `master`**           | CI, and the docs site                                                         | the site, which describes `stable` |
| **A release branch, by hand**    | `install.sh --ref` in the Linux VM, `install.py --ref` in the Windows VM, WSL | nothing                            |

**The Linux machine must not be crashed: nobody can restart it.** Tests there run in short parts.

## The switch, step by step

`stable` names a tested commit all the time, and something that works can move it.

1. **`develop` from `origin/master`, pushed.** Nothing reads it yet. _Way back: delete the branch._
2. **The pull request into `develop`** that carries everything below; `master` is not touched.
   - `devcontainer.yml`, `ci.yml`, `security.yml` as in the table above.
   - The version: `0.2.0.dev0` in `pyproject.toml`, the tasks `gitflow`, `semver`, `version`,
     `release` and `protect` published here, `spowse self.update` naming versions and warning when a
     version may break something.
   - The words: `AGENTS.md`, `CONTRIBUTING.md`, `docs/dev-container.md`, `install.sh`, `mkdocs.yml`,
     `repo-tasks.toml`, `contributing/install-entry-points.md` with both answers and the decision of
     2026-09-29 they replace.
   - _Way back: revert the merge._
3. **Done: `repo-tasks` knows which tags are not versions.** 0.17.0 is pinned here, and
   `semver.verify` is in the CI (pull request 11).
4. **Done: the default branch is `develop`.** Open: `git switch develop` in the main checkout of
   this machine. GitHub runs a schedule on the default branch only, so the weekly release ends here.
   _Way back: `gh repo edit --default-branch master`._
5. **Done: protection.** `protect.apply --develop-direct` guards `master` (merge commits by pull
   request, nobody exempt) and keeps `develop` open to a direct push. It also turns on "delete
   branch on merge". The old ruleset "Main" covers the default branch and has to go, or it asks for
   pull requests on `develop`. _Way back: delete the two rulesets, create "Main" again._
6. **After the user's word: the first release, 0.2.0.** Tested and ready, see "0.2.0, ready to
   ship". **It cannot be undone**: the tag is permanent and `stable` never goes back. A bad release
   is repaired by a hotfix.
7. **The user's other machines** follow `stable`, or `develop` where the user wants that.

**In step 4, the main checkout of this machine is left alone while other sessions stand in it.** On
2026-12-27 there were three, two of them with something running.

### The old settings on GitHub, read on 2026-12-27

To put them back: `gh api -X PATCH repos/TheodoreAD/power-user-linux-setup --input <file>` for the
settings, `gh api -X POST repos/TheodoreAD/power-user-linux-setup/rulesets --input <file>` for the
ruleset, which was number 1580965. There is no other ruleset and no classic branch protection.

```json
{
  "default_branch": "master",
  "allow_merge_commit": true,
  "allow_squash_merge": true,
  "allow_rebase_merge": true,
  "allow_auto_merge": false,
  "allow_update_branch": false,
  "delete_branch_on_merge": false
}
```

```json
{
  "name": "Main",
  "target": "branch",
  "enforcement": "active",
  "bypass_actors": [
    {
      "actor_id": null,
      "actor_type": "OrganizationAdmin",
      "bypass_mode": "always"
    },
    {
      "actor_id": 5,
      "actor_type": "RepositoryRole",
      "bypass_mode": "always"
    }
  ],
  "conditions": {
    "ref_name": {
      "exclude": [],
      "include": [
        "~DEFAULT_BRANCH",
        "refs/heads/main",
        "refs/heads/master"
      ]
    }
  },
  "rules": [
    {
      "type": "deletion"
    },
    {
      "type": "non_fast_forward"
    },
    {
      "type": "pull_request",
      "parameters": {
        "allowed_merge_methods": [
          "merge",
          "squash",
          "rebase"
        ],
        "dismiss_stale_reviews_on_push": false,
        "require_code_owner_review": false,
        "require_extra_approval_for_unattributed_changes": true,
        "require_last_push_approval": false,
        "required_approving_review_count": 0,
        "required_review_thread_resolution": false
      }
    }
  ]
}
```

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

Omarchy, the closest one, uses versions with candidates, which is what this repo does from now on.
None of them has a branch `develop`. All that publish keep what a fresh machine gets apart from
where work happens, and so does this repo.

## Where this stands

- **Done before the answers**: the installer's dry run, the rehearsal on a local remote,
  `bootstrap.sh` with `repo-tasks@main` (f9a7eec), pull request 7 with the rules on merging and on
  closing sessions, `repo-tasks` 0.16.0.
- **Done on 2026-12-27**: steps 1 and 2. Pull request 8 is merged into `develop`. The new workflow
  ran once by hand on its branch: all three gates passed, and it published nothing, as it should on
  a branch.
- **Done on 2026-12-27, steps 4 and 5**, on the driver's yes: `develop` is the default branch, the
  two new rulesets are active, "Main" is deleted. `protect.status --develop-direct` finds nothing
  wrong. The installer's address and the site answer as before, and `stable` has not moved.
- **Pull request 10**: no schedule, and 0.2.0 as the first version.
- **Done on 2026-12-27, step 3**: pull request 11. `release/0.2.0` is cut and pushed at `0.2.0rc1`,
  with no tag and no pull request into `master`.
- **Next**: the user's yes or no to 0.2.0, which the driver asks for. Then the steps below.
- **Open**: `git switch develop` in the main checkout, once no other session stands in it.
- **Done**: pull request 9, two rules for the global agent instructions, merged and deployed on the
  user's yes.
- **Afterwards**, by the driver's word: the store's plan for this repo,
  `2026-12-26-a-snyk-rating-of-our-own-skills-stops-nothing`.

## 0.2.0, ready to ship

**Tested on 2026-12-27, from `release/0.2.0` at ce26461**, all exit 0:

- **Windows VM, from nothing, no admin**: `install.py --ref release/0.2.0`; every check of
  `verify.all` passes, no drift.
- **Linux VM, from nothing, headless**: `install.sh --ref release/0.2.0`; 68 checks ok, 4.5 minutes.
- **WSL, an update**: a new distro with today's `stable` and `inv wsl.install`, then `stable` moved
  to this release in a local copy of the repo, `spowse self.update`, and `spowse wsl.install` again.
  75 checks ok, no drift.
- **The release gates**, by hand on the branch: container, install and quality all pass.

**Not tested**: a GNOME desktop, and the publishing step itself, which runs on a version tag only.

**What somebody with an installed machine notices**, for the release notes:

- **Nothing changes until they run `spowse self.update`**, and then `inv setup`. Nothing was removed
  from the packages.
- **This one update gives no hint.** The `self.update` they have is the old one: it neither names
  the version nor points to the notes. From 0.2.0 on it does both.
- **On a desktop, `inv setup` now installs Obsidian.**
- **Claude Code's subagents run on Sonnet at medium effort** unless told otherwise (`claude_env`).
- **Herdr's mods come from releases of `herdr-tsukimori`**; run `inv herdr.install-mods` once.
- **The global agent instructions change** in several places; `inv deploy.all` shows the difference
  and asks first.

**New**: native Windows without admin (`install.py`, whose address answers 404 until this release);
optional packages with `tools.enable`, among them Codex, Copilot CLI and Syncthing; Tailscale with a
guided setup; secrets in the credential store of the system; web pages from WSL in the Windows
browser. `bootstrap.sh` takes `repo-tasks` from `main`, not from whatever its default branch is.

**After the yes**, on `release/0.2.0`:

1. `git fetch`, and `git log origin/release/0.2.0..origin/develop`: what came later waits for 0.3.0.
2. Describe the release with `pr-scribe` (`describe --base origin/master --kind release`), then
   `inv gitflow.release-finish --body-file <file>`. It drops the `rc1` and opens the pull request.
3. When its checks are green, merge it with a merge commit.
4. `inv gitflow.release-finalize`. **The tag it pushes publishes, and cannot be taken back.**
5. Watch `devcontainer.yml` on `v0.2.0`; `git ls-remote --tags origin stable` must name the new
   commit, and `install.py` at the `stable` address must answer 200.
6. Merge the sync pull request into `develop` with a merge commit. `develop` then holds
   `0.3.0.dev0`.
7. Release notes with `release-herald`, given `--previous v2026.12.14`, since it finds no earlier
   version itself. Start them with what an installed machine notices.

_Not going ahead: `git push origin --delete release/0.2.0`. Nothing else has to be undone._

## Close-out

When 0.2.0 and its sync are through: `contributing/install-entry-points.md` and `CONTRIBUTING.md`
hold the design and how a release runs, and this plan is deleted.

## Migrated to

0.2.0 was released on 2026-12-27: `v0.2.0` and `stable` at 90d2425, synced into `develop`.

- **The decisions, in the user's words**: `contributing/install-entry-points.md`, "How `stable`
  moves".
- **Branches, what a version promises, how a release runs**: `CONTRIBUTING.md`, "Branches and
  releases".
- **Why `semver.verify` is skipped on a version tag**: the comment above `[ci]` in
  `repo-tasks.toml`.
- **A GNOME desktop in a test VM, still missing**:
  `plans/2026-12-23-spowse-on-windows-and-test-vms.md`.
- **Not migrated**: the old GitHub settings and ruleset, the survey of other projects and the list
  of what named `master`. They served the switch, and this file's history keeps them.
