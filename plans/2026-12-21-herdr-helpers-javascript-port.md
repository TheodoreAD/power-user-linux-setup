---
status: idea
updated: 2026-12-21
---

# Porting the Python helpers to JavaScript

## Context

The user, 2026-12-21: "let's try to see if we can do everything in javascript, and test whatever you
need first. use subagents if needed for the tests and rewrite." And: "the timeline doesn't need to
be updated every second". `git`, `gh` and Herdr stay; `glab` may follow.

The decision and its reasons are in `plans/2026-12-20-herdr-setup-shape-and-maintenance.md` ("Own
everything"). This plan is the inventory of what is ported and how it is checked. The three probes
(file mtime and size, a read from an offset, the process tree) are being run against the real app;
their verdicts go in the "Probe results" section below when they land.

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
  own settings, not the process environment.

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

1. Probe results (running), then record the verdicts here.
2. Fixtures and golden files from the Python, one module at a time, smallest first: `namer` (221)
   and `sources` (96), then `herdr_sessions`, then `shell_layout`, then `session_data`.
3. Port each against its golden files; delete its Python in the same commit.
4. Remove `uv`/Python from `main.js`'s `python()` helper, the `[packages]` entries that exist only
   for the helpers, and the docs that tell a person to have Python.

## Probe results

(pending)
