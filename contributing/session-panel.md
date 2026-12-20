# The Herdr session panel: why it is shaped this way

The panel (`config/herdr-app/mods/session-panel/`) shows the focused terminal's Claude Code session
as a prompt timeline, and the plans of its repo. What it does is in
[docs/herdr.md](../docs/herdr.md); what it reads is in the docstring of `session_data.py`. This is
what neither says.

## Constraints it was built to

- **It does not repeat the status line.** Context, cache, cost, limits, model, branch and dirty
  count stay in Claude Code's status line, which follows the user to every terminal and IDE. A
  per-session numbers card was offered and dropped for that reason.
- **It is cross-platform**: a standard-library helper, `pathlib`, an OS check where process lookup
  differs, and nothing Windows-only without an equivalent.
- **It needs no hook and nothing installed in Claude Code.** The mod runs the helper; Claude Code
  does not know the panel exists.

## Built here rather than adopting herdr-over9k

[herunan/herdr-over9k](https://github.com/herunan/herdr-over9k) has a timeline per prompt. It was
reviewed at `c7fa7ff` (v0.3.11, 2026-11-30, MIT) and not installed:

- It could not map a terminal to a session on Windows, and fell back to the newest transcript in the
  folder, so two sessions in one repo showed whichever wrote last.
- It covered about half of what was wanted: no PowerShell commands, no line counts, no subagents, no
  plans, and the whole transcript re-read on every change.
- **The timeline alone was safe with caveats; its full layout is not one to adopt.** The layout
  writes a rule into agents' instructions files, adds a hook and swaps the status line, updates
  itself from GitHub, and starts a headless Chrome with an unauthenticated debug port.

Borrowed from it: which transcript records are not the user's prompts.

`dissimulate/bettr` draws much the same timeline, from hooks. It has no licence, so it was read for
shape and no code was copied.

## How the data reaches the mod

- **The mod runs the helper on a timer; there is no server.** One panel does not justify a process
  that has to be started, secured and kept alive. The helper reads only what a transcript gained.
- **Through `uv run --no-project`, each time.** On Windows a bare `python` can be a PowerShell shim,
  which a mod's `exec` cannot start. `uv` adds about 50 ms to a run of 160 to 220 ms. On a machine
  whose security software inspects every new process, one long-running local server would be the
  change to make.
- **A terminal is mapped to its session through the process tree**, with the helper of the
  `herdr-sessions` mod beside it.

## Traps

- **`hc send --if idle` refuses a finished agent.** `hc` keeps calling it `done` after it has been
  looked at, while the app shows `idle`. Start checks the app's status itself and sends without
  `--if`.
- **The app's `terminals()` records have no `agent` field**, though `hc ls --json` records do. Start
  takes its target from `agents()`.
- **A theme's green and amber can be too pale to tell apart.** The ready dot is a fixed green, and a
  plan waiting for answers is a hollow ring, so shape says it too.
- **One model call writes a transcript record per block of its answer**, each repeating its token
  usage. Counted per record, a session reads about three times too high.

## Choices the user made

- Only the focused terminal's repo, repo and store plans, unscoped ideas left out.
- No inbox of blocked and done agents: the sidebar's Agents tab sorted by priority already is one.
- Open panels stay per space, not per agent, so switching agents does not resize the reading area.

## Testing Start without a click or a real agent

`hc run --bg` a script that prints `ESC ]7501;state=done:app=probe-agent ESC \` and writes the line
it reads to a file, then call the mod's `start()` from a temporary block in `tick` with `target()`
pointed at that terminal. The line arrives through the mod's own `exec`.
