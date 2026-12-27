# Why there are two clone-and-install scripts, and not one

Design rationale for the relationship between `install.sh` and `bootstrap-devcontainer.sh` — the
options that were rejected while building the workstation one, which is the part neither script's
header can carry because a header explains what its own file does.

Everything about **what** each script does is in its own header, and they are thorough: the
never-pipe measurement is written up once in `bootstrap-devcontainer.sh` and pointed at from
`install.sh`, and the adopt-never-clobber, pinning and confirmation decisions are commented at the
lines that implement them. `AGENTS.md`'s "The one-line installer, and what gates the `stable` tag"
covers the release gating. This page is only the road not taken.

## Two scripts rather than one factored spine

The shape is identical — clone a pinned ref, run `bootstrap.sh`, re-export `PATH`, hand over to
`inv setup` — so extracting a shared spine is the obvious move. It was rejected on two counts, and
the second is the one that would not have been obvious later:

[PITFALL: **since 2026-09-18 both scripts clone under `~/.local/share`, which makes the first bullet
below read weaker than it is.** `install.sh`'s default moved off `~/projects` because the checkout
is permanent runtime state rather than a repo anyone opens — the same reasoning that put
`bootstrap-devcontainer.sh`'s there first. The two destinations are now siblings, so "the clone
destination differs" is easy to misread as settled. It is not: one is `rm -rf`'d on every build
because nothing in an image outlives it, and the other is adopted as it stands and refuses to be
deleted, and `install.sh` additionally has to recognise its own previous default. That is more
divergence than before, not less.]

- **All three decisions differ at every step.** The clone destination is disposable in a container
  and permanent on a workstation; the tag defaults are `CONTAINER_EXCLUDE_TAGS` plus
  `PULSE_ASSUME_YES=1` in one and the machine's own defaults in the other; and one runs `inv setup`
  to completion because an image build has nobody to ask, while the other asks. A spine
  parameterised on all three is not a spine.
- **`bootstrap-devcontainer.sh` is on a CI smoke test, and a refactor spends that.** Risking a
  working release gate to deduplicate a distribution entry point is the wrong trade in the wrong
  direction.

What is genuinely shared is the **expensive** part — the measurement that rules out `curl … | bash`
— and it is shared the cheap way: written up once in the container script's header and pointed at
from `install.sh`, rather than copied into both or hoisted into a third file nobody opens.

[DECISION: **`install.sh`, not `bootstrap-remote.sh`.** The raw URL _is_ the interface, and it is
read by people who have never seen this repo's file naming — `install.sh` is what uv's own one-liner
uses and what a person guesses. The `bootstrap-` prefix stays accurate for the two scripts that are
bootstraps in this repo's internal sense, which is a narrower meaning than the word has outside it.]

## Where the clone lands, and why it is not `~/projects`

Moved to `~/.local/share/power-user-linux-setup` on 2026-09-18, with `--dev` as the opt-out. The
reasoning is at the `CLONE_DIR` assignment in `install.sh` and does not need repeating; what a
header cannot carry is what the move beat.

[DECISION: **a flag, not a prompt, for the developer case.** The obvious alternative was to ask —
`install.sh` is interactive already. It loses for a reason specific to this script: it asks exactly
one question, immediately before the least reversible thing this repo does, and that question's
weight is the whole point of the two-step download-then-run shape. A second question dilutes it. It
would also need a defined answer under `--yes` and under no-TTY, where the existing prompt's design
is to _refuse_ rather than guess — and "refuse because we could not ask where to clone" is a worse
failure than any it prevents. The developer is the minority case and is about to clone a repo they
intend to work on, which makes them the reader most likely to run `--help`.]

[PITFALL: **a person who installed before the move, re-pasting the one-liner, is the case the
adopt-never-clobber logic did not cover.** That logic tests one path. With the default moved, a
re-run would clone a _second_ checkout at the new default and re-point `spowse` at it with
`uv tool install --editable`, leaving the first on disk with nothing reading it while
`inv deploy.status` quietly starts answering about a tree its owner never updates. Nothing errors
and both checkouts look fine. Hence the legacy-adopt branch — and hence its guard: it fires only
when no path was named, because a `--dir` is an instruction rather than a guess to second-guess.]

[PITFALL: **`git pull` works in the shallow tag clone, and the reasoning that says it cannot is
wrong.** `install.sh` clones `--branch stable --depth 1`, which leaves a detached HEAD, and this
machine's own `~/.agents/AGENTS.md` warns that a plain `git fetch` never updates a moved tag — so
"consumers cannot update by pulling" looks sound and is false. Probed 2026-09-18 against a local
repo with a moved tag: such a clone's only refspec is `+refs/tags/stable:refs/tags/stable`,
**forced**, so a pull updates the tag and fast-forwards the detached HEAD onto it. The AGENTS.md
rule is about a clone whose refspec does not name the tag. Nothing about the update mechanism needed
changing — only its discoverability, which is what `spowse self.update` is for.]

### The `/mnt` guard that was designed and then deleted

A refusal for clone destinations under `/mnt/` was planned, on the theory that a WSL user points
`~/projects` at `/mnt/c/...` so a Windows editor can see it, and that a checkout there loses exec
bits and case sensitivity. It was dropped 2026-09-18 without being built: the user ruled the premise
out — this repo is not developed on NTFS and the projects directory stays in the Linux home.
Recorded because the checking was done and should not be redone, and because one third of it
survives the premise:

- **Case-insensitivity was never a risk.** No two tracked paths in this repo differ only by case.
- **A lost exec bit would not stop an install.** `install.sh` runs `bash ./bootstrap.sh`, naming the
  interpreter, so none of the tracked `100755` files is invoked by path.
- **`CLAUDE.md` was the repo's only tracked symlink** (mode `120000` → `AGENTS.md`), so at the time
  this repo could not be checked out anywhere symlinks do not work. It was deleted 2026-11-25, once
  Claude Code read `AGENTS.md` itself
  (`plans/2026-11-25-agents-md-and-agents-skills-as-the-only-source.md`), and the repo now tracks no
  symlink at all.

[DECISION: **deleted rather than carried as an open item.** An `[UNVERIFIED:]` tag describing a
scenario that has been ruled out is a backlog entry nobody can ever close, and it would have been
re-read as real work by every later session. The default flip loses nothing by the deletion: its
argument never rested on filesystems, and what is gone is only the extra WSL-specific weight — with
Windows paths ruled out, a WSL distro is just Linux and `~/.local/share` is right there for the same
reasons it is right anywhere.]

Two alternatives were rejected outright and are worth naming so they are not re-proposed.
**Symlinking `~/projects/power-user-linux-setup` at the new location** gives one tree two paths, and
which one the editable `.pth` recorded then decides what `Path(__file__).parent.parent` resolves to
— a footgun bought for cosmetics. **Prompting for the destination** is the developer-prompt
objection one step worse: it asks the majority case about a situation that does not apply to them.

## Never `sudo bash`, and it is worth stating because the simplification is obvious

"Why not just tell people to `sudo bash install.sh`" is the first thing anyone proposes, and it is
wrong. The script collects root the way `inv setup` already does, through `util.ensure_sudo()`, so
nothing runs as root that does not need to. Running the whole installer as root would also put a
root-owned checkout in the user's home directory and a root-owned `~/.local`, which is a machine
nobody can then use without `sudo`.

The same reasoning is why the one-liner is a download **then** a run rather than a pipe, and the two
arguments reinforce each other: a pasted line runs unreviewed code with access to sudo on a fresh
machine. That is the one place this repo's usual "it is only my machine" reasoning does not apply,
because the audience is whoever reads the README. `less /tmp/pulse-install.sh` before `bash` is only
possible in the two-step form, and pinning to `stable` is what makes what you inspected yesterday
the same bytes you run today.

## The conservatism that was added late

"Adopt, never clobber" was going to fetch and check out the requested ref in an existing checkout.
It ships using the checkout **exactly as it stands** — no fetch, no ref change — and says so on the
way past. A fetch-and-checkout against a directory that may hold uncommitted work is a clobber
wearing a git command, and this script's job is starting a machine rather than updating one that
already started. Anything at the destination that is not a PULSE checkout is a refusal naming
`--dir`, never a delete.

## Never move `stable` by hand

`publish-stable` in `.github/workflows/devcontainer.yml` is the only thing that should move the tag,
and it is gated on three jobs. Moving it by hand publishes whatever is broken at that commit, to
both consumers at once, because `install.sh` and `bootstrap-devcontainer.sh` pin the same ref.

Done once, 2026-09-08, to get `install.sh` reachable before the gate existed. It carried a
three-day-old `verify.all` regression to every `bootstrap-devcontainer.sh` consumer — `stable` went
from a container-green commit with no installer on it to one that had the installer and the
regression, so the one-liner started working and the container path broke in the same move. The two
could only be fixed together: repair the installer, then let `publish-stable` move the tag itself.

[PITFALL: **the breakage was three days old and nothing said so, which is the cost of a
`workflow_dispatch`-only trigger rather than a cost of the hand-move.** The container build had been
failing since 2026-09-05 and nobody dispatched it in between, so the hand-move was made against a
`stable` whose health was simply unknown. The hand-move published it; the missing trigger is what
made it invisible. Both halves are worth keeping separate, because they were fixed separately: the
hand-move by this rule, and the trigger on 2026-09-29 by a weekly schedule, below.]

[PITFALL: **the local tag can disagree with the remote indefinitely.** A plain `git fetch` never
updates a tag that moved, so after `publish-stable` corrected `stable`, this machine's local ref
still pointed at the hand-moved commit — confirmed 2026-09-12, four days later. Anything reading
`git show stable:<file>` locally would have read the broken tree while looking authoritative. Ask
the host (`git ls-remote --tags origin stable`) or force it (`git fetch origin --tags --force`)
before trusting a local tag about what is published.]

## How `stable` moves: with each released version, forward only

Decided by the user on 2026-12-27, when the repo moved to gitflow. How a release runs is in
[`CONTRIBUTING.md`](../CONTRIBUTING.md), "Branches and releases"; here is why.

[DECISION: **gitflow with semantic versions**, in the user's words: "we want to use gitflow with
semver, period. we adapt the rest. we can install dev builds locally if we want speed. we need to
adapt our way of working to the professional standard so i can use the same tools at work." It beat
gitflow with dated releases, which had been advised because nothing here has an interface that a
major could break. The answer to that is to ask the question from an installed machine: does its
owner have to act?]

[DECISION: **the user's own machine follows `develop`; the installers and every other machine follow
releases.** In their words: "if we are talking about agent skills and orchestration and herdr i want
the results installed right away. if that needs power user linux setup to do it, that can run from
the develop branch locally as we develop. i don't want to wait for features on this machines which
is the heart of all our opeartions and ideas."]

[DECISION: **nothing runs on a schedule.** The user, 2026-12-27: "i don't know if i want all the
scheduling, it makes me need to remember more things, and my mind is already encumbered with too
many." It ends the weekly promotion of 2026-09-29, below, and it beat a Monday run that would have
tested `develop` and opened an issue when a release was overdue. What that promotion was for still
holds: `stable` once fell three weeks behind while nobody looked. So whoever finishes work worth
releasing offers the release. The container build now runs only for a release, so a break that comes
from an upstream is found then.]

[DECISION: **a version tag publishes, not a push to `master`.** The tag is the one deliberate act of
a release. A session that pushes to `master` out of habit publishes nothing. The price is a tag that
may exist without `stable` following, when a gate fails on it; the repair is the next patch.]

[DECISION: **the versions stay below 1.0, and the first is 0.2.0.** The user, 2026-12-27: "to me 1.0
is a very polished product, and many of ours are local or speculative ones. pulse hasn't even
finished figuring out the audience and the os variety to cover and how." So a minor may break
something and a patch never does, "usually a pre-1.0 scheme means any minor can break api". It beat
1.0.0, which would have told a major from a minor. 0.2.0 rather than 0.1.0, because the
`pyproject.toml` of every dated release says 0.1.0, so `spowse --version` could not have told them
apart.]

[DECISION: **the rules for moving `stable` are in `tasks/stable.py`, not in the workflow**, so that
unit tests run them against a real git repository. It refuses a candidate, a tag whose
`pyproject.toml` says something else (every date tag), a commit outside `master`, and a move that is
not forward.]

### What it replaced: weekly, with a date for a name

Settled 2026-09-29, in force until 2026-12-27. At that point `stable` was 231 commits and three
weeks behind `master`. The one-line URL served an `install.sh` that still cloned into `~/projects`
and had no `--dev` and no `self.update`, while the README described all three. `devcontainer.yml`
had last been dispatched on 2026-09-08. The gates were never what failed. Two of the three already
ran green on every push through `ci.yml`, and only the container smoke test was waiting for someone
to dispatch it.

What was compared: the other repos in the family, and comparable tools, which fall into five
patterns (default-branch HEAD, a moving named ref, immutable tags resolved at install time, channel
manifests, consumer pins).

[DECISION, replaced 2026-12-27: **a weekly schedule rather than the `push` trigger.** Either one
stops `stable` going stale. The schedule also leaves the heavy container build off every push, and
gives a regression a few days to be noticed before it reaches a fresh machine. oh-my-zsh's update
cooldown and omarchy's month-behind mirror use the same kind of lag. Dispatch still promotes sooner
when that is wanted. A `pending` job asks the host where `stable` is, so a week with nothing new
builds nothing and cuts no duplicate version tag.]

[DECISION: **`stable` stays a tag, and does not become a branch.** omakub, the closest analogue,
uses a `stable` branch. Git's own `git tag` documentation calls moving a published tag "the insane
thing". The usual argument for a branch is that `git pull` breaks on a moved tag, and it does not
apply here. A `--branch stable --depth 1` clone's only refspec is `+refs/tags/stable:…`, and that
refspec is forced (see the pull pitfall above, re-probed 2026-09-29). Switching would leave every
existing clone with a refspec naming a tag that no longer moves. Or, if both were kept, there would
be a branch and a tag both called `stable`, which makes the raw URL ambiguous.]

[DECISION, replaced 2026-12-27: **an immutable calver tag per promotion, `vYYYY.MM.DD[.N]`.** Moving
tags leave no history on the host, so before this nothing recorded what a machine installed on a
given day. The `install.sh` comment's promise of "the same bytes tomorrow" was also false for a
moving ref. Calver rather than semver, because this repo is an application installed onto a machine,
with no API for a major version to break. repo-tasks' semver is right for repo-tasks because it is a
library resolved into other environments. No GitHub Release is cut; the tag list is the record. The
version tag and the `stable` move go out in one `--atomic` push, and the version tag is pushed
without `+`, so an existing name is refused rather than overwritten.]

[DECISION: **forward-only.** `publish-stable` refuses when the current `stable` is not an ancestor
of the commit being promoted. `self.update` pulls `--ff-only`, so a sideways move would strand every
installed checkout behind a pull that fails.]

[DECISION: **both installers print the full SHA and commit date** before `bootstrap.sh` runs, as
`get.docker.com` does with the commit it was built from. A moving ref says nothing about which code
a machine got; the line in the terminal does.]

[DECISION: **the docs site keeps building from `master`.** Until 2026-12-27 it could therefore
describe an installer the published URL did not serve yet. Now both show the last release.]

Rejected without much weighing: resolving the newest version tag on the client, which is Homebrew's
shape and would mean more installer and `self.update` code for no gain over a server-side pointer;
and a channel manifest in the style of rustup or k3s, which is built for several channels when there
is one.
