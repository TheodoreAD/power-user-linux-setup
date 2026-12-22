---
status: in-progress
updated: 2026-12-21
---

# Porting the Python helpers to JavaScript

## Context

The user, 2026-12-21: "let's try to see if we can do everything in javascript, and test whatever you
need first. use subagents if needed for the tests and rewrite." And: "the timeline doesn't need to
be updated every second". `git`, `gh` and Herdr stay; `glab` may follow.

The decision and its reasons are in `plans/2026-12-20-herdr-setup-shape-and-maintenance.md` ("Own
everything"). This plan is the inventory of what is ported and how it is checked. The three probes
(file mtime and size, a read from an offset, the process tree) were run against the real app and all
passed: see "Probe results" below.

## State, 2026-12-21: ported and merged, not yet seen running

All four Python helpers are gone from the repo: `namer.py`, `sources.py`, `herdr_sessions.py`,
`shell_layout.py` and `session_data.py`, with their generators. What replaced them is in
`config/herdr-app/mods/herdr-sessions/` and `session-panel/` (`core/` pure, `flows/` over a Host,
`host.js` the one Herdr import), the single-source `config/herdr-app/shared/` with its
`inv herdr.sync-shared` and a gate test against drift, about 4,250 golden cases written from the
Python before it was deleted, and a QuickJS runner over the pure goldens under two QuickJS builds.
The differences from the Python are in the merge commits' bodies (offset-less timestamps are null;
statusline snapshots under `~/.cache/claude-status`; the retired-plans cache is in memory).

**Proven since, 2026-12-22:** both mods run in the live app with no errors, `host.js` included, and
the shipped restore flow recreated a made-up space through the real `herdr-app` and `hc`. The
details, and what still needs the owner's eyes, are in `plans/2026-12-21-herdr-deploy-and-look.md`.

**Still not proven:** the Plans tab against a real `plans.py` in the app, and the macOS command
strings, which are asserted as text only. The probe table below is the part worth keeping when this
plan retires.

## What the mod API gives, read from `herdr.d.ts` 2026-12-21

This corrects the plan's earlier reading, which looked only at `gpui-kit`'s `fs/promises`.

- **`exec(command, args, { cwd, on, timeout })`** runs a program with the user's real environment
  (HOME, PATH, auth). **No stdin.** Output is capped at 8 MiB, the timeout defaults to 30 s and tops
  out at 10 min, and it **rejects when the program cannot start**. `on` runs it on another machine
  through herdr-core, so a mod can ask a remote space for its git state with the same call.
- **`hc(args)`** runs herdr-core's CLI directly, `--json` for machine output. This replaces the
  Python's own `subprocess.run(["hc", "connect", "--json"])` and most of `herdr-app do`.
- **`readTextFile(path, { on })`**: UTF-8, **at most 1 MiB**, `null` if absent, off the UI thread,
  also on a remote machine. **`writeTextFile(path, text, expected)`** writes only if the file still
  matches `expected` (null creates), atomically. A stale snapshot rejects, which is a
  compare-and-swap, so two writers cannot clobber each other.
- **`home()`**, **`appHome()`**, **`checking()`** (true while `herdr-app check` loads the mod;
  `init` runs for real there, so a mod guards side effects).
- Also `fs/promises` (readFile, writeFile, readdir with name and isDirectory only, exists, mkdir,
  unlink, rmdir), `os`, `process`, `net`, `websocket` from `gpui-kit`. No `stat`.

What follows from it:

- **A transcript is never read whole with `readTextFile`**: Claude Code transcripts run to many MB
  and the cap is 1 MiB, so the offset read (probe 2) is required, not an optimisation.
- **The auto-namer cannot pipe a prompt to `claude -p` on stdin**, as `namer.py` does. It passes the
  question as an argument instead (`claude -p "<question>"`), which has a length limit per OS to
  check.
- **`exec` takes no environment**, so `HERDR_NAMER_COMMAND` style overrides are read with the mod's
  own settings, not the process environment. That override today takes "the question on standard
  input and prints the name" (`namer.py`'s docstring); with no stdin it becomes a command that takes
  the question as its last argument, a **documented change of the override's contract**, recorded
  when the namer is ported.

## Inventory

Classes: **pure** (data in, data out, ported as is and tested on Node), **host** (needs `exec`,
`hc`, `readTextFile`, `writeTextFile`; the call goes through one injected seam), **Python-only**
(uses a stdlib module with no JavaScript counterpart, so something is written).

| **Python module (non-blank lines)** | **Does**                                                                                                        | **Class**                               | **JavaScript home**                                  |
| ----------------------------------- | --------------------------------------------------------------------------------------------------------------- | --------------------------------------- | ---------------------------------------------------- |
| **`session_data.py` (1,205)**       | Transcript parsing into turns, calls, tokens, cost; subagents; the plans list; file change counts; call details | pure, with host reads and diffs         | `session-panel/core/*.js`, `session-panel/host.js`   |
| **`shell_layout.py` (606)**         | Lexes and lays out a shell command for display, colours embedded Python and shell                               | **Python-only** (`tokenize`, `keyword`) | `session-panel/core/shell-layout.js`                 |
| **`herdr_sessions.py` (540)**       | `hc` calls, the process-parent table, snapshots of the layout, restore plan, resume command lines               | host (processes, files)                 | `herdr-sessions/core/*.js`, `herdr-sessions/host.js` |
| **`namer.py` (221)**                | Decides which tabs are due a new name, asks a model, tidies the reply, keeps state                              | pure core, one host call (model)        | `herdr-sessions/core/namer.js`                       |
| **`sources.py` (96)**               | Reads a Claude Code session out of a transcript; locates the transcript for a session id                        | host (files), pure parse                | `herdr-sessions/core/transcript.js`                  |

Python standard-library modules with no direct counterpart, and what replaces each:

- **`tokenize` and `keyword`** (colouring a Python snippet inside a shell command): a small
  hand-written lexer for the Python subset that appears in a `python -c` or a heredoc, tested
  against what `tokenize` produced on real commands (a golden file). A full Python tokenizer is not
  the aim.
- **`difflib`**, used twice in `session_data.py`: `SequenceMatcher(...).get_opcodes()` counts lines
  added and removed per edit, and `unified_diff(old, new, n=2)` gives the hunks the panel shows.
  Matching the golden files exactly means porting `SequenceMatcher`'s longest-matching-block choice,
  not writing any diff, since a Myers diff picks different (equally valid) blocks and the counts
  differ on some inputs. About 150 lines to port and test; if the user would rather accept a
  different but correct diff, that is a decision to put to them, with the golden cases that change.
- **`hashlib`**: a single use, naming a one-minute cache file for the retired-plans query by a hash
  of the working directory. A short string hash or a slug of the path does it; no cryptography.
- **`importlib.util`**: only loads sibling Python files (the herdr-sessions helper from the session
  panel, and `shell_layout`). Plain ES module imports replace it, and the duplicated loading goes
  with it.
- **The `plan-conveyor` call** (`ask_plans_py`): the mod `exec`s `python3 <skill>/scripts/plans.py`,
  as the panel already does for `guide`. A friend without `plan-conveyor` has no Plans tab and a
  hint (already a settled rule), so this does **not** make Python a dependency of the product.
- **`argparse` commands** (`save`, `list`, `restore`, `pending`, `plans`, `session`, `call`,
  `history`): the `herdr_sessions.py` and `session_data.py` files also run from a terminal. In
  JavaScript the same entry points become the mod's commands (`herdr-app do herdr-sessions.save` and
  so on). **A terminal CLI without Herdr is lost** unless a probe shows a standalone runtime, which
  the product does not need; the plan treats this as the one deliberate loss and the user is told.

## How parity is proven, and what leaves when

**Characterisation first.** Before any module is ported, the Python is run over a set of fixtures
(transcripts of every shape the parser meets, synthetic and with no private content; snapshots; plan
files; shell commands) and its JSON output is stored beside the fixture as a golden file. The
JavaScript must reproduce it byte for byte, in a `node:test` suite that lives in the repo. A
module's Python file is deleted in the same commit that makes its golden tests pass and the mod's
`main.js` stop calling it, never earlier, so there is no point where both are live or neither is.
The fixtures are generated from the Python once and committed; they stay as the regression suite
after the Python is gone.

**Where a golden file would encode a bug**, the difference is looked at and decided case by case and
the decision written in the commit, not smoothed over.

## Structure, whatever the port finds

One folder per mod; `core/` holds pure modules (no `exec`, no `fs`, no clock), `host.js` is the only
file that imports the API and exposes it as plain functions (`run`, `readText`, `writeText`, `now`,
`hc`) so tests pass fakes; `main.js` wires them to the view. Everything JSDoc-typed and listed in
`config/herdr-app/tsconfig.strict.json` when the file is created. The JavaScript conventions skills
(`javascript-conventions-taudelta`, `javascript-testing-conventions-taudelta`, being authored in
`agent-skills`) decide the details; this plan does not pre-empt them.

**Refresh rate**: the user says slow is fine, so the timeline polls on the order of every 10 s and
on Herdr's own events where it reports one, with a manual refresh; no per-second loop. Cache the
parsed state keyed by (path, size, mtime) so an idle session costs one `stat`.

## Order

1. Probe results: done, recorded below.
2. Fixtures and golden files from the Python, one module at a time, smallest first: `namer` (221)
   and `sources` (96), then `herdr_sessions`, then `shell_layout`, then `session_data`.
3. Port each against its golden files; delete its Python in the same commit.
4. Remove `uv`/Python from `main.js`'s `python()` helper, the `[packages]` entries that exist only
   for the helpers, and the docs that tell a person to have Python.

## Probe results, 2026-12-21

**Verdict: all three work from a JavaScript mod, so no Python and no compiled helper.** Measured
through a real mod on Windows 11 (herdr-app 0.1.21) and plain commands in WSL Ubuntu-24.04; macOS is
from documentation and untested. The raw evidence and the probe mod are local (a session
scratchpad); what follows is what the port needs.

- [DECISION: **the helpers are ported to JavaScript.** Each of the three is one small per-OS command
  builder behind `host.js`, not a dependency. Nothing is a single portable command.]
- **Windows uses `powershell.exe` 5.1**, which every Windows 11 has, not `pwsh` (a scoop install
  here and slower), and not Git's `usr/bin` tools (`stat`, `tail`, `ps` resolve only because Git's
  folder is on this machine's PATH, and Windows' own `sort` and `find` shadow Git's). Linux, WSL and
  macOS use `stat`, `tail` and `ps`.

| **Need**                         | **Windows (`powershell.exe -NoProfile -NonInteractive -Command`)**                                                          | **Linux / WSL**                             | **Measured (Windows)** |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- | ---------------------- |
| **stat one file**                | `[IO.FileInfo]` with an `Exists` test, then `LastWriteTimeUtc` as Unix ms, and `Length`                                     | `stat -c '%Y %s' path`                      | 125 to 160 ms          |
| **list `*.jsonl`, newest first** | `Get-ChildItem -LiteralPath dir -Filter *.jsonl -File \| Sort-Object LastWriteTimeUtc -Descending`, printing ms, size, name | `stat -c '%Y %s %n' -- *.jsonl \| sort -rn` | about 200 ms, 30 files |
| **read from byte offset N**      | `[IO.File]::Open(p,'Open','Read','ReadWrite,Delete')`, `Seek`, `CopyTo([Console]::OpenStandardOutput())`                    | `tail -c +<N+1> path`                       | about 130 ms           |
| **process table with start**     | `Get-CimInstance Win32_Process`, printing pid, ppid and `CreationDate`; the pid-0 row carries the boot time                 | `ps -axo pid=,ppid=,lstart=`                | 430 to 740 ms          |

Things the port must design around, each measured:

- **Resume at a line boundary.** An offset inside a multi-byte character decodes to a leading
  U+FFFD. Record the offset after the last `\n` read, never the file length.
- **`exec` truncates at 8 MiB silently, with exit code 0.** Read in chunks well under that, and
  check the byte count against what was asked for.
- **Open for read with share mode `ReadWrite,Delete`.** `[IO.File]::OpenRead` fails while Claude
  Code holds the transcript open.
- **A missing file returns exit 0 and the 1601 epoch** unless the script tests `Exists` first.
- **Set `[Console]::OutputEncoding` to UTF-8 (no BOM) for any script that prints a file name**, or
  an accented name comes back as U+FFFD. Raw byte streams are unaffected.
- **Quote with single quotes inside the `-Command` string, doubling any `'` in a path.** A command
  line over about 40,000 characters is rejected.
- **The real largest transcript is 516 MB** (193 transcripts, 1.8 GB, in 21 folders; at most 30 in
  one folder). Reading one whole is out of the question, so the cached offset stays, and
  `fs.readFile` of even 20 MB stalls the script's timer for about 0.25 s. `readTextFile` refuses
  over 1 MiB.
- **The mod has no pid, no ppid and no start time** (`process` exposes `run`, `exit`, `nextTick`,
  `platform`, `arch`). A terminal's pid comes from `hc get <terminal> --json`; `hc ls` does not
  carry it. Whether a session registry's `procStart` can replace the boot-time check for pid reuse
  is unverified.
- **`fs/promises` writes only under `~/.config/herdr-app`**, and a `capabilities.fs.write` list in
  `mod.json` was not honoured on the run. The mod's own state lives there; anything else is a write
  through `exec`, which the port avoids.
- **Not in the shell:** `TextDecoder`, `TextEncoder`, `Intl`. Present: `Buffer`, `atob`, `btoa`,
  `crypto`, `fetch`, `URL`, `performance`. So date and number formatting is written by hand, and
  `crypto` may cover the one `hashlib` use.
- **A mod runs only when placed.** `herdr-app check` renders once and cannot run async code; its
  `init` does run for real, so side effects sit behind `checking()`. Tests therefore run on Node
  against fakes, not in the app.

**A mod cannot import outside its own folder** (probed 2026-12-21 with a UI-less mod and a dynamic
`import()`): `../../shared/x.js` and a sibling mod's `../other/x.js` both fail with "resolves
outside the application directory". So code two mods need is **copied into each of them**, which is
what `shared/creature.js` already does at deploy time (`tasks/herdr.py` writes it into three
upstream mods' `views/`). For our own mods the copies must also exist in the repo, or the tests and
`tsc` cannot resolve the import. The design that follows from the user's rule on generated files
(the generator and its output land together, the check runs in the gate, early, never gitignored):
**`config/herdr-app/shared/` holds the single source of each shared module; a repo task writes a
committed copy under every consumer mod's own `shared/` folder, and the gate fails on a copy that
differs from its source.** Edit the source, never a copy; a header on each copy says so. The modules
both the session panel and `herdr-sessions` need are the OS command builders (stat, list, read from
an offset, the process table), the ISO time parser, the error classes and the JSON guards, all pure
and all already in `herdr-sessions/core/`.

**The mod engine is QuickJS, not V8.** Herdr's `Cargo.toml` (read in the research clone of
`herdrdev/herdr-app`, 2026-12-21) builds the shell on `rquickjs` over `quickjs-jit`, with LLRT's
Node-like modules, and the app's own `AGENTS.md` says there are no Node APIs and no `setTimeout`.
Tests under `node --test` run on V8, so a green run proves the logic and not the engine:
`Date.parse` accepts different non-ISO strings, `Intl` and `TextDecoder` are absent (confirmed by
the probe), and a V8-only builtin or regex feature would pass here and throw in the app. So the port
is written to a small, deliberate subset: the ISO timestamps Claude Code writes are parsed by a
function of ours, never `Date.parse`; no `Intl`, no `TextDecoder`; regexes without lookbehind or
named groups unless tested in QuickJS. **To close the gap, the pure `core/` modules' golden tests
also run under QuickJS** (a pinned `quickjs` build run from a test, or `quickjs-emscripten` from
Node), so a divergence fails the gate and not a friend's machine. That runner is not built yet and
is the first item of the port; whether a pinned QuickJS can import the ES modules of `core/`
unmodified is **unverified**.

**`exec` does not block the UI**: a 50 ms timer kept ticking through a 4.3 s call (largest gap 74
ms), and the app answered `herdr-app status` as fast during the call as outside it. Animation
smoothness was inferred, not looked at. At one call per 10 s the heaviest (the Windows process
table) is 1 to 7 % of one core and the rest under 2 %.

**Not verified:** any of this on native Linux or macOS with Herdr running; `/proc` reads from a mod;
the `procStart` idea; and a Windows machine without Git for Windows (every command above avoids
Git's tools, but the probe machine has them on PATH).

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `mod-api-probe-results-need-a-home` (the probe results, the part worth keeping, and
what is still unproven). The port itself is landed: its inventory and its order are the code in
`herdr-sessions` and `session-panel`, and the lessons are in the `herdr-mods-taudelta` skill. Not
migrated: the parity method step by step, which the golden files show.
