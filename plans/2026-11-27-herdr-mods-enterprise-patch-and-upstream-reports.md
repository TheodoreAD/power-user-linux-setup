---
status: idea
updated: 2026-11-27
source_repo: personal/nexus
source_session: e883617e-cf83-430b-95ef-79f45e228745.jsonl
source_moment: 2026-11-22T22:55:26Z
source_plan:
---

# Herdr mods enterprise patch and upstream reports

Follow-ups on the Estro layout and munza's mods that `herdr/README.md` installs at pinned,
security-reviewed commits (munza/herdr-mods `1abf487`, jankeesvw/herdr-issues `15ffaad`). Three
things were found and deliberately left for later: Better Sidebar ignores GitHub Enterprise remotes,
better-files and better-config quote PowerShell arguments unsafely, and better-changes renders its
whole list at once.

## Context

- **GitHub Enterprise.** Better Sidebar's PR icons work only for `github.com` remotes. In
  `git/pr-status.js:31`, `githubRepository(url)` matches a hard-coded `github.com` pattern, so a
  remote like `git@ghe.example.com:team/repo.git` is skipped before any `gh` call. Setting `GH_HOST`
  or `gh auth login --hostname` cannot help, and the mod has no setting for it. The user deferred
  it: "we can do the github enterprise thing at some other time", then "keep the patch for after the
  initial install succeeds, and let's see how difficult that makes it to update this mod".
- **PowerShell quoting.** `psQuote` in better-files (`files/shell.js:6`) escapes only ASCII `'`.
  PowerShell also treats U+2018–U+201B as single quotes, so a crafted file or folder name can close
  the string and run code when expanded or opened. better-config has the same function, limited to
  mod folder names. The user only opens repos they create, so this was judged not worth a local
  patch: "i only open repos i create and work on with claude, do I have to patch the problem?"
- **Slow Changes list.** better-changes renders every changed file without virtualizing. With 445
  untracked files Herdr interrupted the render ("This view could not be re-rendered"). Worked around
  in the installed `mods/better-changes/mod.json` with `"settings": {"limits": {"files": 100}}`.
  [PITFALL: that workaround is in the installed copy only. Re-copying the mod from munza drops it,
  and `herdr/README.md` doesn't mention it yet.]
- **Updating patched mods.** munza's mods without a Go helper are installed by copying
  `mods/<name>/`, so any edit to an installed copy is lost on the next update. [DECISION: patches go
  in a fork or upstream, never into the installed copy.]

## Evidence

- Transcript `e883617e-cf83-430b-95ef-79f45e228745.jsonl` (nexus project):
  - 2026-11-22T22:54:55Z, the user: "what about github enterprise? can't we just configure an url?"
    The answer at 2026-11-22T22:55:26Z, beginning "No, neither works on its own. The mod drops
    GitHub Enterprise remotes before it ever runs `gh`", holds the patch design below.
  - 2026-11-22T23:29:28Z, the user: "keep the patch for after the initial install succeeds".
  - 2026-11-22T23:35:05Z, the user: "i only open repos i create and work on with claude, do I have
    to patch the problem?"
- The related, larger plan for a company version of this layout, which lists the same three fixes as
  its phase 1: `_unscoped/2026-11-25-professional-herdr-layout.md`.

## Open questions

[NEEDS CLARIFICATION: the GitHub Enterprise hostname to allow. Asked on 2026-11-22, not answered.]

[NEEDS CLARIFICATION: report the quoting bug and the slow Changes list to munza upstream, or keep
the fixes in a fork? Shared with the professional layout plan; one answer settles both.]

[UNVERIFIED: whether Branch PR handles Enterprise. It does its GitHub work in its own Go helper,
which wasn't read.]

## Recommended direction

1. **Report upstream first.** Open two issues on munza/herdr-mods: the `psQuote` bug (typographic
   quotes U+2018–U+201B, `files/shell.js:6` and better-config's copy) and the non-virtualized
   Changes list (445 files interrupts the render). Describe the class of problem, not a working
   exploit. An upstream fix needs no fork.
2. **Document the Changes limit.** Add the `limits.files` setting to `herdr/README.md`'s install
   steps, so a reinstall keeps it.
3. **Enterprise patch, once there is a hostname.** In a fork of munza/herdr-mods, pinned like the
   rest:
   1. **Allowed hosts.** `githubRepository` accepts a configured list of hosts (`github.com` plus
      the Enterprise host) and returns `host/owner/repo`. Keep it an allowlist, so the mod still
      never hands an arbitrary remote URL to `gh`.
   2. **Fork filter.** Strip the host before the fork check (`git/pr-status.js`, near line 166),
      because `nameWithOwner` from GitHub has no host.
   3. **Saved PR links.** Allow an optional host in the `branch.<name>.herdr-pr` pattern (near line
      120).
   4. **Fallback link.** Use the right host in the fallback PR URL at `views/spaces.js:625`. Minor,
      since `gh` normally returns the URL.
   5. **gh.** `gh auth login --hostname <host>` once, and pass `--repo host/owner/repo`.

   Offer it upstream as a pull request too; if accepted, the fork goes away.
4. **Check Branch PR's Go helper** for Enterprise support before calling the layout
   Enterprise-ready.

[DEFERRED: until the user works against a GitHub Enterprise instance. Nothing on this personal
machine needs it.]

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `enterprise-patch-and-upstream-reports`, whole.
