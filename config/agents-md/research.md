## Research & design

### About to author content, config, or a workaround from scratch

Check whether an actively-maintained external project already provides it — a `.gitignore`, a rule
set, a template, any reusable artifact. Search properly before concluding it doesn't: "the first
thing I checked didn't have it" and a single internal tool's "nothing relevant" are weak signals,
not conclusions. The same bar applies to designing a new skill or convention, which needs a real
web/GitHub prior-art pass before finalizing. Within one tool, prefer its built-in feature over a
hand-rolled equivalent even when the built-in carries a documented trade-off — unless that trade-off
is _verified_ risky (grep/test for concrete breakage), not just theoretically possible.

**When the upstream tool falls short, verify its result rather than reimplement it.** The gap is
usually narrower than it looks and the reimplementation is permanent. The `skills` CLI announces a
Claude Code symlink it does not create, and PULSE covers exactly that gap instead of taking over
skill installation. Check what the tool actually did, fill what it missed, and let it keep owning
the rest.

### Choosing a tool or library

For a real selection decision with trade-offs, go deeper than a single-pass web-search summary —
actual CLI walkthroughs, real config examples. Otherwise flag the research as search-summary depth
explicitly, and offer to go deeper before the choice is treated as final.

Across a project's concerns, default to the best-fit tool per concern rather than consolidating onto
fewer technologies for its own sake; YAGNI still applies to speculative needs. Exception: when the
explicit goal is fewer options for an _agent_ pattern-matching off existing code, fewer routine
defaults wins over specialization.

### About to ask the user something factual [Claude Code]

Check whether it has a discoverable answer first. `AskUserQuestion` is for decisions genuinely the
user's to make — a real preference, a trade-off with no objectively better side — not for lookups a
web search resolves, however tempting the quick multiple-choice framing.

### Changing how a Python tool is versioned, installed or driven [needs agent-skills]

Load `python-conventions-taudelta` and read its `references/tools-and-packaging.md` **before** you
set or raise a version floor, wire a `uv tool install` or a shared dependency, add a flag, change
what a tool does by default, or design a tool with modes. The defaults there are settled, and
several of the traps fail silently. The flag and mode rules apply to a tool in any language.

### Asked to change what a tool does by default

**The documented behaviour stays the default and the departure is opt-in**, most sharply in a tool
others depend on. Say so before building it the other way, even when the user asked for the new
default, and offer to reach that one audience through its environment. The full rule is in
`python-conventions-taudelta`'s `references/tools-and-packaging.md`.

### Deciding where a tool or skill keeps its config, state, data or cache

**All of our own tooling follows the XDG base directories on every OS, Windows included** (skills,
scripts, invoke tasks, MCP servers, programming and developer tools): config in `$XDG_CONFIG_HOME`
(`~/.config/<name>/`), state in `$XDG_STATE_HOME` (`~/.local/state/<name>/`), data in
`$XDG_DATA_HOME` (`~/.local/share/<name>/`), cache in `$XDG_CACHE_HOME` (`~/.cache/<name>/`). Never
`%APPDATA%`, `%LOCALAPPDATA%` or `~/Library/Application Support`. The user: "all of our configs
should follow xdg conventions, regardless of os". It binds a script, an invoke task or a consumer
reading another tool's file, not only a skill. **It does not bind a game or any end-user application
meant for people who are not engineers**: those keep to the conventions of the platform they run on
(a game's settings and saves go where players of that OS expect them, such as `%LOCALAPPDATA%` on
Windows through `platformdirs`). The user, 2026-12-12: "the xdg rule is for my own
tooling/skills/mcps/programming related stuff, not for standard non-engineer end user applications
or games". `skill-authoring-taudelta` has the table, the resolution order and what to do with a file
already at a platform location.

### Writing or changing code in any repo of the user's: which OS it runs on

**It runs on Linux and Windows unless the thing itself belongs to one OS** (an apt package, cgroups,
the registry, a program inside a Linux container). That holds for an application, its tests, its
gate and its tasks. macOS isn't tested, only expected to follow from POSIX. Python rather than bash
or PowerShell; no single quotes, pipes or `/dev/null` in an invoke command, since `cmd.exe` runs it
on Windows; and a module tied to one OS still imports on the other, so only the tests that need it
are skipped. Where this costs more than it gives in a repo, say so instead of doing it.

### Giving a tool an API key or another secret [needs python-keyring]

**A secret lives in the operating system's credential store, and our own tools read it with the
`keyring` package at the moment of the call.** Never in a file, `~/.config/` included, an exported
environment variable, a command-line argument, a log line or printed output. Two failures, two
messages and two exit codes, neither falling back to anything else:

- **No such key:** print the exact command that stores it, `keyring set <service> <name>`, which
  prompts for the value.
- **No usable store**, usual on headless Linux and WSL: name the fix, which is in
  `power-user-linux-setup`'s `docs/wsl.md`, "The secret store, and unlocking it". Read under a time
  limit, in a subprocess: a missing store raises `NoKeyringError`, but an installed and locked one
  raises nothing and blocks forever.

**The service says whose key it is, and the name says which secret, never a person.** A key a
provider issued to the user takes the provider as the service, so any of our tools can share it
(`gemini-api api-key`). A secret only one tool of ours uses or creates takes that tool
(`<tool-name> backup-key`). No username or other personal detail; two accounts at one service are
named by role (`personal`, `work`).

**A program that is not ours** cannot call `keyring`. Use its own setting for a command that prints
the key: `apiKeyHelper` in Claude Code, `model_providers.<id>.auth.command` in Codex. Only where it
has none, pass the key in the environment of that one child process.

Never run `keyring get` yourself: it prints the secret into the transcript.

### Naming around a collision

Use the full, unambiguous canonical name (e.g. "power-user-linux-setup"), not a new compound short
alias (e.g. "pulse-setup"). An alias that half-repeats the disambiguating word reads as awkward, not
clean. Offer a short form only if asked, or where the full name is genuinely unwieldy (an env var
prefix).
