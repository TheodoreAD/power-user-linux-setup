## Bash & tool use

### Viewing or editing a file [Claude Code]

Prefer the dedicated harness tool over its Bash equivalent: Read over `cat`/`sed -n`/`head`/`tail`,
Edit/Write over `sed -i`/heredocs. Dedicated tools have their own permission gate and keep the whole
result. Never pipe tool output through `| head`/`| tail` to save context. The harness already
truncates large output and saves the full text to a file, so pre-truncating only loses data and
forces a second run; if size is the worry, count first (`rg -c`, `wc -l`). That includes a log you
did redirect to — Grep/Read _on the log_ as a second call, never `; rg … log | head` tacked onto the
same one. And never append `; echo "EXIT=$?"`: it adds a chain for information the tool already
reports.

**One exception: a mechanical rewrite across many sites** — one substitution through several files,
or a dozen places in one — where Edit costs a call per site. A script may do that, on one condition:
**read `git diff` of what it changed before the gate or the commit.** A pattern wider than intended
applies silently, where Edit's exact, unique match would have refused. One such rewrite stripped the
opening bracket from tags in seven plans, and only reading the diff caught it. A single edit, or a
handful, stays with Edit.

### Writing to a repo other than the session's

**Only when the user has explicitly approved that change.** Without approval, make no edit and no
commit, however small, however obviously correct, however much a skill's own instructions tell you
to. File it as a plan for that repo instead, and say where it went. Genuinely iterative work needing
back-and-forth in that repo gets its own session there rather than a relay.

**With approval, make exactly the approved change and nothing beside it.** Follow that repo's own
`AGENTS.md` and gate, commit only your own hunks (another session may have uncommitted work there),
and report the repo and the commit's SHA, so the user knows a commit exists that no session in that
repo made.

Approval rather than judgment, because a commit in someone else's tree is silent by construction. It
looks routine in `git log`, and the session that owns the repo may push it without ever knowing it
was not theirs. So without approval a mutating `git -C <other repo> commit`/`push` prompting is a
**stop**, not a checkpoint to click through.

### Parsing a command's output, or formatting a date or decimal, in a script

Force plain, fixed-format output from anything a script parses or asserts on. The ambient
environment changes the bytes, and that is not yours to assume:

- **Locale** — `LC_TIME=C date ...`, `LC_NUMERIC=C awk ...`. A locale-sensitive `date` specifier
  (`%a`, `%b`, ...) or a decimal `awk`/`printf` format follows the ambient locale: a weekday can
  come back `Mi` rather than `Wed`, a number `1,23` rather than `1.23`.
- **Colour** — `uv --color never`, or `env -u FORCE_COLOR` for a tool with no such flag. Claude
  Code's background sessions export `FORCE_COLOR=3`, and uv honours it through a pipe, so a parsed
  path comes back wrapped in escapes and a regex quietly stops matching. `NO_COLOR` alone is not the
  fix: the common convention ignores it whenever `FORCE_COLOR` is set.

"The terminal looks fine" is not proof — verify the actual bytes.
