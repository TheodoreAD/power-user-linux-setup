---
status: in-progress
updated: 2026-12-29
source_repo: ~/plans
source_session: 5f51a623-1d91-46b7-a6a5-44caa2621db9.jsonl
source_moment: 2026-12-29T12:16:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Lock file, upgrade and sync, and a user's own files from a git repo

## Context

The user, 2026-12-29, on whether to pin third-party versions:

> this should work like regular projects. we should have a lock file that is stable, and an upgrade
> command that has a dry run to show what it would upgrade, and an apply flag like we have with
> others for the agents to actually make the change. push back if this would create problems or it
> breaks the rule of least surprise. there should be like with uv a sync command for when manual
> modifications are made, such as adding or removing, but not upgrading wholesale, right?

And after it:

> there should be a way to point the setup to a git repo that has files in predetermined, convened
> locations, and absorb the overrides from there. my repo should not be in any defaults, it would be
> easy enough for an agent to find it and supply it via a command line option.

## The lock file

`setup.lock`, TOML, one table per platform, `name = "exact version"`. An npm global is
`"npm/<package>"`. Two places, read entry by entry:

1. `~/.config/power-user-linux-setup/setup.lock`, this machine's own, beside overrides.toml. Only
   what `inv upgrade --apply` moved, or `inv sync` had to lock, is in it.
2. `setup.lock` in the repo, shipped. CI's install jobs test it before `stable` moves to it.

A concrete `version` in overrides.toml beats both. `latest` there keeps its documented meaning: the
newest at every install, so not locked.

### What each method can lock

- **`uv-tool`** — the tool's own version, or the commit for one installed from git. Not the versions
  of its dependencies.
- **`deb-github`, and `archive`, `binary`, `deb-url` with `{version}` in the address** — exact.
- **`nvm`, npm globals** — exact.
- **`scoop`** — the version, and Scoop then holds the app. Scoop builds the download address of an
  older version itself, which fails for some apps, so a fresh install falls back to the current one
  and says so.
- **Skills** — APM's own lock, `~/.apm/apm.lock.yaml`, holds the exact commit per machine. Ours does
  not repeat it, so two machines can differ.
- **A version setup.toml names** — already exact; it moves with a release of this repo.
- **Not at all** — `apt`, `apt-repo`, vendors' installers, an address without a version, git clones,
  GNOME extensions, and an app that updates itself (`self_updates`). `inv upgrade` names each one
  with its reason.

## What each command does

- **`inv setup`** adds what is missing, at the locked version. It never takes a package that is
  there to an older version. Only uv tools move up to the lock, as setup has always moved them.
- **`inv sync`** makes the machine match the config and the lock. It adds and moves up at once.
  Removing something, or taking it back to an older version, is listed first and needs a yes or
  `--yes`. With nobody to ask it is skipped and said. A package without any lock entry gets one: the
  version just installed.
- **`inv upgrade`** shows what would move and writes nothing. `--apply` installs each one and then
  writes its entry, so the lock never names something that failed. .deb packages need sudo and so
  `--with-debs`, because the user decided on 2026-11-25 that this command runs without a password.
- **`inv self.update`** shows the upgrade, then asks, and only a yes applies it.
  `--upgrade-after=yes` applies without asking. When a pull changed `setup.lock` it names
  `inv sync`.

## How "installed by this repo" is recorded

`~/.local/state/power-user-linux-setup/receipts.json`, one entry per thing, not per section:
`apt:ripgrep`, `uv:keyring`, `scoop:fd`, `tool:go`. An installer writes one only when the thing was
absent before it ran and is there after. So a shorter `packages` list, or a package that changes its
method, leaves an entry nothing names, and that is what `sync` offers to remove.

Before a removal it looks again. A file must still have the digest written down, a folder the same
file names, a clone no local work, and apt must say in a simulation that nothing else would go too.
Otherwise the thing stays and the reason is printed.

A machine installed before this has no entries, so `sync` removes nothing there.
`inv sync --adopt <name>` writes the entry for one package on the owner's word.
installed-versions.json is no proof: it was also written for tools somebody had installed first.

A package left out only by PULSE_EXCLUDE_TAGS is kept: the variable is set per shell.

## The user's own files, from a git repo

`inv overrides.absorb --source <folder or git address>`, `inv setup --overrides-from`, and
`--overrides-from` on install.sh and install.py. The repo has one folder at its root:

```text
power-user-linux-setup/
  overrides.toml
  setup.lock
  home/<path below ~>    only files setup.toml seeds through config_files
```

The files are copied to `~/.config/power-user-linux-setup/`, and nothing remembers where from. One
that differs is shown and asked about. With nobody to ask, the run stops.

## Progress

Written on branch worktree-lockfile: tasks/lock.py, receipts.py, inventory.py, newest.py, sync.py,
upgrade.py, overrides.py, the installers' part, tests and docs. The shipped setup.lock was resolved
from upstream on 2026-12-29.

Next, in this order:

1. `inv quality.precommit` clean, with tests/unit/test_lock.py, test_sync.py, test_upgrade.py and
   test_overrides.py run. pytest waits for one of this machine's 4 shared worker slots, so run it in
   the background and never set REPO_TASKS_LEDGER_ON_TIMEOUT.
2. Commit by path, one concern each, with bodies and trailers. No push.
3. The whole check: a fresh clone in the scratchpad, HOME and USERPROFILE in a new folder there,
   following docs/updating.md and docs/configuration.md: `inv upgrade`, `inv sync --dry-run`, and
   `inv overrides.absorb` from a git repo. Nothing on this PC may be installed or moved.
4. session-harvest, `closing.py list` and `answer`, then the report to the driver with SendMessage.

[PITFALL: run read-only on this PC, `inv sync --dry-run` listed ~/.apm/apm.yml for removal, a file
APM reads on every run. No section declares it, so deploy.prune took it for an orphan too. It is in
deploy.declared_paths() now. The three old mod files of herdr-app it lists are real orphans.]

## Open questions

[UNVERIFIED: no install, move or removal ran for real, on Linux or on Windows; tests use fakes.]

[DEFERRED: skills in our lock, so that two machines get the same commit. APM reads a `ref`, but then
`ai.install-skills --skill` would no longer fetch what was just pushed.]
