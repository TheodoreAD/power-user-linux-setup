---
status: landed
updated: 2026-12-20
source_repo: personal/nexus
source_session: 23bacece-ee05-4b40-a693-ce9b000ae38e.jsonl
source_moment: 2026-11-25T14:40:07Z
source_plan:
---

# Herdr session panel

A right-hand Herdr panel, next to the Claude session in the focused tab, showing a **prompt timeline
with the files each prompt changed** and the **plans** for the session's repo, from the repo's
`plans/` and the central stores, with created and updated times. The data side is Python. The Herdr
mod only draws.

## Context

- **Screen.** A 55" 4K display (3840×2088 Herdr window, zoom 1.2). One Claude pane at full width is
  about 230 columns, too wide to read. Claude Code's own `/diff` pane fills the right half when
  open, but the user doesn't want diffs all the time. The habit is "at least one vertical split", so
  the right ~45% (≈1500 px) is free for something more useful.
- **The status line stays as it is.** `claude/status-line-max.ps1` is universal: the user runs it on
  every machine, IDE and terminal. The panel must not repeat its numbers (context, cache, cost,
  limits, model, branch, dirty count). The user's words: "we need to keep the statusline, that's
  universal and i will have it on all machines, regardless of ide/terminal/etc, to no need to
  duplicate the info."
- **What the user picked.** "the prompt timeline, chaned files and all that sounds exciting, we
  should try to do it." And: "the plans/, whether in repo or in central plans store is a good idea,
  perhaps with an created at and updated at datetime". Then: "we should have another plan though to
  build with python".
- **Cross-platform is a requirement.** The user: "we want this to be working cross-platform".
  Windows, Linux and macOS, for the Python helper and the mod alike: `pathlib`, an OS check wherever
  process lookup differs, and no Windows-only tools without an equivalent.
- **Not picked** (offered on 2026-11-25): a per-session numbers card (covered by the status line),
  and an inbox of blocked/done agents across spaces (not discussed again; see open questions).
- **Tab names, already done.** Fixed in the same session (win-configs `4ddc4a4`,
  `herdr/patches/better-tabs-launch-names.patch`). The panel can use the tab and session name as its
  header.

### Data sources, verified on this machine 2026-11-25

- **Herdr terminal → Claude process.** `hc get <t> --json` gives the terminal's shell `pid`, and
  `foreground.pid` for agents launched from the + menu (`pwsh -NoExit -Command "& 'claude'"`).
  `claude.exe` is a child of that process. Observed chain:
  `herdr-core → pwsh (hc pid) → pwsh (foreground) → claude.exe`.
- **Claude process → session.** `~/.claude/sessions/<pid>.json` is keyed by the `claude.exe` pid. It
  holds `sessionId`, `cwd`, `startedAt`, `name`, `nameSource` (`user` for `/rename`), `status`
  (`busy` …), `updatedAt`, and `formerNames[]` with each former name's `sessionId`. Undocumented
  internal format, version 2.1.330. The timeline needs `sessionId`, and `formerNames` adds the
  sessions before `/clear`.
- **Session → transcript.** `~/.claude/projects/<encoded cwd>/<sessionId>.jsonl`. Record types seen
  in one transcript: `user`, `assistant`, `system`, `attachment`, `custom-title`, `agent-name`,
  `last-prompt`, `file-history-snapshot`, `file-history-delta`, `tools-used`, `mode`, plus several
  internal types. Assistant `message.content[]` carries `tool_use` blocks. Also undocumented. The
  official docs (code.claude.com/docs/en/claude-directory) name the files but not the record schema.
- **Size.** That transcript was 2.3 MB. A Herdr mod's `readTextFile` reads at most 1 MiB, which is
  the practical reason the parsing has to happen outside the mod.
- **Plans.** Repo plans are `<repo>/plans/YYYY-MM-DD-topic.md` with `status:` and `updated:`
  frontmatter. Store-held plans live in `$PLANS_HOME` (`~/plans`) and `~/plans-sensitive`, under
  `personal/<repo>/` etc. and `_unscoped/`. The plan-conveyor script
  (`~/.claude/skills/plan-conveyor/scripts/plans.py list --json`) already resolves which plans
  belong to a repo across all three places.

### What others built (research 2026-11-25, not reviewed for safety)

- **herunan/herdr-over9k**: timeline per prompt (duration, files changed, commands, reply, tokens).
  Reads `~/.claude/sessions/<pid>.json` and `~/.claude/projects`. Closest to this plan; read it for
  the mapping and the JSONL parsing.
- **sodiumsun/agenttrail**: file trails, subagents, task lists from
  `TaskCreate`/`TaskUpdate`/`TodoWrite`. Follows the focused terminal.
- **dendenlarin/herdr-agent-plans**: the agent's plan beside it, one panel per space.
- **Conductor** (a Checks tab with todos as merge blockers) and **Nimbalyst** (files-edited sidebar
  per session) have similar ideas.

## herdr-over9k, security-reviewed 2026-11-30

Reviewed at `c7fa7ff7f00427e72f30c7f2bcd97021bc7e654e` (v0.3.11, 2026-11-30, MIT), clone in the
research library (`github.com--herunan--herdr-over9k`). The Timeline mod
(`over9k-timeline/mods/over9k-prompts/`) and `install.ps1` were read whole; the rest of the suite
(~600 KB of JS) was surveyed by grep. Nothing was installed or run.

**Verdict: the Timeline alone is safe with caveats; the full Over9k layout is not one to adopt.**

- **How it finds the session.** A 2 s timer (`main.js:70`, runs even when hidden) follows the
  focused agent. It reads a cache the Over9k sidebar writes, else runs `claude-info.py`, which maps
  a terminal to a session through `HC_TERMINAL_ID` in `/proc/<pid>/environ` (Linux) or `ps -wwE`
  (macOS) (`claude-info.py:32-49`). **Windows has no mapping** (its README says so,
  `README.md:216`), so there it falls back to the newest transcript in the cwd's project folder: two
  sessions in one repo show whichever wrote last. `formerNames` is ignored.
- **Exec.** The Timeline's calls are argv arrays with no shell (`python -I <script> …`, `hc read`),
  and the terminal id is regex-checked (`claude-info.py:171`): no quoting bug. Elsewhere in the
  suite, Handoff escapes only `"` in a folder name it puts in a command
  (`over9k-handoff/main.js:46`), so `$(…)` in a folder name would run; and the suite types a
  model-written recap into the terminal as `/rename …` (`over9k/main.js:1013`).
- **Network.** The Timeline makes no requests, but a reply opened in full renders as Markdown with
  raw HTML on and no link handler (`main.js:176`), the same component that loads remote images in
  Better Files: a reply echoing an image URL could act as a tracking pixel. Not checked against
  Herdr's source. The full suite `git fetch`es every 5 min, checks GitHub for its own updates every
  6 h and offers to pull and reinstall (undoing any pin), runs `npx --yes serve-sim`, and starts a
  headless Chrome with an unauthenticated debug port. No telemetry anywhere.
- **Writes.** The Timeline writes only `~/.cache/over9k/agents/`. The full layout writes a rule into
  `~/.claude/CLAUDE.md` and `AGENTS.md` files, a `UserPromptSubmit` hook and a status-line swap into
  `~/.claude/settings.json`, a `todo` command in `~/.local/bin`, and edits `keys.json`
  (`over9k-options/setup.sh:9-57`). That conflicts with this machine's rules (the global
  instructions file is generated; no hooks that correct agents). `install.ps1 -Mod over9k-timeline`
  skips all of it (`install.ps1:225`).
- **Windows hazard.** `os.kill(pid, 0)` as an existence check (`claude-info.py:22-29`) sends
  `CTRL_C_EVENT` on Windows rather than probing (inferred from CPython, not run).
- **Gaps against this plan.** Only `Bash` commands are counted (no PowerShell), commands are a count
  not a list, no line counts, no subagents, nothing before a `/clear`, no click-to-open, no plans
  section, whole-transcript re-parse on every size change (no incremental parsing), no tests.
- **Maintenance.** 41 stars, 107 commits and 15 tags in 26 days, effectively one maintainer, bursts
  of 36 commits a day: a pin goes stale fast.
- **Worth borrowing if building our own:** the record filters (`prompts.py:19, 56-61`: `isMeta`,
  `isSidechain`, `queued_command` attachments, the skipped prefixes), counting tokens per message id
  at its largest value, and the `/proc` `HC_TERMINAL_ID` trick on Linux. On Windows use the mapping
  this plan already has (`hc get --json` → `claude.exe` child → `sessions/<pid>.json`), which
  herdr-sessions already implements (`parent_pids`, `descends_from`, `running_claude_sessions` in
  `config/herdr-app/mods/herdr-sessions/herdr_sessions.py`).

## Prior art in the gallery, 2026-12-19

The user asked for inspiration from other Herdr layouts before committing to this plan, and wants
the right-hand side used even if the reading area shrinks. The research library now holds ten
layouts and mods (`repos/github.com--dissimulate--bettr`, `--Lamb-Yang--herdr-sessions`,
`--itisvincent--herdr-session-history`, `--riyhs--herdr-tool-rail`, `--armedi--herdr-mods`,
`--sodiumsun--agenttrail`, `--shiro-el--herdr-workbench`, `--abdh01h--herdr-agentee-theme`,
`--mhenke--herdr-orca`, `--SOUMITRO-SAHA--herdr-mIDE`) and eight preview screenshots
(`assets/github.com--<owner>--<repo>-screenshot/preview.png`). Nothing was installed or run. The
gallery lists several hundred entries and only its first part was read, so this is a sample.

**Verdict: nothing replaces this plan, three things change it.**

- **bettr** (`dissimulate/bettr` `92d041c`) is the closest. Its screenshot shows the terminal
  between a spaces sidebar and two right panels, **Activity** (about 260 px) and **Context**, which
  take about a third of the window. Activity is a per-prompt log: first line of the prompt, elapsed
  time and a Working chip, then the tools used, files with `+9-1` line counts, search patterns and
  running subagents. That is this plan's timeline, so the content is right.
  - It is **hook-driven**: it merges hooks into `~/.claude/settings.json`, reads `transcript_path`
    from each hook event, and publishes the result as a terminal label that the mod reads. Its
    README says the hooks and usage bars **do not work on Windows**, and a hook is what this
    machine's rules forbid for anything but harness plumbing. So the transcript helper stays, run by
    the mod.
  - It has **no licence file**. Read it for shape (its `providers/claude.py` and `activity.py`, with
    73 test assertions in `test_activity.py`); copy no code.
- **Layout.** `riyhs/herdr-tool-rail` is a 40 px icon rail on the right edge with a two-slot dock
  that opens on click and remembers its arrangement per space. That fits the wish to claim the right
  side without losing the reading area for good: panel open while reviewing, one click to close it.
  Estro's right stack has no such rail today. This is a second slice, after the panel.
- **`Lamb-Yang/herdr-sessions`** puts Files, Changes, Sessions and Favorites in one right panel,
  with the Sessions tab listing past sessions of the project and resuming one with a click. It
  overlaps `herdr-sessions` here. A "past sessions of this folder" list, with resume, is a cheap
  addition to the timeline, since the data is the same transcripts.

## Progress

**Slice 1, 2026-12-19: the Python helper.** `config/herdr-app/mods/session-panel/session_data.py`
with `tests/unit/test_session_data.py`. The user's requirement, 2026-12-19: "everything we need
needs to be cross platform". It does the timeline (`session --pid|--id|--transcript`) and the
folder's session list (`history --cwd`), reads transcripts incrementally, and finds a terminal's
session through `herdr_sessions.py`. On this session's 11 MB transcript it runs in about 0.1 s.

**Slice 2, 2026-12-19: the mod that draws it.** `config/herdr-app/mods/session-panel/main.js`, a
`Session` button and a `session` block in the Estro layout's right-hand stack, and a palette entry
**Session timeline** that opens the same view as a dialog. The panel follows the focused terminal,
looks up its shell pid, and runs the helper through `uv`. `herdr-app check` passes,
`herdr-app
status` shows no errors, and in the live window it showed the focused session with its
files, commands and reply.

- **Applied to the user's live layout, 2026-12-19, with their yes.** The layout is seeded, so other
  machines with their own `layouts/estro.json` do not get the button until it is replaced. The live
  copy differed from the repo's only by this change; the old one is in
  `$XDG_STATE_HOME/herdr-app/backups/` (`estro-20261219T174747.json`).
- **Seen docked** in the right-hand stack on the live window, following this session: 12 prompts,
  the newest open. Not seen: a light theme, a narrow panel, a long prompt list scrolled.
- **Fixed after the first look:** a long turn listed all its commands (20) and pushed the files and
  reply out of view. The panel now shows four and "+N more commands" (`SHOWN_COMMANDS`).
- **Rough edges seen:** a turn's prompt is one line when closed, and the newest turn's reply is
  empty while it is still working.

**Slice 3, 2026-12-19: the plans section.** A **Timeline | Plans** switch at the top of the panel,
and `session_data.py plans --cwd <folder>`. It asks plan-conveyor's `plans.py list` (about 0.5 s, so
the panel asks every 20 s), drops unscoped plans, shows every plan that is in progress, planned or
blocked and the 8 most recently updated ideas, and reads each title from the plan's heading.

- [DECISION: only the focused terminal's repo, repo and store plans, unscoped ideas left out; every
  status that is not done. Settles two of the open questions below.]
- [DECISION: "created" is the file name's date and "updated" is the frontmatter's `updated:`, both
  dates. Plans carry no times, and a file's mtime is the checkout time on a fresh clone.]
- **Open questions expand:** a plan with open questions shows a chevron, and a click lists each
  `[NEEDS CLARIFICATION: ...]` block of its file (`open_questions`). The helper finds a block's end
  by counting brackets, since a question can hold links and code spans.
- **Seen:** the Plans tab drawn in the live window (29 plans, dates, question counts), 2026-12-19.
  Not seen: the expanded questions.
- **Start button, 2026-12-19:** each plan has a **Start** button that types one line into the
  focused agent with `hc send <terminal> <text> --if idle`. The line points the agent at
  plan-conveyor's new `clarify` guide (`agent-skills` `33e9865`, installed here), which holds the
  procedure for asking the open questions one at a time and `resolve`-ing each answer. The procedure
  is in the skill, not the mod, so any agent and machine gets the same interview. Asked for by the
  user, who approved writing to `agent-skills` for it.
- **First press failed, 2026-12-19:** it only showed the "focus an agent" notice. The app's
  `terminals()` record has no `agent` field (the `hc ls --json` record does; in the app the agent is
  under `report` and `program`), so the check could never pass. Start now takes its target from
  `agents()`: the focused one, else the agent pane selected last (the user: "can't it just select
  the currently open window? i don't split panes", "or the last selected pane"). The line carries
  the plan's full path, since that agent may be in another repo than the list.
- **Second press failed, 2026-12-19:** `hc send --if idle` refused with `status_mismatch` ("is done,
  not idle"). `hc` keeps calling a finished agent `done` after it has been looked at, while the app
  shows `idle` (herdr-core `cli/output.rs`: "Done stays done after you looked (hc can't tell)").
  Start now checks the app's status itself, refuses `working` and `blocked`, and sends without
  `--if`.
- **How to test the send without a click or a real agent:** `hc run --bg` a script that prints
  `ESC ]7501;state=done:app=probe-agent ESC \` and writes the line it reads to a file, then call the
  mod's `start()` from a temporary block in `tick` with `target()` overridden to that terminal. Done
  2026-12-19: the line arrived through the mod's own `exec`, and the test caught a space missing
  from the line.
- **Works, 2026-12-19:** the user's press sent the line to an agent, which ran the guide. That plan
  had no open question, so the agent said so and offered the next step.
- **Not seen:** the notice for a busy agent, and an interview over a plan that has open questions.
- **Dot colours, 2026-12-19:** the user wanted in-progress plans that are ready to work on told
  apart from those waiting for answers. Green means no open question, amber means some. The count
  the colour rests on also took mentions of the tag in prose as questions (three plans of this
  repo), so `session_data.py` now anchors it the way plan-conveyor does. On screen the two were hard
  to tell apart (the user): the theme's `ansi2` and `working` are both pale (`#a6bd91`, `#e5c07b`).
  Ready is now a solid `#34d168` and waiting a hollow amber ring, and the user says it looks good.
- **Not done:** clicking a plan to open it (which Herdr viewer, if any, takes a Markdown file as a
  pane is unchecked), the tool-rail toggle, a past-sessions view with resume (the helper's `history`
  has no screen yet), remote machines.
- **Partly tried:** in WSL, 2026-12-19, the helper's tests pass and `history` runs under Python 3.11
  and 3.12, after `df74540` (it did not parse below 3.14). Not tried: the mod in a Linux Herdr, and
  macOS.

**Tokens per prompt, 2026-12-20**, asked by the user: "could we add the token consumption for each
step in the session timeline we built?" Input and output per prompt and for the session, the cache
split and the subagents' share when a prompt is open. Seen in the live panel, and the session total
matched a separate count of the transcript. A compaction's own call is not recorded, so not counted.
No cost in money: not asked, and prices change.

- [PITFALL: one model call writes a transcript record per block of its answer, each repeating the
  same `usage`. Count once per `message.id`, or a session reads about three times too high.]

**Times and finished plans, 2026-12-20**, both picked by the user and built the same day. A time of
day shows only where git has a commit on the plan's own date: a plan written before it was committed
in the repo (filed in the store, then absorbed) keeps its date alone. "Recently finished" lists the
last eight under the open plans, from `plans.py archive` and the landed files still there, kept for
a minute since reading history takes about a second. Seen in the live panel. In a repo with many
open plans it sits far down the list.

Smaller facts: a turn's duration is wall time, so a wait on a question to the user counts. A
session's first prompt in `history` skips housekeeping commands such as `/clear` (`HOUSEKEEPING`);
extend that set when another one shows up as noise.

## Open questions

[DECISION: Built our own, 2026-12-19 (the three slices under Progress):
config/herdr-app/mods/session-panel/. over9k was reviewed and not installed. (decided 2026-12-20)]

The question as it stood: build our own, or adopt herdr-over9k's timeline after a security review at
a pinned commit (the same procedure munza's mods got)? The user said "build with python"; over9k's
Timeline turns out to parse with stdlib Python scripts too (`prompts.py`, `claude-info.py`), so that
doesn't separate them. The review is done (section above): it recommends building our own, borrowing
its transcript filters, because over9k has no Windows terminal-to-session mapping and covers about
half of this plan.

[DECISION: Option A, as built: the mod execs the helper every 4 s while its window is visible, and
the helper reads only what the transcript has gained since. No server. (decided 2026-12-20)]

The question as it stood: how the mod gets the Python data. Option A: `exec("python", ...)` per
refresh, gated on the transcript's mtime. Option B: one long-running local server started at logon
(the "Professional layout" idea in herdr/README.md: 127.0.0.1 only, token file, Host check,
read-only). A is simpler and enough for one panel. B pays off once there are several panels. A third
way, used by bettr, is a hook that writes a terminal label which the mod reads; it needs hooks, so
it is out.

[DECISION: As built: a standard-library script inside the mod folder in power-user-linux-setup
(Herdr moved out of win-configs), run by uv run --no-project on every refresh, because a bare python
can be a shim that exec cannot start. uv adds about 50 ms to a 160 to 220 ms run here. The old note
against uv run per call was in the never-built "Professional layout" idea, about endpoint scanners
seeing new processes. (decided 2026-12-20)]

The question as it stood: where the Python lives and how it runs: a `uv` project in win-configs
(`herdr/session-panel/`), synced once and called by the venv's interpreter on its full path, not
`uv run` per call (as herdr/README.md already decided)? It needs no third-party packages, so plain
`python -I` on a stdlib script would also work.

[DECISION: Dropped: the sidebar Agents tab sorted by priority already is that inbox. (The user:
"Drop it".) (decided 2026-12-20)]

The question as it stood: is the blocked/done inbox wanted as a third section, or dropped?

[DECISION: Add both, not yet built: the times of day, read from git (created is the first commit of
the plan file, updated its last), and the recently finished plans, read from git history since
retired files are deleted. (The user picked "Times from git" and "Recently finished plans".)
(decided 2026-12-20)]

The question as it stood: the user has not yet reacted to the plans tab as built (only the focused
repo's plans, no unscoped ideas, open statuses only, dates not times). Does it need times, which the
plan files do not carry, or recently landed plans too?

[DEFERRED: working for terminals on a remote Herdr machine (the Linux controller reaching this PC
and its WSL), to be built and tested in a session on the Linux machine (the user, 2026-12-20:
"Later"). `exec` with `on:` runs on that machine, so the panel's mod has to be installed there too.]

[DECISION: Stays per space, and is now also found by folder, so it survives the new ids a reboot
brings (`config/herdr-app/patches/better-tabs-panel-memory.patch`, 2026-12-20). Not yet seen across
a real reboot. (decided 2026-12-20)]

The question as it stood: which panel is open, and whether any is, is remembered per **space** by
Better Tabs (`rememberPanels`, `views/panel-memory.js`, keyed by the space's id), including this
panel. The user asked, 2026-12-19, whether it should be per agent instead. Recommended: no. The
panels belong to the folder a space holds, and switching agents in one space would resize the
reading area each time. But the key is the space id, which Restore changes, so every space forgets
its panel after a reboot. Keying by folder needs a patch to an upstream mod pinned at a reviewed
commit. Worth it? Answered 2026-12-19: do it together with
`plans/2026-12-19-herdr-group-spaces-into-projects.md`, on one folder-keyed store, not on its own
now.

## Migrated to

- `config/herdr-app/mods/session-panel/` and `docs/herdr.md`: what was built and what it does.
- `contributing/session-panel.md`: its constraints, the herdr-over9k review's verdict, how the data
  reaches the mod, the traps and the user's choices.
- `plans/2026-12-20-herdr-session-panel-remote-and-later.md`: remote machines (deferred), later
  ideas and what has not been seen yet.
- Panel memory across a reboot stays with `plans/2026-12-19-herdr-group-spaces-into-projects.md`.

Not migrated: the progress log and its verification notes, the data sources (the helper's docstring
states them), the 2026-12-19 survey of the gallery beyond the two projects named, and the first
design under "Recommended direction", which the code replaced.

## Recommended direction

1. **Python helper** (`claude-session-data` or similar), stdlib only, cross-platform:
   - `session --pid <shell pid>`: find the `claude` child process (Windows: one CIM/`tasklist`
     query; Linux/macOS: `/proc` or `ps -o pid,ppid`), read `sessions/<pid>.json`, locate the
     transcript, and print compact JSON. One entry per prompt: the time, the prompt's first line,
     duration until the next prompt or the final reply, and the files changed (from
     `Edit`/`Write`/`NotebookEdit` `tool_use` inputs, with added and removed line counts where the
     input allows). Also commands run (`Bash`/`PowerShell` `tool_use`), subagents started, and a
     short excerpt of the last reply.
   - Incremental: cache by (path, size, mtime) and parse only the bytes appended since the last run,
     so a refresh on a multi-MB transcript stays cheap.
   - `plans --repo <cwd>`: wrap `plans.py list --json` (or read the frontmatter directly) and add
     the created and updated times.
   - Tests with pytest against small fixture transcripts. The schema is undocumented, so the parser
     must skip unknown record types and never fail on one.
2. **Herdr mod** (`session-panel`, in win-configs `herdr/mods/`): follows `focused()`. It calls the
   helper when the focused terminal changes, and when its transcript changes (`watchFolder` on the
   project folder, with a slow timer as a fallback; `exec` on a timer only while
   `window()?.visible`). Two sections: the timeline (prompts newest first, each expanding to its
   files; clicking a file opens it, or its diff, in a Better Files / Better Changes pane split) and
   plans (status chip, title, created, updated; click opens the Markdown preview).
3. **Layout**: add it to the Estro clone as the default child of the right panel stack, widened to
   about 45%. Files/Changes/PRs/Issues stay as the other stack children.
4. **Verification**: the timeline for this session matches its transcript (prompt count, files
   changed); switching tabs switches the panel; a `/clear`ed session shows the new session, with the
   former one reachable through `formerNames`; `herdr-app check` passes; no measurable lag when
   typing in the Claude pane while the panel refreshes.
