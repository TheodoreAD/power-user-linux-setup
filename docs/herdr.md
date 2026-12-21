# Herdr

[Herdr](https://herdr.dev/) runs terminals and coding agents that keep running when its window
closes. This repo installs the desktop app on Linux, gives it the Estro layout and a reviewed set of
mods on Linux and Windows, and adds one mod of its own,
[herdr-sessions](#getting-spaces-and-claude-sessions-back-after-a-reboot), which brings spaces and
Claude Code sessions back after a reboot. Connecting another machine (a Windows PC and its WSL
distro) to Herdr over SSH is the `herdr-remote` skill's job, one of the
[agent-skills](https://github.com/TheodoreAD/agent-skills) that `[packages.agent-skills]` installs.

Herdr keeps its whole configuration as plain files in `~/.config/herdr-app/` (on Windows too) and
redraws itself within about a second of any change.

## Two products, don't mix them up

- **Herdr desktop app**: `herdr-app` (the window) plus `herdr-core` / `hc`, which run the terminals
  and agents and keep them running when the window closes. Extensions are **mods** (JavaScript, in
  `mods/`) and **layouts** (JSON, in `layouts/`).
- **Herdr TUI**: the original terminal app (`herdr` CLI, [herdr.dev/tui](https://herdr.dev/tui/)).
  Its extensions are **plugins** (`herdr-plugin.toml`), which do **not** work in the desktop app.
  Not installed here.

## Install

- **Linux:** `inv tools.install` installs the app and herdr-core (`[packages.herdr-app]` in
  `setup.toml`), with telemetry off (`HERDR_TELEMETRY=0`, and a seeded `settings.json`). It installs
  once: the `script` method skips a package whose `herdr-app` already exists, and the app updates
  itself after that. If its updater is ever turned off, nothing here updates it.
- **Windows:** the one-liner from [herdr.dev/download](https://herdr.dev/download/). It installs per
  user under `%LOCALAPPDATA%\Programs\herdr-app` and `%LOCALAPPDATA%\Programs\herdr-core`, adds a
  Start menu entry, and has no entry in Windows' installed apps list. The app updates itself.

  ```powershell
  powershell -c "irm https://releases.herdr.dev/app/install.ps1 | iex"
  ```

Then, on both:

1. Start Herdr once, so it creates `~/.config/herdr-app/`.
2. From a checkout of this repo, run `inv herdr.install-mods` (below). On Windows that works from
   the repo's own `.venv` (`.venv\Scripts\inv.exe`); there is no native-Windows `inv setup`.
3. Read `~/.config/herdr-app/AGENTS.md`. It is the full manual for agents working on Herdr's config
   (layouts, `keys.json`, `settings.json`, mods, the `herdr-app` CLI): ask an agent to read it first
   whenever it changes Herdr. Don't edit `AGENTS.md`, the `.d.ts` files or `frame/`: the app
   rewrites them.

Useful CLI:

- **`herdr-app status`**: errors and current state; run it after every config change.
- **`herdr-app check <mod folder>`**: validates a mod; a mod isn't done until this passes. On
  Windows, `herdr-app` is a GUI program: called bare from PowerShell it prints nothing and sets no
  exit code, even for a broken mod. Run it through
  `Start-Process herdr-app -ArgumentList 'check', '<folder>' -Wait -NoNewWindow -PassThru` (or from
  `inv herdr.install-mods`, which captures it properly).
- **`herdr-app shot <file.png>`**: a screenshot of the window.
- **`herdr-app commands`** / **`herdr-app do <cmd> <json>`**: list and run app commands.
- **`Ctrl+Alt+Shift+Esc`** in the app: emergency reset; sets the shown layout and `keys.json` aside
  and restores the default layout.

## Settings

`config/herdr-app/settings.json` is seeded on Linux before the first start and is the app's own
afterwards. On Windows, set the same values in Herdr's Settings or in
`~/.config/herdr-app/settings.json` by hand.

- **`"font": "CaskaydiaCove Nerd Font Mono"`, `"font_weight": 300`**: Cascadia with Nerd Font icons,
  drawn by the font itself (the Oh My Posh prompt, the Claude status line). The Mono variant keeps
  icons one cell wide. Weight 300 is the font's real Light face. Herdr falls back to its bundled
  JetBrains Mono if the name is wrong.
- **`"minimum_contrast": 1`**: leaves program colours as they are. Raise to `1.6` if some program's
  colours are unreadable on the theme.
- **`"telemetry": false`**: Herdr otherwise sends anonymous daily usage counts (version, OS, which
  agents, layouts, shipped mods and commands were used; never terminal content or names). Settings →
  Privacy shows each report. `DO_NOT_TRACK=1` or `HERDR_TELEMETRY=0` turns it off for one run.
- **`zoom`** is left out: it depends on the display. Set it per machine.

Every pane gets `TERM=xterm-256color`, `COLORTERM=truecolor` and `TERM_PROGRAM=ghostty`, so programs
use 24-bit colour. New terminals open in the login shell on Linux, and in `pwsh` on Windows when
PowerShell 7 is installed (Windows PowerShell 5.1 otherwise).

## Windows notes

- **Ctrl+Alt is AltGr** on Windows, so avoid Ctrl+Alt key bindings if you type characters with
  AltGr.
- **Herdr's background server keeps its PATH.** Restarting the window doesn't restart
  `herdr-core.exe serve`, so new terminals still get the PATH from when it started. Tools reached
  through `~\scoop\shims` work anyway. For a genuinely new PATH entry: quit Herdr, end
  `herdr-core.exe` in Task Manager (this ends every running terminal and agent), start Herdr again.
- **A restart can delete every space** (herdr-core 0.1.22, seen 2026-11-28; on 2026-11-30 the same
  version kept every space, with the same terminal addresses, across a Start-menu restart, so it
  doesn't happen every time). A terminal with `keep` should come back after a reboot as a shell in
  its last folder. But Windows shutdown ends the shells so that the core records them as normal
  exits (`exited`, exit code 1, in `%LOCALAPPDATA%\herdr-core\default\terminals.json`) rather than
  as lost. A normal exit closes the pane, an empty tab closes, and so does its space. The mods
  aren't involved: the exits are in the core's own records, all within seconds of the shutdown
  starting. herdr-sessions (next section) brings them back. `hc server stop` before a restart, from
  a terminal outside Herdr, may also keep them ("parks kept terminals; next core start gives them
  shells", `hc --help`); not tested across a real reboot.

## Getting spaces and Claude sessions back after a reboot

Herdr never reruns a lost program, so after a reboot every agent is gone even where the space
survived, and on Windows the spaces can go too (above). The **herdr-sessions** mod
(`config/herdr-app/mods/herdr-sessions/`) keeps a copy:

- **Every 2 minutes** while the window is open, it records every space, tab and split, and the
  Claude Code session running in each pane, in `~/.local/state/herdr-sessions/snapshots/` (the
  `state_dir` setting changes the folder; `$XDG_STATE_HOME` is no longer read, because a mod gets no
  environment variables). It writes only when something changed, and never an empty layout. The
  status bar shows **sessions saved HH:MM**, or the error.
- **Restore sessions** in the command palette (or a click on that label) shows what the newest
  snapshot from before this boot had, and **Restore** rebuilds it. Claude panes come back running
  `claude --resume <id>` inside the pane's usual shell, in the session's folder, so the pane stays a
  shell after Claude exits. A space that survived keeps its panes: where a pane's terminal held a
  session and is now an idle shell, Restore types `claude --resume <id>` into it, so the splits keep
  their sizes. A pane where any Claude is already running, or that reports itself busy, is left
  alone, and so is a session still running anywhere. Recreated splits come back in the same order
  and direction, not at their saved sizes. **Save sessions now** saves at once.
- **After a boot**, the first time the window opens, it opens the same Restore dialog by itself if
  there is anything to restore. It asks once per boot: Cancel, and it won't ask again until the next
  one (the palette command still works).

**List saved sessions** in the palette shows the snapshots and which are from before this boot.

The work is done in JavaScript: `core/` holds the pure functions, `flows/` the commands, and
`host.js` is the only file that talks to Herdr; the three are tested under Node and, for the pure
part, under QuickJS (`tests/herdr_mods/`). **There is no terminal command any more.** The Python
helper that used to run from a shell (`herdr_sessions.py list`, `restore --dry-run`, `pending`) and
`namer.py --dry-run` are gone, and what they did is in the palette: **List saved sessions** and
**Restore sessions** (which shows the plan before it does anything). No Python and no `uv` are
needed for this mod.

A pane's session comes from Claude Code's own record of each running session
(`~/.claude/sessions/<pid>.json`), matched to the pane through the process tree. The layout comes
from herdr-core's API (`doc.get` and `terminal.list`), reached by running `hc connect --json` in a
shell that pipes the requests in, because a mod cannot give a program standard input. On Windows
that shell is Windows PowerShell 5.1 (`powershell.exe`, in every Windows 11); elsewhere `sh`.

**Settings** are optional, in `herdr-sessions.json` beside Herdr's own `settings.json` (a mod gets
no environment variables, which is where the Python helper took them from):

```json
{
  "model": "haiku",
  "namer_command": "ollama run small",
  "state_dir": "/home/me/.local/state/herdr-sessions"
}
```

`model` is what `claude -p` is asked for, `namer_command` replaces `claude -p` for every session
(below), and `state_dir` moves the snapshots and the namer's memory. A setting that cannot be used
is shown in the status bar and nothing runs until it is fixed.

## Tabs named after what their session is doing

Claude Code titles a session once, from its first prompt. The herdr-sessions mod renames a tab when
its session has moved on. A turn counts when something was really asked or done, not a short "yes"
that ran nothing; a session is named again once two such turns have passed, or one and twenty
minutes, at most three tabs a run. The model sees the turns back to the last few that counted and
keeps the current name when it still fits. It is on unless you run **Turn session auto-naming on or
off** from the palette; **Name sessions now** names them all at once.

- **A name you typed is left alone**, and so is a session you named with `/rename`. Rename a tab to
  nothing to hand it back.
- **It spends from your plan.** A call is one or two thousand tokens of Haiku, well under a tenth of
  a cent at list prices, run as `claude -p` with no tools, settings or saved session.
- **Other agents** are read off their terminal's screen, and only named when `namer_command` in
  `herdr-sessions.json` says which model may see it: a command that takes the question as its **last
  argument** and prints the name. (It was `HERDR_NAMER_COMMAND`, which read the question from
  standard input; a mod can give a program neither an environment variable nor standard input, so a
  command written for that has to take its argument instead.) It then names every session, so a
  local model works too. The question is cut to 12,000 characters, which is below a Windows command
  line.

## Session panel

The **Session** button in the Estro tab bar opens a panel in the right-hand stack that follows the
focused terminal. Its **Timeline** tab shows the terminal's Claude Code session, one card per
prompt, newest first and the newest open.

**Every number in these lines has one colour**, its unit or sign fainter, and token counts are whole
(`2M`, `45k`); hover for the decimals. Colour is left to the glyphs, the model's name, git and the
green dollar sign. The glyphs that stand for time share one muted blue.

**The header** has the session's title, then two rows that hold what a status line would, less the
folder, which the sidebar names. The first is what the session did and where it stands: wall clock
time and agent time (the part spent waiting on the model, with a spark for its glyph), its cost,
prompts, subagents, commands, files changed and tool calls, the branch in a pill with what is
unpushed and uncommitted, and the version of each toolchain the project uses (Python from its
`.venv`; Node, Rust and Go when it has their project file). The second is what it runs on and what
is running out: model and effort; the context's tokens with a pie of the window filled; how long the
prompt cache lasts; for the 5 hour and weekly limits a battery of what is left and the time until it
resets (hover any of these for the percentage); then a pill of tokens read and one of tokens
written. The limits, the exact cost and the context's share are only told to a status line, so they
show once a status line script saves its input to `$XDG_CACHE_HOME/claude-status/<session>.json`, as
`config/statusline-command.sh` does.

**Tokens read come three ways.** _Cached_ was read back from the prompt cache, at a small fraction
of the input price. _Stored_ was read and saved to the cache for later calls, at 1.25 times the
input price for five minutes or twice for an hour. _New_ is the rest, at the input price and not
cached.

**The glyphs are the status line's**, drawn with CaskaydiaCove Nerd Font, which `inv fonts.install`
puts on a machine. Without it the panel uses its own icons and short words, and the code font.

**Between turns is a turn's heading**: its creature, when it began (the time today, `MM/DD HH:MM`
before that, the year too when it isn't this one; hover for the exact moment), its cost, how long it
took, its subagents, commands, files with lines added and removed, failed calls, tokens read and
written, and a moon with how long nothing happened before it.

**A card** holds the prompt and, when open, the reply under it (a long one cut short until you ask
for the rest), marked with an arrow, with the earlier replies folded below. The **activity ribbon**
has a band of its own under a line across the card: one segment for each run of tool calls of one
kind (yellow commands, green edits, blue lookups, purple subagents, red failures), wider for longer
runs; click a segment to open that call.

**The status line is empty inside Herdr**, since the panel shows the same. Both status line scripts
do this when `HC_TERMINAL_ID` is set; `CLAUDE_STATUSLINE=on` shows the line there anyway, and `off`
hides it everywhere.

**A turn's creature** is chosen by what the turn cost at the API's list prices: a sprout under
$0.25, a mushroom from there, a moth from $0.75, a fox from $2, a boar from $5, a bear from $12 and,
from $30, a stag spirit with light in its antlers. The cost is beside the time, and hovering the
creature says how many tokens were read and how much of that from the cache. A subscription is not
billed this way, and Anthropic does not publish how tokens count against the 5 hour and weekly
limits; list price is the closest measure of one turn's share, since it weighs output, cache writes,
cache reads and the model as they cost.

**Under the ribbon an open card** is a tree: Subagents, Commands, Files (grouped by folder),
Explored (reads, searches, web) and Other. The lists start open; a long one shows its first and last
rows (six for files), and `⋯ N more` shows the rest. Every row opens. A file shows the lines each
edit changed, and its segments how large the change is, on one scale that fills at 1,000 lines,
green for added and red for removed. The two arrows in the header open or close every turn, and the
palette also has **open the latest command and edit**, **open the latest subagent** and **the latest
command's output in a window** (bind `session-panel.latest`, `.subagent` or `.output` in `keys.json`
for a key).

**In Explored, a path is set off as code on its own ground**, and a search as its pattern and where
it looked. Regular expressions and globs are coloured by their parts, there and in commands: the
pattern of `rg`, `grep`, `sed` and `Select-String`, and what follows `-match`, `-replace` or
`-split`.

**A command is drawn as its steps**, one chip a line, with the `|`, `&&` or `||` that joins it in
the margin (hover it for what it means). Blocks and `case` arms are indented, and redirects stand on
their own ground. A here-string, a heredoc or a program given to `python -c` or `bash -lc` is a
block under the step that takes it, highlighted as Python, PowerShell or Bash; a commit message is
shown as prose. A block shows its first six lines and `⋯ N more lines` opens all of it in place, as
`⋯ N more steps` does for a long chain. A row that runs a script says so with a `py`, `ps` or `sh`
tag. Under the steps is the start of the output, with buttons to copy either and to open the whole
in a window.

**A subagent opens** to its kind, model, time and tokens, what it was asked (`⋯ N more lines` shows
all of a long request), every call it made (each opening like the session's own) and the report it
came back with. It reads as running until its own transcript says it has ended, not merely been
launched.

"In" is everything the model read, most of it usually from the cache. The counts are what the API
reported to Claude Code, so a call it does not record, such as writing a compaction summary, is
missing. The panel draws the newest 15 prompts; the row at the bottom shows 15 more.

Its **Plans** tab, there when the `plan-conveyor` skill is installed, lists the open plans of the
repo the terminal is in, from the repo and the plans store: what is in progress, planned or blocked
first, then the eight most recently updated ideas, each with when it was created (its file name's
date), when it was last updated and its open questions. Under them are the eight plans finished
last, retired ones included. Times of day come from git, the first and last commit of the plan's
file, and show only where they fall on the plan's own dates: a plan written before it was committed
here shows its date alone. It asks plan-conveyor's `plans.py`, so that skill has to be installed.
Click a plan that has open questions to read them. An in-progress plan's dot is solid green when no
question is open, so it is ready to be worked on, and a hollow amber ring while it waits for your
answers. Each plan has a **Start** button: it types one line into the focused agent, else the agent
pane selected last, unless that agent is working or blocked. The line sends it to the skill's
`clarify` guide (`plans.py guide clarify`), so the agent asks you the plan's open questions one at a
time and records each answer as you give it. **Session timeline** in the command palette opens the
panel as a dialog, which works in any layout.

It needs no hook, nothing installed in Claude Code, and **no Python and no `uv`**: the mod reads
`~/.claude/projects/<folder>/<session>.jsonl` itself, in JavaScript, and finds the terminal's
session the way `herdr-sessions` does (both mods share that code, see "Working on this repo's
mods"). It keeps its parse in memory and in Herdr's own data folder (`data/session-panel/`), written
at most every 15 seconds, so a refresh, or a restart, reads only what was added; a transcript is
read in pieces of at most a megabyte, whatever its size. It reads again no sooner than every five
seconds, later (up to half a minute) while nothing changes, and not at all while the panel is
hidden. A call's full command and output are read from the transcript only when its row is opened.
The one thing it still starts besides `git` is plan-conveyor's own `plans.py` for the Plans tab,
with `python3` (`python`, then `py -3`, on Windows): without the skill or a Python, the tab is not
there. There is no terminal command for the panel.

The layout is seeded, so a machine that already has `layouts/estro.json` keeps its copy without the
button: delete the copy and run `inv herdr.install-mods` to take the new one, or use the palette
entry. A terminal on another machine is not supported yet.

## Projects in the sidebar

The sidebar's **Projects** tab groups spaces. Add a project there, and the **Spaces** tab shows a
header per project with its spaces and agents under it: drag a space onto a header (or onto a space
of another project) to move it, and click a header to fold it. **Main** holds every space that has
no other project and cannot be renamed or removed; the others have **Rename** and **Remove** in the
Projects tab. Removing a project closes nothing: its spaces go back to Main. With no project of your
own, the sidebar looks as it did.

A space stays in its project across a reboot: the choice is kept by space and by folder, because
Restore recreates a lost space under a new id. A new space opened in that folder joins the same
project. This is part of the [Tsukimori sidebar](#tsukimori-sidebar), which reads the projects the
upstream mod kept once, so a machine that had some keeps them.

The tab bar of the Estro layout is the [Tsukimori toolbar](#tsukimori-toolbar), this repo's own mod,
and has no tabs: the sidebar already lists every tab of every space, so a strip above the terminal
only repeated it. Switch tabs from the sidebar. Better Tabs is no longer installed, and its three
patches are gone; a machine that has it can delete `~/.config/herdr-app/mods/better-tabs`. A space
is named by its folder, whole, on a muted chip in the space's colour. A project's header is a
divider: its name between two lines, with no fill.

## Tsukimori toolbar

The bar above the terminal in the Estro layout (`config/herdr-app/mods/tsukimori-toolbar/`),
replacing Better Tabs. It draws, left to right: the **+** (Herdr's new-tab menu), a gap, the panel
buttons (Files, Changes, PRs, Issues, Session), the **⋮**, and the window's own buttons where the
layout has to draw them (minimise, maximise or restore, close; Windows and Linux with no title bar).

- **Panel buttons** show or hide their panel, and the one on show is selected. **Hold a button and
  move** (400 ms and 12 px by default) to drag it: a line shows the gap it will land in, and the
  order is saved on release. A quicker press is a click. Drop it on the **⋮** to hide it.
- **The ⋮** lists what is hidden and what has no room on the bar. A click on a row does what the
  button does; the **pin** puts the button back, at the front of the bar. The arrow keys, Enter and
  Escape work in the menu. A button that has no room stays reachable from here, never lost.
- **Every button by keyboard.** The mod answers a command per button,
  `tsukimori-toolbar.button:<id>` (`button:files`, `button:session`, ...), and
  `tsukimori-toolbar.overflow` (opens the ⋮), `tsukimori-toolbar.next-panel` and
  `tsukimori-toolbar.previous-panel` (cycles the panels in the bar's order). The last three are in
  the command palette. Bind keys to them in `keys.json`; this repo does not edit that file (see the
  note below the mods table).
- **Which panel each space had open is remembered**, by space and by folder, so it comes back after
  a reboot, when Restore recreates a space under a new id. A space seen for the first time has its
  panel closed. The memory is the layout's `rememberPanels` prop (`{ container, stack }`, or `false`
  to turn it off); it starts empty, nothing is carried over from Better Tabs.
- **The buttons are the layout's `buttons` prop**: `id`, `label`, `icon` (a bundled name, `file` or
  `changes`, or an svg path under the app folder), `tooltip`, `group` (a separator shows between
  groups), `when` (a node that must be present) and `action`: `panel` (`container`, `stack`,
  `target`) or `command` (`name`, `args`). An unusable definition is left out and logged by name.
  The arrangement is saved in Herdr's shared state under `tsukimori-toolbar.arrangement`, as
  `{ "<layout>": { "order": ["<id>", ...], "hidden": ["<id>", ...] } }`: by button id, per layout,
  so a button added or removed later does not disturb it.

Two settings, in the repo's `mods/tsukimori-toolbar/mod.json` under `settings` (its schema is
`mod.schema.json`; the installer copies the file over the installed one, so a change made only to
the installed copy shows as drift): `drag.delay` (how long a press waits before it can drag; a
number of ms or `"400ms"`, `"1s"`) and `menu.width` (px, default 240).

It runs only Herdr's own commands, reads its own `mod.json`, and writes nothing but Herdr's shared
state and its own local storage. Its logic is in `core/` (pure, tested on Node, QuickJS and
QuickJS-ng) and `flows/` (tested against a fake host); `host.js` is the only file that imports
Herdr. What the tests cannot show is how it looks and feels: the width the bar estimates for a
button (about 7 px a character plus padding, a guess), the drag, the theme.

## Tsukimori sidebar

The lists on the left of the Estro layout (`config/herdr-app/mods/tsukimori-sidebar/`), replacing
Better Sidebar and the three patches this setup laid over it. A layout places one copy per block and
its `view` prop says which part: `lists` (the Estro default: **Spaces**, **Agents** and **Projects**
tabs), `spaces` or `agents` alone, `footer`, `panel-toggle`.

- **Spaces** lists this computer's spaces. A space's name sits on a faint wash of its colour, with
  its branch (not `main`, `master` or a repeat of the name; "detached" for a detached HEAD), `↑n ↓m`
  from its upstream, and its PR. A worktree hangs under the open main space of its repository. Under
  each space its tabs hang as a tree: a tab with an agent is that agent's row (sub-agents beneath),
  any other tab a row of its own with its program's icon, a tab put away shows nothing. Pinned
  agents sit in a group above every space. The buttons beside the tabs choose **Manual** (Herdr's
  order, the one dragging changes) or **Recent** (where something last changed state, a main space
  and its worktrees moving together), and open a new space. Drag a space onto another row to move it
  and its worktrees there (Herdr's own order is moved to match, so the number keys pick what the
  list shows), or onto a project's header. The list scrolls the shown space into view when something
  else shows it, not after a click in the list.
- **Agents** are gathered by the grouping buttons: **priority** (needs you, done, working, idle),
  **space**, **main space** (a worktree's agents with its main checkout's) or **project**. A row is
  the tab's name (or, by the `agentName` setting, the terminal's live title), how long ago the agent
  changed state, a pin, and the live sub-agents beneath it. A sub-agent that is kept shows once,
  under its parent. The order the rows are drawn in is the order next-agent follows.
- **Pull requests.** Once a minute per checkout (and at once when its branch changes) `gh` is asked
  for the PRs whose head is the branch, through every remote of the repository, so a fork's PR
  appears and a stranger's fork of the same branch name does not. A branch with open PRs shows all
  of them (the newest, then `+N` with the others in the tooltip); one with none shows the latest
  closed or merged. The icon and colour are the state (open, draft, merged, closed, conflicts,
  checks failed, changes requested, ready to merge); hold Cmd or Ctrl and click the number to open
  it. Without `gh`, or with `gh` signed out, one notice at the top says so (with `gh auth login` to
  copy), and no row says anything; any other failure keeps the last answer for that branch and says
  "PR may be stale", or "PR unavailable" when there was none. Only github.com remotes are asked; a
  GitLab remote is recognised, and its adapter is the one place a second forge would go
  (`flows/forge.js`).
- **Other machines** get a header (state, a ⚠ when its agents stop at logout, "rebuilt · Connect" to
  replace the profile of a machine whose core was rebuilt, the login command to copy) and fold. A
  machine whose layout is still loading shows "Loading…", and one whose layout cannot be read shows
  "Unavailable" rather than offering a new space there, which would fail.
- **Footer** has Settings, with a dot while an update is waiting for a restart, and Add machine.
  **Panel toggle** hides and shows the right panel (`props.target`, `panel` by default), and so does
  the command `tsukimori-sidebar.toggle-panel`, which the mod's `keys.json` binds to
  Cmd/Ctrl+Shift+B as Better Sidebar's did.

Settings are in the repo's `mods/tsukimori-sidebar/mod.json` under `settings` (schema:
`mod.schema.json`; the installer copies the file over the installed one):

- `pullRequests` (default `true`): `false` never runs `gh`.
- `agentName` (`"tab"` or `"title"`): what an agent's row is called.
- `git.retryAfter` (default `"15s"`): how long a checkout that could change quietly waits before git
  is asked again while the window is in front.
- `sort.spaces` (`"manual"`, `"recent"`) and `sort.agents` (`"priority"`, `"space"`, `"main-space"`,
  `"project"`): where the lists start. The choice made in the list's own buttons wins once made.

Shared state: it writes `space.colors` (Herdr's own menus read it; every space gets the least used
of six hues), `tsukimori-sidebar.projects`, `tsukimori-sidebar.spaces-sort`,
`tsukimori-sidebar.agents-sort` and `tsukimori-sidebar.space-parents`, and reads `pane-heads` and
`mod-icons`. The projects of the upstream mod (`better-sidebar.projects`) are read as a fallback and
never written. Local storage (the stamps of when each tab and agent changed, which machines are
folded, the last tab) starts fresh.

What replaces which patch: `better-sidebar-projects.patch` and its two added files are the Projects
tab and the project headers, now native; `better-sidebar-names.patch` is the name on a wash of the
space's colour; `better-sidebar-creatures.patch` is the spirit as the status mark of each session (a
tab or an agent, never of a space: a space row carries none), imported from `views/creature.js`,
which `inv herdr.install-mods` copies from `shared/creature.js` as it does for Better Changes. Not
built: the compact rail under 160 px, the `branch.<name>.herdr-pr` override, grouping agents by name
prefix, sorting spaces by name, and a `combined: false` layout of the two lists one above the other
(the `spaces` and `agents` views serve that).

It runs `git` (ref reads, on the space's own machine), `gh pr list` (read-only) and `hc machine`
(`ls`, and `rm` and `add` for the repair you ask for), writes only Herdr's shared state and its own
local storage, and runs nothing at load or while `herdr-app check` loads it. Its logic is in `core/`
(pure, tested on Node, QuickJS and QuickJS-ng) and `flows/` (against a fake host); `host.js` is the
only file that imports Herdr. What the tests cannot show is how it looks and feels: rows lining up,
the tree lines meeting, the drag, the spirits' size next to the text.

## Tsukimori forest

A small pixel-art forest at the foot of the Estro sidebar: trees, moss, pools of a stream and
fireflies, on whatever colour the theme gives the sidebar, with a second, paler set for light mode.
It is this repo's own `tsukimori-forest` mod (`config/herdr-app/mods/tsukimori-forest/`): `scene.js`
places the pixels and `main.js` draws them as rectangles. Nothing runs between clicks except the one
slow timer below. A wider sidebar shows more forest.

**The fireflies** (`fireflies.js`) glow in four steps and hop a pixel of art now and then, each at
its own pace so they drift out of step. **The kodama** (`kodama.js`) are small pale tree spirits,
one among the leaves of each tree: a glow in three steps, a lift of a pixel, and a hop and flare
when clicked. It is pixel art, so they are not animated smoothly: `sprites.js` is a view of its own
that steps them every 550 ms (`TICK_MS` in `motion.js`, the same as the sleeping animals' step), and
only it is redrawn, not the scene. A test holds the two equal, so the forest never redraws faster
than its sleepers already do. Raise `TICK_MS` to spend less. The animals keep clear of the kodama
(`habitats.js`).

**The animals** (`animals.js`) are the nine creatures of the agent states below, in their own coats
and asleep. Click one and it stirs a step: awake, lively, excited (pacing and turning about) and
beside itself (hopping without a break). Each click that follows takes it a step further, and left
alone it settles a step every five seconds until it sleeps again. Hover to see how it is. A narrow
sidebar has room for fewer of them.

Each lives where it would (`habitats.js`, from the places `scene.js` records as it paints): the owl
on a branch, the bird on a treetop, the frog in a pool, the snail on a stone, and the rest on the
moss near a tree, a stone or the mushrooms, in a second row up in the undergrowth when the front one
is full. None stands in the water or on another. An animal is sized by the zoom as the state marks
are, so an art pixel is a whole number of screen pixels; any other size smears the pixel art.

The puffball near its right edge is the **seed spirit** (`seed.js`). Click it, or run **Shake the
seed spirit** from the palette, and its seeds blow away, it hops, and every agent gets a new forest
spirit (below). The choice is shared by every mod and stays across restarts.

As with the Session button, a machine that already has `layouts/estro.json` keeps its copy without
the strip: delete the copy and run `inv herdr.install-mods`. To remove it, delete the `forest` block
from that file.

## Agent states as forest spirits

An agent's state mark is a small animated creature instead of a spinner, ring or dot: in the sidebar
and in pane headers. The session panel's header has none: the window's own title already shows it.
There are nine (fox, fawn, bird, snail, hedgehog, mushroom, frog, sprout, owl), each with an outline
of its own, and each agent gets one from its address and the seed spirit's last shake, so it is the
same one everywhere it shows. The colour is still the state's, and so are the pose and the way it
moves:

- **Working** — circles by a pixel.
- **Needs you** — wide-eyed, pacing to and fro and turning about, in the colour for it. It replaces
  the "Needs you" label too.
- **Done** — content, with two hops and then a wait.
- **Idle** — asleep, sending up a "z".

The pictures are 13 × 13 maps in `config/herdr-app/creatures.txt`. `inv herdr.render-creatures`
turns them into a colour font, committed under the `tsukimori-forest` mod, which Herdr animates
natively: no timer and no script runs per frame. `config/herdr-app/shared/creature.js` picks the
letters. A patch swaps it into Better Changes
(`config/herdr-app/patches/better-changes-creatures.patch`), and the Tsukimori sidebar imports it as
written; `inv herdr.install-mods` copies it into each one's `views/` folder.

- **Restart Herdr after the font changes.** It loads each font file once.
- **A letter's stated left bearing is where its outline starts**, or a renderer slides it there:
  with a 0, every letter with an empty first column drew a pixel to the left of where it was drawn,
  and a frame that moved sideways was put back. `tests/unit/test_herdr_creatures.py` holds it.
- **Colours are the built-in themes'** (`graphite`, `ink`, `moss`, `paper`), baked into the font: a
  custom theme's state colours don't reach the creatures.
- **Without the `tsukimori-forest` mod** there is no font, and the marks show as missing letters.
- **To go back to the plain marks**, delete the two patched mods' folders, drop their `-creatures`
  lines from `tasks/herdr.py`, and run `inv herdr.install-mods`.

## Working on this repo's mods

Three tasks make a loop that needs no clicking and no full-size screenshots:

```shell
inv herdr.outline                                  # the session panel as text, on this session
inv herdr.outline --click call-row- --ids          # …after clicking, with what else can be clicked
inv herdr.reload-mod --mod session-panel           # put one mod into the running app, print errors
inv herdr.shot --region panel                      # a cropped, scaled picture of the window
```

A mod cannot import from outside its own folder, so what two mods both need (the process tree, the
OS commands, Claude Code's session files, text helpers that behave as Python's do) is written once
in `config/herdr-app/shared/`, listed in `shared/manifest.toml` with the mods that use it, and
`inv herdr.sync-shared` writes a marked copy into each of those mods' own `shared/` folder. Edit the
source, never a copy; the gate's `tests/unit/test_herdr_shared.py` fails on a copy that has drifted,
is missing, or belongs to a module the manifest does not list.

`outline` runs the mod's own code under node with stand-ins for Herdr's modules
(`tests/herdr_panel/`), over the panel's real data layer (only `host.js`, the one file that imports
Herdr, is swapped for one that reads the files with node), and checks every builder method against
the running app's `gpui-kit.d.ts`. `tests/unit/test_session_panel_ui.py` drives the same harness. To
act in the real window, a mod listens with `nextCommand()`, so `herdr-app do session-panel.unfold`
or `tsukimori-forest.shake` does what a click would.

The JavaScript is formatted, linted and type-checked by the repo's gate (`inv quality.js-check`, run
by `inv quality.check`): Biome, and `tsc --checkJs` against copies of Herdr's own type files. Types
are JSDoc comments, so the files stay plain JavaScript that Herdr loads as they are, with no build
step. Every mod of this repo's and `shared/` are fully annotated and held to `noImplicitAny`
(`config/herdr-app/tsconfig.strict.json`). See
[CONTRIBUTING.md](https://github.com/TheodoreAD/power-user-linux-setup/blob/master/CONTRIBUTING.md)
for the tasks.

## Themes

Built in: `graphite`, `ink`, `moss` (dark), `paper` (light). Switch in Settings → Look, or
`herdr-app do app.theme '{"name":"<name>"}'`. More: drop a JSON file into
`~/.config/herdr-app/themes/` with `background`, `foreground`, `selection`, `cursor` and a 16-colour
`ansi` list; any terminal colour scheme maps onto those fields. A theme named like a layout shows
only while that layout is active. The [gallery](https://herdr.dev/gallery) has community themes;
none are installed.

This repo ships two of its own in `config/herdr-app/themes/`, installed by `inv herdr.install-mods`:
`tsukimori`, a dark forest, and `tsukimori-mist`, a pale morning one. `app.theme` sets the half of
the layout's theme that matches the theme's lightness, so choosing both keeps light and dark
following the system. `herdr-app do app.theme '{"name":"graphite"}'` and `'{"name":"paper"}'` go
back to what Estro started with.

## Estro layout and mods

Estro is [munza/herdr-mods](https://github.com/munza/herdr-mods)'s layout: sidebar on the left,
session in the middle, a 368px right panel with Files, Changes, PRs and Issues, and a status bar
with herdr-sessions at its right. It is installed **without Branch Issue** (Linear, not used) and
with [jankeesvw/herdr-issues](https://github.com/jankeesvw/herdr-issues) (GitHub issues) in the
Issues slot. Better Alerts is skipped: not reviewed, and its notifications use Linux `notify-send`.

```shell
inv herdr.install-mods
herdr-app do layout.switch '{"name":"estro"}'
```

`tasks/herdr.py` clones each upstream source at a security-reviewed commit, never a branch:
`munza/herdr-mods` at `35425e69` (2026-11-26, Apache-2.0, reviewed 2026-12-20) and
`jankeesvw/herdr-issues` at `15ffaad0` (2026-11-03). Bump a pin only after reviewing the diff. An
upstream mod already installed is left alone (delete its folder to reinstall it), except that the
patches in `tasks/herdr.py`'s `_ADDED_PATCHES` are added where missing; this repo's own mods are
updated on every run. The layout is seeded: a machine that has it keeps its copy, so delete
`layouts/estro.json` and re-run to take a newer one. Branch PR's Go helper is built with
`GOTOOLCHAIN=local`.

| **Mod**                | **What it does**                                                                | **Review verdict**                                                                                                                                                                                                                                                |
| ---------------------- | ------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **tsukimori-sidebar**  | Spaces with branch, PR badge, worktrees, projects; agents; footer; panel toggle | This repo's own, JavaScript. Runs `git` and `gh pr list` read-only, at most once a minute per checkout, and `hc machine` (its repair removes and re-adds a machine only when asked). github.com remotes only                                                      |
| **tsukimori-toolbar**  | The bar: new tab, draggable panel buttons, the ⋮ menu, panel memory             | This repo's own, JavaScript. Only Herdr's own commands; reads its own `mod.json`                                                                                                                                                                                  |
| **better-files**       | File browser, Markdown preview, hand a file to an agent                         | Safe, minor: Markdown previews load remote pictures (below)                                                                                                                                                                                                       |
| **better-changes**     | Git panel: stage, unstage, commit, amend, history, diffs                        | Safe. No discard/reset/push. "Stage all" doesn't confirm                                                                                                                                                                                                          |
| **better-config**      | One settings dialog for every mod                                               | Safe, minor: the same quoting bug on mod folder names; writes backups to `~/.config/herdr-mods/`                                                                                                                                                                  |
| **better-icons**       | VS Code Material icons for the other mods, shipped, nothing downloaded          | Safe                                                                                                                                                                                                                                                              |
| **branch-pr**          | The current branch's PR: blockers, checks, threads, merge, "Fix with agent"     | Caveats: hands PR comments and CI logs to an agent (prompt injection from anyone who can comment); comments post in one click; merges confirm first                                                                                                               |
| **issues** (jankeesvw) | GitHub issues for the focused terminal's repo                                   | Caveats: buttons act on GitHub as you; reads the focused terminal's last 300 lines every 3s for `#123` references (local only)                                                                                                                                    |
| **herdr-sessions**     | Saves spaces and Claude sessions, restores them after a reboot (above)          | This repo's own, JavaScript. Runs `hc`, `herdr-app do`, `powershell.exe` or `sh` (file and process reads) and `claude -p` (naming); reads Claude's session records and transcripts; writes `~/.local/state/herdr-sessions/`, tab names and the spaces it restores |

The shortcuts Better Files and Better Config offer in `keys.json` are not merged on purpose: once
`keys.json` is edited, Herdr treats the whole file as yours and stops adding new default shortcuts
on updates. Everything works from the toolbar. `Ctrl+Shift+L` switches back to the `main` layout.

### One local edit, made on a fresh copy only

- **Better Changes shows 100 files**, not 1000. The panel draws every row at once and Herdr cuts off
  slow renders, so a repo with a few hundred changed files hangs it ("This view could not be
  re-rendered"). The header still counts all changes. Mod settings → Better Changes changes it.

### Known issues, deliberately left alone

- **Better Config quoting bug (Windows).** It runs PowerShell with paths inside single quotes and
  only escapes `'` (`shell.js:10`), while PowerShell also treats typographic quotes as quotes. The
  paths are mod folders under your own profile, so it takes a profile path with such a quote. Better
  Files had the same bug on file names; the current pin fixes it.
- **Better Files fetches a Markdown file's remote pictures** when you preview it, which is the
  default. A repository's README can so learn that you opened it. Its `markdown` setting set to
  `code` opens files as text.
- **jankeesvw issues: remote images don't load on Windows.** The mod expects
  `C:/Program Files/Git/bin/sh.exe`, which scoop's git doesn't have. Left as is: loading them would
  act as a tracking pixel.
- **GitHub Enterprise isn't supported** by the Tsukimori sidebar's PR badge: only `github.com`
  remotes are asked about, so `GH_HOST` doesn't help.

The upstream reports and the fork-or-patch decision for these are a plan of their own.

### Uninstalling

Delete the mod folders and `layouts/estro*`. Leftovers (all harmless): issues' cache in
`data/issues/` and a few keys in `shared.json`; branch-pr's worktrees under `~/.herdr/worktrees/`
and `branch.<name>.herdr-pr` entries in each repo's git config; better-config's backups in
`~/.config/herdr-mods/`; herdr-sessions' snapshots in `~/.local/state/herdr-sessions/`.
