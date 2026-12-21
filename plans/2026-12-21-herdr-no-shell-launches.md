---
status: planned
updated: 2026-12-21
---

# Herdr mods: no shell code, as few launches as possible

## Context

The user, 2026-12-21: "i would like zero bash or powershell or any other shell code. optimize
everything to launch as few shells as possible, windows has no forking and that kills performance. i
know on mac or linux forking makes that irrelevant, but on windows that is a serious issue ... we
want the best ux for people adopting this on windows too." And: "we would like to reuse as much as
we can from herdr and have as few dependencies as possible, so keep adding the knowledge to our
herdr dev skill."

Why it matters, measured the same day: the session panel launched PowerShell per file, 41 times a
poll, about 7 to 10 s a read (the listing bug is fixed and pushed). A launch is 121 ms for
PowerShell against 28 to 33 ms for `hc` or `curl.exe`, inside the engine. Everything found is
written up in the `herdr-mods-taudelta` skill, `references/files-and-processes.md`; read that first.

What a mod can and cannot do natively is settled by probe: no `stat`, no ranged read, no process
list, and `fetch` does not read `file://`. Herdr's own `hc file read --offset N --limit M --json`
returns `{first, last, lines, text}` (total lines, and the lines from N, 8 MB at most, `--on` a
remote machine).

## Correction, same day: hc file read cannot read the big transcripts

`hc file read` refuses a file over 64 MB ("is over 64 MB"). The transcripts here are 516 MB, 267 MB
and (a subagent's) 164 MB, so step 1 below cannot rest on it alone. The options, for the user:
`curl.exe` as the one reader (bytes, any size, `-I` for size and time, several files per launch, 17
to 33 ms, a program every supported OS ships, one dependency), or `hc file read` up to 64 MB with
`curl` above it (two paths and the dependency anyway). Recommended: `curl` only, one code path.
Steps 2 to 6 are unaffected. Read this before the Design section.

## Design

Today: `shared/os-commands.js` builds `sh` and PowerShell lines; `shared/os-access.js` runs them
(`statFile`, `readFrom`, `listJsonl`, `listTree`, `processTable`, and a remove) for `session-panel`
and `herdr-sessions`.

1. **Read a transcript with `hc file read` and a line cursor**, not a byte offset and a shell. The
   stamp that says "unchanged" becomes the file's `lines`. Hold back a last line that does not end
   in a newline. This also gives remote terminals a way in (`--on`), which the panel refuses today.
2. **Listing a folder is `readdir`**, which needs no launch. A subagent's state is its `.meta.json`
   through `readTextFile`, which needs none either. Read a subagent's transcript only while it is
   running or has not been read to its end, one `hc` call each, so a finished one costs nothing.
3. **Gate the poll on Herdr's own agent state** (`terminals()[i].status`, `status_ms`, `turn`): no
   read while the agent is idle and nothing changed, one more after it stops.
4. **Map terminal to session by folder first**: read `~/.claude/sessions/*.json` natively; one live
   session with the terminal's `cwd` is the answer with no launch. Only when two or more share a
   folder run the process table, once per terminal switch, cached. That is the one launch left, and
   the user accepted it ("Yes: only when sessions share a folder").
5. **File removal is `unlink`**; there is no `rm`.
6. Delete `os-commands.js`'s shell builders and their tests as each use goes; keep the parsers that
   still have a caller. The listing bug and its test go with the PowerShell listing.

## Decided, and not

- Decided by the user: no shell code; reuse Herdr; as few dependencies as possible; the rare
  process-table launch on a shared folder is acceptable.
- `curl.exe` is not used: it works (stat, ranged read and several files in one launch, 17 to 33 ms)
  but it is a dependency Herdr's `hc file read` makes unnecessary. Kept in the skill as the batching
  fallback if `hc` proves too slow for many files.
- Not decided: the process-table launch itself is still PowerShell on Windows; a Herdr API for a
  process tree, or `stat` and ranged reads, would remove it. A short written request to Herdr was
  offered and not yet answered; nothing is sent to them without the user's say-so.

## Open questions

- Does `hc()` from a mod cost a launch? Measured 28 ms for `hc ls`, 61 ms for a tail read of a 32 MB
  file, so it is cheap either way, but whether it is in-process was not shown.
- How slow is `hc file read` on a 500 MB transcript (the largest seen was 516 MB)? Counting its
  lines may dominate; measure before relying on it for the first read.
- A first read of a big session: `--offset 1` returns at most 8 MB, so the cache must be built over
  several calls. The panel already spreads a huge first load over polls.

## Recommended direction

Build 1 to 5 in that order, each with its test and a gate run, and measure launches per poll in the
app after each (the host timing trace in the skill). Then update the skill with what the numbers
were and retire this plan.
