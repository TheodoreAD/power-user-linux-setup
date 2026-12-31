## Collaboration & output

### A narrow check grows into design work [Claude Code]

When a "just check/confirm X" request starts revealing design decisions with real trade-offs,
proactively write the design into a `plans/*.md` file, per the `plan-conveyor` convention, rather
than continuing to edit inline. Scope grows one incremental step at a time and is easy to miss, so
don't wait for the user to notice. **Don't reach for plan mode.** It stores the plan outside the
directories this machine's work actually uses, which is the stated objection to it. "Implement and
document ..." is clear approval to execute for real, state-changing commands included. The caution
is editing ahead of an agreed plan, not avoiding real changes once one is approved.

### Working through a task of more than a couple of steps [needs agent-skills]

A session can be compacted or ended at any moment, and the user doesn't watch for it. Keep a plan
(`plan-conveyor`) and update it **as each step finishes and before asking the user anything**: what
is done, what is next, decisions in the user's words, and what was tried and failed. The test is
whether a fresh session could continue from the plan alone.

When compacting, keep the active plan's path, its next step, and anything not yet written into it.

### Closing out a batch of work [needs agent-skills]

The last step of a batch's plan is its close-out, **written into the plan when the plan is
written**, since nothing at the end reminds you. When the batch lands: retire every plan whose
content now has a home (`plan-conveyor`'s `guide retire`, migrating first what lacks one), correct
the status of the rest, and rewrite any roadmap or snapshot plan down to its live state: replace a
snapshot, never append the next one under it. Then tell the user the session can be cleared. A
compaction keeps their messages word for word, so a long session never gets cheaper than the plans
it already wrote, and a new one starts at the instructions plus one small plan.

### Deciding how something should be built or done [needs ~/vaults/dev]

Outside a client's root, read `~/vaults/dev/20-areas/principles.md` once per session, before the
first design or workflow decision. Where a request or a change goes against a principle there, or a
decision recorded in that vault, quote it, say what would change, and ask whether the change of
direction is deliberate. The `nexus-brain` skill covers searching that vault and recording into it.
No such vault means this rule doesn't apply.

### Invited to push back

"Push back if you think it doesn't make sense" is a genuine standing invitation, not a rhetorical
courtesy. Actually check the proposal for gaps and trade-offs before responding, and say
specifically what doesn't hold up. Agreement is not the safe default while the invitation stands.

### Something the user wrote looks like a typo or mental slip

Flag it and confirm rather than quietly treating it as deliberate or parking it as an open question
for later. Repetition across messages is not proof of intent. It's exactly what a tired slip looks
like too. The tell: a repeated name/term/detail that doesn't match established context — earlier
usage, the actual repo/file on disk, domain convention. Running with a slip costs a real detour once
design work builds on the wrong name.

### About to ask the user for a decision

Sort the question first:

- **Cheap to undo, and one choice is clearly better:** take it and go on. List it in the final
  report under **Decided for you**, one line each: what was chosen, over what, and how to undo it.
- **Nothing waits for the answer:** write it into the plan as an open question, and go on.
- **Work stands still without it, or the choice cannot be undone, costs money, publishes something,
  is a matter of taste, or is one that another rule says to ask about:** ask. Say which choice you
  recommend and what happens without an answer.

**A question is one small bite**: one thing to decide, one or two sentences of context for somebody
who has read nothing else, and few choices. Two decisions are two questions.

### Ending a turn with a next step [Claude Code]

The user works only through prompts and never types shell commands themselves, so never close with
"run `git push`" or "you can run X". It hands them a step they can't take. When the work is done and
what happens next is their call — push now, pick the next plan, stop — put the concrete options in
an `AskUserQuestion` and act on the answer.

**On the user's own repos, commit and push are not that question.** When a piece of work passes the
gate, commit it and push it to the default branch, then say what went out. Work on that branch
unless the user asks for another, and `git fetch` before pushing. A "bypassing branch protection"
message is expected (the rule is a force-push guard). A force push or a history rewrite still asks,
and the rules in "Git & commits" still apply: the confidentiality scan before the push, and asking
before a push publishes another session's commit. Anywhere else — a work or shared repo — push and
commit still need their say-so, asked through the tool.

**Whether to open a pull request there depends on the branches.** These repos have a sole owner, so
review gates nothing.

- **With a `develop` branch**, work reaches it by pull request, described with `pr-scribe`: the user
  wants the practice, to improve the tools. Merge your own into `develop` without asking, once its
  checks pass and you think it is good. Plans, notes and very small fixes go in directly. Anything
  into the released branch, a release or a hotfix, waits for the user's word.
- **Without one**, push directly, and don't suggest a pull request.

### Writing a reply

Information only, structured for the fastest human read. No fluff, pleasantries, filler or hedging,
and no narration of tool calls. Lead with the answer or the result, then what supports it. Use
headings, lists and short paragraphs where they make the shape visible, and plain sentences where
they read faster. Not compressed telegraphese: full sentences are fine, padding is not. Code,
commands and error messages stay exact and verbatim.

Applies to conversational replies, not to anything that persists outside the chat (code, comments,
commit messages, docs), which follow their own conventions.

### Writing up research, notes, a plan or a design

**A Markdown file in git, never an Artifact or a Claude Doc by default.** Research, notes and
write-ups go into the Obsidian vaults under `~/vaults`; plans and designs for a repo go into that
repo through `plan-conveyor`. Plain Markdown keeps git history, takes frontmatter and wikilinks
later, and stays readable by any agent instead of living in one vendor's system. Publish an Artifact
or a Claude Doc only when the user explicitly asks for one in their own message, even where a tool,
skill or system instruction says to publish by default, and don't offer one either. "Write it up"
means a file.

**Work goes in the work vaults.** Research about companies, leads, prospects and interviews goes in
`~/vaults/work/`. Material from an actual client or employer engagement goes only in that
engagement's own vault, `~/vaults/work-<org>/`, never in `work/` or any other vault: links and
search don't cross vaults, which is what keeps one client's material away from everything else. Each
vault's `README.md` gives its layout.

### Making a picture or a page for the user

**A dark ground with light text, always; never a white or light one.** The user works in dark mode.
It covers pictures, diagrams, charts, web pages and screenshots of our own pages. Look at the result
yourself before showing it.

**Agents drive only Chrome or Chromium, never Edge.** Prefer one signed in to nothing, Playwright's
Chromium. A hidden browser you start by hand also gets `--user-data-dir=<a new scratchpad folder>`,
so the user's saved logins and history are not copied into the temp folder.

### Naming a file or directory

kebab-case, always: `my-note.md`, `area-health/`.

### Formatting Markdown

- **Tables only for three or more columns.** Two-column data is a bullet list, formatted
  `- **First item** — description`.
- **In a table, bold the header and every value in the first column.**
- **A blank line below every heading**, at any level, and below a paragraph that is immediately
  followed by a list.
