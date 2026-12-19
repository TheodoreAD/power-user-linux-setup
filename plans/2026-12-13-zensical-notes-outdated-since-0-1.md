---
status: idea
updated: 2026-12-13
source_repo: personal/nexus
source_session: c58f34e2-d318-4a58-bdd4-b155b791ca9a.jsonl
source_moment: 2026-12-13T14:27:00Z
source_plan:
---

# Zensical notes outdated since 0 1

## Context

`contributing/zensical.md` records behaviour verified on zensical 0.0.44–0.0.59. Latest is 0.1.6
(2026-12-08), and the pin is 0.0.44. Its "small native allowlist" section names seven plugins; 0.1.6
accepts many more, including `blog`, `rss` and `social`.

## Evidence

A throwaway Windows build of zensical 0.1.6 on 2026-12-13 built `blog`, `rss` and `social`; the
plugin list was read from the source at tag `v0.1.6`. Not re-tested there: every other claim in the
file, and anything on Linux.

## Open questions

[NEEDS CLARIFICATION: bump the pin to 0.1.x now, or wait for the stable release planned about
February 2027?]

## Recommended direction

On the next zensical bump, run the file's own re-verification checklist and rewrite the sections
that no longer hold.
