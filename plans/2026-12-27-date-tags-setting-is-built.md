---
status: idea
updated: 2026-12-27
source_repo: personal/repo-tasks
source_session: 0a2ba35e-9546-45ad-8028-4e919eecbc77.jsonl
source_moment: 2026-12-27T02:32:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# The setting for old date tags is built, not released

## Context

In `repo-tasks.toml`:

```toml
[tags]
not-versions = ["v20[0-9][0-9].*"]
```

It is merged into `develop` of repo-tasks, or about to be, and is in no release yet. It will be in
0.17.0, which waits for the user's yes. Raise the pin and add the setting together.

`semver.set-next` needs `--version` until 0.2.0 is tagged. `release-herald` does not read the
setting: it finds no previous release for 0.2.0.

## Open questions

None.

## Recommended direction

After `v0.17.0` is out: pin it, add the two lines, run `inv semver.verify` on `develop` and
`master`.

## Migrated to

`[tags] not-versions` is in `repo-tasks.toml` since repo-tasks 0.17.0 was pinned, and
`contributing/install-entry-points.md` says why the date tags stay.
