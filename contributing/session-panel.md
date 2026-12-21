# The Herdr session panel: why it is shaped this way

The panel (`config/herdr-app/mods/session-panel/`) shows the focused terminal's Claude Code session
as a prompt timeline, and the plans of its repo. What it does is in
[docs/herdr.md](../docs/herdr.md); what it reads is in the comments of `flows/` and `core/`. This is
what neither says.

## Constraints it was built to

- **It repeats the status line, since 2026-12-20.** The user asked for "all the info we have today
  in the status line in the session timeline window as well", which reverses the first design. Once
  left to the status line: context, cache, cost, limits, model, branch and dirty count stay in
  Claude Code's status line, which follows the user to every terminal and IDE. A per-session numbers
  card was offered and dropped for that reason.
- **It is cross-platform**: one JavaScript data layer, with the per-OS commands (stat, a ranged
  read, a listing, the process table) in `shared/os-commands.js` and an answer to each of them for
  Linux, macOS and Windows, and nothing Windows-only without an equivalent.
- **It needs no hook, no Python, no `uv` and nothing installed in Claude Code.** The mod reads
  Claude Code's files itself; Claude Code does not know the panel exists. Only the Plans tab runs
  another program, plan-conveyor's `plans.py`, and is absent without it and a Python.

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

- **The mod reads on a timer in its own JavaScript; there is no server and no helper process.** One
  panel does not justify a process that has to be started, secured and kept alive, and it was not a
  Python helper any longer either (ported 2026-12-21, from `session_data.py`; the golden files in
  `tests/herdr_mods/session-panel/golden/` are what that Python answered and the JavaScript must
  still answer). The Python started through `uv run --no-project` on each poll, 160 to 220 ms a run
  on a machine whose security software inspects every new process; the JavaScript starts a program
  only for what a mod cannot do itself (`stat`, a ranged read, a listing, `git`).
- **Reading is bounded.** A mod's `readTextFile` stops at 1 MiB and `exec` cuts its output at 8 MiB
  with exit code 0 and no warning, so a transcript is read in pieces cut at the last newline, one
  load parses at most 64 MiB (a huge first load is spread over polls) and a line over 6 MiB is an
  error. The parse is kept in memory and written to the app's data folder at most every 15 s, so a
  restart continues from the last offset.
- **Polling is paced** (`core/polling.js`): no sooner than every 5 s, doubling to 30 s while the
  answer is unchanged, and not at all while the panel is hidden. Git's facts are cached 10 s,
  toolchain versions 5 min, the newest status-line snapshot 30 s and the terminal-to-session mapping
  60 s.
- **A terminal is mapped to its session through the process tree**, with `shared/claude-files.js`
  and `shared/process-tree.js`, which `herdr-sessions` uses too (one source each, copied by
  `inv herdr.sync-shared`).

## How the timeline is drawn

The user, 2026-12-20: more glyphs, fewer words for the stats, visual elements, commands that expand
and can be viewed, "an explorer feel", turns delimited in a pleasing way, and the tsukimori elements
only as a nice to have that leaves the theme's major colours alone.

- **One entry per tool call, detail on demand.** The timeline carries each call's kind, label and
  state; commands, outputs and diffs would be megabytes every few seconds, so `call` reads one from
  the transcript when its row opens. An answer for a session that has not grown is its stamp alone.
- **A command is labelled by its description**, which Claude Code's shell tools send and which reads
  better than the first line of a script.
- **Rows are drawn only for what is open**, and 15 turns at a time: Herdr interrupts a slow render.
- **Every section starts open and a long list is cut in the middle** (the user, 2026-12-20: "an
  ellipsis, to expand when many are visible"): a turn's first commands say what it set out to do and
  its last ones where it got.
- **A shell command is split for reading, in the data layer** (`core/shell-layout.js`), not in the
  views (the user, 2026-12-20: chained commands "on separate lines", with pipes and redirects
  highlighted, and "highlighting if it's running a python or powershell or bas script"). It is a
  lexer and a line splitter of our own, not a shell parser: it needs no dependency, it never fails
  on a command cut short, and being wrong costs a badly broken line, not a wrong run. The shapes it
  handles were taken from the commands this repo's sessions really ran.
- **A script tag means the command runs one**: an interpreter or a script file in command position,
  or given to a launcher or `&`. `git add x.py` and `rg python` have none.
- **A turn's order is the reply, then subagents, then the rest** (the user, 2026-12-20: "the
  subagents should be at the top"; and the replies "should be the first thing before the details,
  like subagents and commands and files, since that's the record of what's actually going on").
- **Glyphs come from CaskaydiaCove Nerd Font, as in the status line** (the user, 2026-12-20), with
  the mod's own icons (`icons/`) where the font is missing, so it needs no particular font.
- **The tsukimori share is small**: a creature at each turn and the agent's spirit in the header.

## How it looks

What the user settled over the looks of 2026-12-20. A new element follows these unasked.

- **Glyphs over words.** No "left", no "≈", no space inside a duration (`1h09m`), no decimals in the
  status lines' token counts. A tooltip holds the detail.
- **Everything in the header stands in a pill** with what it belongs to. Numbers have one colour and
  their units a fainter one; colour is left to glyphs, the model's name and git.
- **A glyph is never the colour of its text.** Those that stand for time share one muted blue that
  still shows (dim grey did not), wall clock and agent time have a glyph each, and a dollar sign is
  green.
- **No progress bars for the cache or the limits**: a pie for the context, a battery per limit. The
  bar under each turn was asked about twice and became a plain line.
- **Muted over contrasting.** Filled chips and bright bold names made the rest hard to read, and
  blue dividers did not belong to the theme.
- **A glyph has half a character of space after it**, by the drawn width of each glyph, and a row
  that wraps keeps its icon level with its first line.
- **A turn reads as one thing**: the reply flows from its prompt, a long one cut short, then the
  activity ribbon in a band across the card.
- **Creatures are original art, read at a glance** as a silhouette, in profile where it can be.
  Their cost ladder (`views/sprigs.js`) is fixed dollar steps, $0, 0.25, 0.75, 2, 5, 12 and 30, each
  creature about half as common as the one below. Checked on 2026-12-20 against 1,875 turns over 135
  days: half cost under $0.39, nine in ten under $4.63, 99 in 100 under $34, the most $140.

Judge a change on a picture of the running app (`inv herdr.shot`), not on the headless outline.

## Testing

`tests/herdr_panel/` renders a mod under node; see "Working on this repo's mods" in
[docs/herdr.md](../docs/herdr.md). `herdr-app check` alone sees only the first render, before any
data. The harness cannot tell how something looks, or what two mods do together: a shake of the seed
spirit passed there while the sidebar's creatures never changed.

## Traps

- **`hc send --if idle` refuses a finished agent.** `hc` keeps calling it `done` after it has been
  looked at, while the app shows `idle`. Start checks the app's status itself and sends without
  `--if`.
- **The app's `terminals()` records have no `agent` field**, though `hc ls --json` records do. Start
  takes its target from `agents()`.
- **A theme's green and amber can be too pale to tell apart.** The ready dot is a fixed green, and a
  plan waiting for answers is a hollow ring, so shape says it too.
- **The low bits of an FNV hash depend only on the low bits of its input.** `hash % 8` picked each
  creature, so a salt could deal only 8 different casts, one of them the old one. `creature.js`
  mixes the salted hash before taking it.
- **A background subagent's tool result arrives at its launch** and says only that it was launched.
  Its report is in its own transcript under `<session>/subagents/`, and whether it still runs is in
  the `.meta.json` beside it.
- **A subagent's transcript opens with attachments copied from the session**, keeping their times.
  Its clock starts at its first `user` or `assistant` record.
- **One model call writes a transcript record per block of its answer**, each repeating its token
  usage. Counted per record, a session reads about three times too high.

## Choices the user made

- A turn's cost at list prices stands in for its share of the 5 hour window. Closer would be how far
  the status line's `used_percentage` moved during the turn, which counts other sessions' use too
  and moves in whole percents.
- A long reply is cut short in place. A box of its own with a scrollbar was passed over: a scroller
  inside the panel's scroller.
- Only the focused terminal's repo, repo and store plans, unscoped ideas left out.
- No inbox of blocked and done agents: the sidebar's Agents tab sorted by priority already is one.
- Open panels stay per space, not per agent, so switching agents does not resize the reading area.

## Testing Start without a click or a real agent

`hc run --bg` a script that prints `ESC ]7501;state=done:app=probe-agent ESC \` and writes the line
it reads to a file, then call the mod's `start()` from a temporary block in `tick` with `target()`
pointed at that terminal. The line arrives through the mod's own `exec`.
