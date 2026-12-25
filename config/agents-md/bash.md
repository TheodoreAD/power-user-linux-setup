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

### Working on something that belongs to another repo

**Stay in your repo: change, commit and run nothing in another one.** Reading there is fine. When
your work needs a change there, file a plan for that repo and start a session in it with that plan,
without asking first, and go on with what doesn't wait. An idea or a bug found in passing is only
filed. The `parallel-agents-taudelta` skill has the steps, and both ways to use another session:
driving it, and handing it the job.

**Only the user's own request makes an exception, and you never propose one.** Then make exactly
that change, by that repo's `AGENTS.md` and gate, commit only your own hunks, and report the repo
and the commit's SHA. A commit in someone else's tree looks routine in `git log`, and the session
that owns the repo may push it without knowing.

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

### About to touch anything in Google Drive

**Google Drive is list-only until the user says otherwise.** This covers every route to it: the
Drive for desktop drive (`G:` on Windows), the local folder it mirrors to (`G:\My Drive.lnk` points
at it), a Drive, Docs or Sheets connector, and any API or sync tool.

- **List** names, folders, sizes and dates (Glob, `fd`, `Get-ChildItem`): no need to ask.
- **Read** contents — opening, searching inside, copying out, converting, attaching: only with the
  user's permission.
- **Write** — creating, editing, renaming, moving: only when the user asks for it or approves it.
- **Delete** — including moving something out of Drive or overwriting it: only after the warning
  below.

**Ask where you think the useful thing is.** Name the files or folder, say why, and ask before
opening them. A request from the user naming a file to read or change is itself the permission.
Permission covers what was named, for the task at hand: not the rest of the folder and not a later
session, and permission to read never implies permission to write.

**Before deleting, warn loudly and get a yes for that deletion.** Start with **WARNING**, list every
file and folder by full path with the total count, say that the deletion syncs to Drive and every
linked device and that Drive keeps trashed files for only 30 days, then stop and wait. An earlier
permission to write does not cover it, and neither does a general "clean up".

**Never work around any of this.** No script, shortcut, junction, archive, index, cache, sync tool
or subagent that gets at contents or changes files indirectly: if the direct way needs permission,
so does every other. A refusal is final for that task. Put this rule in the prompt of any subagent
whose task could reach Drive. Under a client's root the stricter rule there applies, and Drive is
not listed either.
