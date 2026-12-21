---
status: in-progress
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

## Decided 2026-12-21: shell only above 64 MB

The user, on `curl.exe` as the reader for big files: "are you sure that curl is the same in all
windows variants? what if someone sets an env var to make one version more accessible? a curl alias
might actually be the powershell command, instead of curl.exe from windows, or the git curl, right?"
Checked: this PC has two `curl.exe` on `PATH` (System32's Schannel build and Scoop's mingw build,
both 8.23), and bare `curl` is an alias for `Invoke-WebRequest` in Windows PowerShell 5.1. Probed
once, on one build, so not evidence for the rest. Then the user: "yes, shell only above 64 MB".

So: `hc file read` for every transcript up to 64 MB, `readdir` and `unlink` natively, the registry
by folder, and **the existing PowerShell or `sh` byte-range read for a transcript over 64 MB, and
nowhere else**. No curl. This replaces "Decided, and not" below where they differ, and the
"Correction" above: its options are settled, in favour of neither. Step 6 keeps `statCommand`,
`readFromCommand` and the process table (still a launch, by the earlier acceptance); it deletes the
listing builders.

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

## State, end of 2026-12-21

Done, each its own commit with the gate green:

- **Step 1, in both mods.** `shared/append-reader.js` is the one reader: a line cursor through
  `hc file
  read`, the byte-range shell read only for a file `hc` refuses. `session-panel` had it;
  `herdr-sessions` now has it too (`flows/transcript-reader.js` keeps a `ReadState` between looks,
  and "unchanged" is the transcript's line count, so the namer no longer stats).
- **Step 2, already so for subagents** (`listDir` and `.meta.json`), and the History listing is
  **removed**: nothing drew it, it needed file times, and times are the one thing a mod cannot get
  without a launch. `flows/history.js`, the service route, `listJsonl`, `listTree` and their shell
  builders are gone; `core/history.js` stays, pure and tested, for the History tab. To build the
  tab: list names with `listDir` and take each session's time from its last record, or ask Herdr for
  `stat`.
- **Step 5.** `herdr-sessions` makes folders and removes files with the engine's `mkdir` and
  `unlink` (`flows/file-actions.js`), tested over a real folder.

Not done, and why:

- **Step 3, poll gating on `status`/`status_ms`/`turn`.** The panel's delay already doubles from 5 s
  to 30 s while nothing changes, and a poll of an unchanged small transcript is one `hc` call (about
  30 ms), not a launch. The gain is one call per poll and the cost is a new coupling to Herdr's
  agent state, so it waits for a measurement in the app that says the calls matter.
- **Step 4, registry match by folder.** It cannot be done without the process table: a record in
  `~/.claude/sessions/` outlives its process after a crash or reboot, and "pid running, started
  since boot" is what tells a live one (`shared/process-tree.js`). A folder match would name a dead
  session. What is already true: `sessionForPid` keeps the answer 60 s, so the table is one launch
  per terminal switch a minute, which the user accepted.
- **`hcCall`** still pipes JSON-RPC into `hc connect` through PowerShell or `sh` (a launch per
  layout read), because `doc.get` has no CLI form (`hc schema` has it as an RPC method only) and a
  mod's `exec` has no stdin. A Herdr `hc doc get` would remove it.
- **Live check.** `inv herdr.install-mods` and `herdr-app status` showed `errors: []` after the
  reader commit; the launches per poll were not counted in the app.

## Recommended direction

Build 1 to 5 in that order, each with its test and a gate run, and measure launches per poll in the
app after each (the host timing trace in the skill). Then update the skill with what the numbers
were and retire this plan.

## Migrated to

Retired 2026-12-21; the work is done and the rest is carved out.

- **The rules and numbers** (launch costs, no shell code with its one exception, the line cursor,
  why curl is out, why a folder match alone is wrong, when to gate on agent status):
  `herdr-mods-taudelta`'s `references/files-and-processes.md`, in `agent-skills`.
- **The code:** `config/herdr-app/shared/append-reader.js` (the one reader, copied into both mods),
  `mods/herdr-sessions/flows/transcript-reader.js` and `file-actions.js`, and the session panel's
  `flows/transcripts.js`.
- **What was left, and the live measurement:** `plans/2026-12-21-herdr-no-shell-leftovers.md`.
- **Not migrated:** the options list for a reader of files over 64 MB (settled: shell above 64 MB,
  in the "Decided" section's wording the user gave), and the build order of steps 1 to 6 (done).
