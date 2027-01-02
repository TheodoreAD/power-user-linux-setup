# `~/.agents/AGENTS.md` — rationale and evidence

Companion to the [`config/agents-md/`](../config/agents-md/README.md) fragments, which are assembled
into `~/.agents/AGENTS.md` on this machine, and copied from there into each installed agent's own
instruction path (`~/.agents/AGENTS.md`, `~/.claude/CLAUDE.md`,
`~/.copilot/copilot-instructions.md`, … — `setup.toml` owns the list, and a path whose agent is not
installed is skipped rather than created) — `[packages.agents-md]` in `setup.toml`, redeployed by
`inv deploy.all --name agents-md` or `inv tools.install`. The deployed file is never edited
directly, and neither is any one fragment without checking that directory's `README.md` for which
one owns the rule.

**The real file moved from `~/AGENTS.md` to `~/.agents/AGENTS.md` on 2026-09-04**, because that is
the path four verified agents read on their own (`contributing/ai-tooling.md`).
`~/.agents/AGENTS.md` is a **copy** of it, not a symlink, so a reference below that names the old
path still finds the same bytes — but only the same bytes, and only until the next deploy. This page
keeps calling it `~/.agents/AGENTS.md` where it means "the global instructions file", which is what
the name has always meant here.

[PITFALL: **the snippets on this page must be given `~/.agents/AGENTS.md`, and said otherwise until
2026-09-09.** `deploy.lookup` resolves a registry entry by path and there is no symlink to follow,
so `deploy.lookup("~/.agents/AGENTS.md")` returns `None` and every measurement below dies on
`AttributeError: 'NoneType' object has no attribute 'mechanism'` — not on the lookup, but one line
later, which reads as a broken snippet rather than a wrong argument. `~/.claude/CLAUDE.md` returns
`None` for the same reason. Caught while re-measuring the file for
`plans/2026-08-26-agents-md-leanness-pass.md`.]

That file is loaded whole into every session in every repo, so each rule there holds only what earns
always-loaded space: trigger + rule + one clause of why. Everything else about a rule — dated
confirmations, reproductions, rejected alternatives, the story of how it was learned — lives here,
under a heading matching the rule's own, so rule and evidence stay findable from each other by name.
This file is deliberately exactly one reference hop from `~/.agents/AGENTS.md`; don't chain it
onward to a third file (per Anthropic's skill-authoring guidance, files reached through nested
references get partially read).

Design and research behind the split: the "Why the deployed file is shaped this way" section below
(extracted from the now-retired `plans/2026-08-23-global-agents-md-leanness-pass.md`).

## Admitting a new rule

A new rule enters `~/.agents/AGENTS.md` — i.e. one of the `config/agents-md/` fragments — only if
it:

1. **States its trigger** — the situation that fires it, named in its heading. A heading is a
   retrieval cue, not navigation; "Project conventions" is a topic, "sudo" is a trigger.
2. **Doesn't duplicate an existing rule** — a variant extends the existing rule's section rather
   than adding a new one, **but only while that rule's heading still names your trigger**. Once it
   does not, the rule is carrying a second trigger and the variant is a split, not an extension:
   give it its own heading and leave behind only what the original heading does name. Overlapping
   near-duplicate rules are a measured driver of degraded adherence, not just clutter — and so is a
   heading that no longer retrieves what sits under it. Criterion 1 is tested every time a rule
   grows, not only when it is written.
3. **Puts its evidence here, not inline** — dated confirmations and reproductions go in this file
   under a matching heading.
4. **Takes the form of the failure it answers**, named in its evidence section — **where it answers
   a behaviour at all.** Measured 2026-09-12 across all 47 rules: about twenty exist because the
   agent cannot know something (`uv run --with` overlays the active environment,
   `gh run list --commit` needs a full SHA), and another eight are stated preferences or
   orientation. Neither has a form to get wrong, and forcing a label onto them is filling in a box.
   For the rest, the form that fixes one kind of failure measurably backfires on another, so "what
   is the wrong behaviour here" is a question to answer before writing the words rather than after.
   A **discipline** failure (the rule is known and skipped under pressure) takes a prohibition, and
   soft guidance is the wrong form. A **wrong-shaped output** takes a positive recipe stating what
   the output is, and a prohibition is the wrong form — it is negotiated with rather than followed.
   An **omission** takes a structural slot in whatever is already being produced, not a prose
   reminder near it. A **conditional** behaviour takes a conditional keyed to something observable,
   not an unconditional rule plus exemption clauses.

There is no word budget or mechanical gate; the external reference points for review are ≤200 lines
and ≤15 rules. Tier placement: a rule whose miss is silent and expensive stays in
`~/.agents/AGENTS.md` regardless of size pressure; a rule with a sharp, statable trigger whose miss
is cheap and recoverable may live in a skill instead — but moving an existing rule out of the
always-loaded set needs the same per-rule user approval as deleting it. Nothing in the file is
deleted without asking.

The intake side of this — deciding whether a candidate is durable at all and which home (repo
`AGENTS.md`, skill, plan, this file) it belongs to — is
`plans/2026-08-22-memory-to-agents-md-migration-sweep.md`'s taxonomy; these criteria are the
admission gate for the candidates that taxonomy routes here.

### Criterion 4, matching the form to the failure, added 2026-09-12

From `obra/superpowers`' `writing-skills`, the fullest community treatment of how to word an
instruction (679 lines; cloned in the research library). Its table is the only place in that corpus
where the wording question is settled by a measurement rather than by taste, and the measurement is
the reason this is a criterion rather than a note:

> in head-to-head wording tests on dispatch-prompt guidance, the prohibition arm produced clearly
> more of the unwanted content than the recipe arm (fully separated distributions), and trended
> **worse than even the no-guidance control**

That is a rule making its own problem worse, which is the failure mode nothing here would otherwise
catch — a prohibition reads as strong, and a rule that is strong and backwards looks exactly like a
rule that is strong. The mechanism they give: under a competing incentive an agent negotiates with
"don't X", while a recipe leaves nothing to negotiate because the output either matches the stated
shape or does not.

Two clauses from the same page that bear on the hedging in this corpus, kept as guidance rather than
promoted into the criterion because our own hedge rate sits inside the community range (6.5% of
directives against a 3.3% mean, and `telegram-desktop` runs 16.2%):

- **No nuance clauses.** Appending a single nuance clause to a recipe that had tested clean degraded
  it from consistent to noisy. "Don't X unless it matters" reopens the negotiation; a real exception
  belongs as its own conditional on an observable predicate.
- **Exemption clauses don't scope.** "This limit doesn't apply to code blocks" still suppresses code
  blocks. If part of the output must be exempt, restructure so the rule cannot reach it.

This criterion is deliberately **not** a rule against explaining. Anthropic's own `skill-creator`
asks for the opposite — "Prefer using the imperative form in instructions", and "Try to explain to
the model why things are important **in lieu of** heavy-handed musty MUSTs" — which puts rationale
as the substitute for MUST-stacking rather than as its competitor. Criterion 4 decides which of the
two a given rule needs; it does not rank them.

Measurement of where this corpus actually sits, against 182 community instruction files, is
`plans/2026-09-12-imperative-vs-rationale-in-instruction-files.md`; re-run it with
`inv ai.measure-instruction-shape`.

**Applied to all 47 rules the day it was added**, which is what produced the scope clause above and
one mismatch worth acting on. `Writing the commit command` answers a wrong-shaped-output failure —
the message is written but lands truncated or displaced out of the approval prompt — and is almost
entirely prohibitive, which is the combination the head-to-head tests score worst. Its own evidence
records the predicted outcome twice: a session "had the rule in context, followed its letter, and
produced the outcome it forbids", and "satisfying a rule's stated test is not evidence of meeting
its purpose". Three corrections have each added another prohibition. The recipe form states what the
command **is** rather than what it must avoid.

Two smaller results from the same pass. `Composing a Bash call` and `Viewing or editing a file` are
genuine discipline failures, correctly prohibitive, and missing the rationalization table and
red-flags list that superpowers pairs with a prohibition — the one lever not yet tried against five
wordings measured inert. And the omission row assumes an artefact with a slot, so it fits
`Every commit has a body` (artefact: the message; slot: the body; tell: the agent scaled the message
to the size of the diff) and does **not** fit `About to commit`, which is a step in a sequence and
whose prose form measured to zero occurrences over eight days. Full classification in the plan.

### The extend-or-split clause, added 2026-09-12

Criterion 2's "a variant extends the existing rule's section" was unbounded, and that made criteria
1 and 2 pull against each other with 2 winning every time. Each new finding went into the nearest
existing rule because criterion 2 said to extend; criterion 1 was read as a test applied once, when
the heading was first written. So a rule accumulated triggers its heading did not name, and nothing
in the gate could see it happening — every individual admission was correct under the criteria as
written.

The trajectory is the measurement. Against the shape the 2026-08-23 pass landed (~2,500 body words,
30 rules, 294 lines), the file stood at **9,292 body words, 40 rules, 873 lines** on 2026-09-12:
**rules grew 33% while words grew 272%.** Growth arriving as rule size rather than rule count is the
signature of extension-without-a-heading-test, and it is invisible to a review that counts rules.

The split pass that followed found five rules carrying between two and four triggers each:

| rule                                       | words | became                                                     |
| ------------------------------------------ | ----- | ---------------------------------------------------------- |
| Viewing, searching, or editing files       | 921   | viewing/editing · searching a tree · translating grep→rg   |
| Reading a command's result                 | 674   | reading a result · absence probe · backgrounding · waiting |
| Running a command against a different repo | 655   | writing to another repo · running a read-only command      |
| About to commit                            | 547   | running the gate · writing the commit command              |
| Composing a Bash call                      | 491   | trimmed; one trigger after all                             |

After: **8,082 body words, 47 rules, 809 lines** — mean rule 232 → 171 words, rules over 400 words 8
→ 3, with no rule deleted and none demoted. The per-rule evidence for each split is under the new
headings below.

**The second cost is worse than the padding, and only the split made it visible.** "Viewing,
searching, or editing files" carried a `[Claude Code]` label that was true of its harness-tool half
and wrong about `fd`/`rg`, which transfer to any machine — two-thirds of the biggest rule in the
file mislabelled. A heading that stops naming its contents takes its label with it, so an
over-extended rule does not merely cost bytes; it misroutes the triggers it absorbed.

Two things the clause deliberately does not do. It tests the heading, not the word count:
`git
fetch/push needing an SSH key` (433 words) and `Unexplained git/file state in a working tree`
(422 words) were left untouched because each is dense with imperatives under one trigger, and a
leanness pass has to be able to return "already right". And it does not replace the
≤200-line/≤15-rule reference points, which 809 lines is still four times over — the clause acts on
where the next finding lands, which is the mechanism the growth came through, and that is the whole
of what it claims. Measurement and the argument for the wording:
`plans/2026-08-26-agents-md-leanness-pass.md`.

## Why the deployed file is shaped this way

Researched 2026-08-23 for the leanness pass that restructured the file from 30 flat sections / 6,053
body words to 6 trigger-clustered sections of trigger-named rules. The findings that drove each
structural choice:

- **Size.** [Anthropic's CLAUDE.md guidance](https://claude.com/blog/using-claude-md-files) says
  concise and human-readable; secondary write-ups of Anthropic engineers' practice put the working
  limit near **200 lines / 15 rules**
  ([XDA](https://www.xda-developers.com/your-claude-md-is-probably-wrong-how-anthropics-engineers-structure/),
  [betterclaw](https://www.betterclaw.io/blog/agents-md-best-practices)). The load-bearing finding:
  **bloated instruction files cause models to ignore instructions wholesale**, not selectively
  filter the irrelevant ones ([morphllm](https://www.morphllm.com/agents-md-guide)); and
  [Anthropic's context-engineering post](https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents)
  — recall degrades as context grows, so aim for the minimal set that fully outlines expected
  behavior ("minimal does not necessarily mean short"). Those numbers are review reference points,
  not a gate — the discipline lives upstream, in the admission criteria above.
- **Clustering.** Clear markdown section boundaries measurably improve adherence and prevent
  "instruction bleed" between rules sharing vocabulary. Position is **not** a lever: the
  instruction-following literature found no consistent relationship between position and follow rate
  ([arXiv 2511.13900](https://arxiv.org/pdf/2511.13900),
  [arXiv 2510.10276](https://arxiv.org/html/2510.10276v1)) — don't reorder for primacy/recency.
- **Conflict between instructions, which is not duplication.** Degradation as instruction count
  grows is driven in part by "the degree of tension and conflict that arises as the number of
  instructions is increased" ([arXiv 2510.14842](https://arxiv.org/abs/2510.14842), "Boosting
  Instruction Following at Scale", SCALEDIF) — verbatim from its abstract, and the claim survives.
  **What does not survive is attaching it to near-duplicates, which is how this bullet was headed
  until 2026-09-13.** Their conflict is difficulty in satisfying a pair _together_, not semantic
  overlap: a soft conflict is "a pair of instructions that are difficult, though not impossible, to
  follow simultaneously", scored by sampling responses and counting how often at least one of a pair
  went unfollowed. Their own illustration is three instructions that do not duplicate each other at
  all — limits on word count, sentence count, and words per sentence — where "following any pair of
  these instructions is easier than following all three". The paper never tests merging or
  deduplicating anything, and its remedy is a post-generation Detect+Repair / Best-of-N loop, which
  is not a lever available to whoever writes an instruction file. So what it supports is watching
  for rules that are **hard to honour at the same time** — in this file, a nuance clause pulling
  against its own directive, or interlocking conditionals — rather than rules that share vocabulary.
  Dedup/merge may still be worth doing for token cost and clarity; it has no measurement behind it
  here. The ~4–7pp figure this page attached in an earlier version is theirs and measures a third
  thing again: the gain from Instruction Boosting, up to 7 points at two instructions and 4 at ten.
- **Evidence out of the deployed file.** Corrected 2026-09-12 — this bullet previously cited
  [arXiv 2601.03269](https://arxiv.org/html/2601.03269v1) for "instructions compete for attention
  with inline narrative", and said this file existed because of that finding. **That paper is "The
  Instruction Gap: LLMs get lost in Following Instruction"**, on instruction compliance across 13
  LLMs in enterprise RAG; its sentence is that instructions "often compete for attention with
  lengthy knowledge snippets" — _retrieved documents_, not authored prose. The paraphrase swapped
  the referent. What supports the split instead is Gloaguen et al. below: instructions are followed,
  overviews are not helpful. Relocating provenance here is the same move applied to a third category
  — incident narrative — which **no study measures either way**
  (`plans/2026-09-12-imperative-vs-rationale-in-instruction-files.md`).
- **Instructions are followed; descriptions are not.**
  [arXiv 2602.11988](https://arxiv.org/abs/2602.11988), Gloaguen et al. 2026 (ETH Zurich, ICLR 2026
  workshop) — the ID for the +4%/+19% measurement quoted in
  `plans/2026-08-26-agents-md-leanness-pass.md`, which carried the numbers without one. From the v2
  abstract: "while instructions in the context files are well followed by coding agents, repository
  overviews, although popular and recommended by model providers, are not helpful … context files
  are useful for specifying non-standard coding practices". The v1 abstract, still on
  [the SRI Lab page](https://www.sri.inf.ethz.ch/publications/gloaguen2026agentsmd), puts the same
  result the other way up: "unnecessary requirements from context files make tasks harder, and
  human-written context files should describe only minimal requirements." Quote the version you mean
  — the overviews sentence exists only in v2.
- **What transfers from
  [skill authoring](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices):**
  progressive disclosure (the deployed file is the overview, this file the on-demand detail);
  references one level deep (why this file must not chain onward — nested references get partially
  read); a TOC for reference files over 100 lines; consistent terminology; no time-sensitive info
  inline; concrete examples over abstract prose; degrees of freedom matched to fragility (`sudo -A`
  is low-freedom/exact, design rules are high-freedom/heuristic); and when a rule is observed being
  missed, **strengthen its language rather than lengthen its explanation**.
- **Three tiers.** Tier 1, `~/.agents/AGENTS.md`: rules that can fire on any turn or whose miss is
  silent and expensive — paid every session. Tier 2, a skill: sharp statable trigger, cheap
  recoverable miss — kept small because skill descriptions under-trigger (`agent-skills`'
  `plans/2026-08-22-skill-trigger-quality-review.md`). Tier 3, this file: free until read.

## Re-measuring the deployed file

The two commands behind every measurement in the leanness pass, so a later review compares like with
like. Landed shape 2026-08-23: ~2,500 body words, 6 clusters, 30 rules, 294 lines, provenance share
0%. Re-cut 2026-08-26 into three fragments and eight clusters; measure the **assembled** result, not
one fragment, since that is what a session actually loads. Measured straight after that re-cut:
4,326 body words, 8 clusters, 37 rules, 446 lines — **well past the ≤200-line / ≤15-rule reference
points, and grown by ~1,800 words since the leanness pass** without a review in between. The split
did not cause that (it moved rules, it did not add any); it made it visible. Tracked as
`plans/2026-08-26-agents-md-leanness-pass.md`, with the per-cluster breakdown.

```shell
# per-section word count, largest first
python3 -c "
import re
from tasks import deploy
m = deploy.lookup('~/.agents/AGENTS.md')
secs = re.split(r'^## ', deploy.expected_bytes(m).decode(), flags=re.M)[1:]
rows = [(len(s.split(chr(10), 1)[1].split()), s.split(chr(10), 1)[0]) for s in secs]
for w, h in sorted(rows, reverse=True): print(f'{w:5d}  {h[:70]}')
print(f'--- {sum(w for w, _ in rows)} words in {len(rows)} sections')
"

# share of words in provenance-bearing sentences (sentence-granularity: treat as a floor)
python3 -c "
import re
from tasks import deploy
m = deploy.lookup('~/.agents/AGENTS.md')
body = re.sub(r'\`\`\`.*?\`\`\`', '', deploy.expected_bytes(m).decode(), flags=re.S)
sents = re.split(r'(?<=[.!?])\s+', body.replace(chr(10), ' '))
prov = re.compile(r'2026-\d\d-\d\d|Confirmed|Reaffirmed|Validated|Observed as a real|Caught live|Concrete instance|Example:')
tw = sum(len(s.split()) for s in sents)
pw = sum(len(s.split()) for s in sents if prov.search(s))
print(f'{pw} of {tw} words ({pw*100//tw}%) in provenance sentences')
"
```

## Renaming a term across this corpus

A find-and-replace over the fragments is the obvious way to retire a path or a term, and it is
correct for almost every hit — the corpus is mostly prose shorthand citing a file by name, where
nothing breaks either way and the gate has nothing to check. What it gets wrong is the small set of
sentences that are _about_ the rename, and those are exactly the sentences worth having.

Measured on the `~/AGENTS.md` retirement, 2026-09-09: **95 mentions across 34 files, five bad
replacements.** The shapes, because they recur:

- **A sentence recording that the thing moved** now says it moved from itself to itself. Three of
  the five.
- **A declaration that must keep the old value.** `setup.toml`'s `also_deploy_to` entry was
  rewritten to equal its own `dest`, which would have had `deploy` copy the file over itself. That
  file discusses both paths deliberately and was reverted from the sweep and edited by hand.
- **A claim whose truth depended on the old path.** One sentence came out asserting that the
  canonical path's parent is the home directory — false, and it was the premise the `always` flag
  rested on.

[PITFALL: **the four caught and the one missed differ by vocabulary, not by kind.** Four were found
by grepping the sweep's diff for historical framing — _moved from_, _used to be_, _before that_. The
fifth used none of those words: it was a paragraph written minutes earlier to explain the copies,
and after the sweep the deployed rule read _the real file is `~/.agents/AGENTS.md`, and
`~/.agents/AGENTS.md` is a copy of it_. It was caught by a later session's harness re-reading the
deployed file, not by anything in this repo. So the grep is worth running and is not a gate; the
paragraphs a rename most reliably corrupts are the ones that discuss the rename, and those are found
by reading them.]

**`plans/` is excluded from any such sweep**, deliberately. Those are dated records of what was true
when written, and rewriting their vocabulary is how a plan stops being evidence.

**Do the rename before the removal, in its own commit.** Keeping the file and keeping the shorthand
were the same decision on this one: `contributing/` had chosen to go on saying `~/AGENTS.md` "where
it means 'the global instructions file'", which reads fine while the file exists as a copy and
becomes a dangling instruction the moment it does not — the deployed rules themselves said "durable
cross-repo or personal preference → `~/AGENTS.md`", an instruction to write to a file that was about
to be deleted. Removing the file while leaving the shorthand was the one combination strictly worse
than doing nothing.

## Contents

- [Bash & the CLI allowlist (cluster intro)](#bash--the-cli-allowlist-cluster-intro)
- [What this setup provisions (cluster intro, retired 2026-08-30)](#what-this-setup-provisions-cluster-intro-retired-2026-08-30)
- [Composing a Bash call](#composing-a-bash-call)
- [Viewing or editing a file](#viewing-or-editing-a-file)
- [Searching a tree, by name or by content](#searching-a-tree-by-name-or-by-content)
- [Translating a `grep` invocation to `rg`](#translating-a-grep-invocation-to-rg)
- [About to touch anything in Google Drive](#about-to-touch-anything-in-google-drive)
- [Working on something that belongs to another repo](#working-on-something-that-belongs-to-another-repo)
- [Running a read-only command against a different repo](#running-a-read-only-command-against-a-different-repo)
- [Changing `~/.claude/settings.json`](#changing-claudesettingsjson)
- [git fetch/push needing an SSH key](#git-fetchpush-needing-an-ssh-key)
- [A narrow check grows into design work](#a-narrow-check-grows-into-design-work)
- [Designing a uv tool-install or shared-dependency mechanism](#designing-a-uv-tool-install-or-shared-dependency-mechanism)
- [Installing a tool on this machine](#installing-a-tool-on-this-machine)
- [About to author content, config, or a workaround from scratch](#about-to-author-content-config-or-a-workaround-from-scratch)
- [About to fetch a page or file to learn how something works (retired 2026-12-10)](#about-to-fetch-a-page-or-file-to-learn-how-something-works-retired-2026-12-10)
- [Choosing a tool or library](#choosing-a-tool-or-library)
- [About to ask the user something factual](#about-to-ask-the-user-something-factual)
- [Writing conventions into a shareable skill or template](#writing-conventions-into-a-shareable-skill-or-template)
- [Adding a flag, or changing what a tool does by default](#adding-a-flag-or-changing-what-a-tool-does-by-default)
- [Proposing an enforcement mechanism for agent behavior](#proposing-an-enforcement-mechanism-for-agent-behavior)
- [When a tool, skill, MCP server or instruction fails](#when-a-tool-skill-mcp-server-or-instruction-fails)
- [Deciding where a tool or skill keeps its config, state, data or cache](#deciding-where-a-tool-or-skill-keeps-its-config-state-data-or-cache)
- [Naming around a collision](#naming-around-a-collision)
- [Reading a command's result](#reading-a-commands-result)
- [Probing whether a dependency is absent](#probing-whether-a-dependency-is-absent)
- [Backgrounding a command](#backgrounding-a-command)
- [Waiting for something to finish](#waiting-for-something-to-finish)
- [Generalizing from a sample to a set](#generalizing-from-a-sample-to-a-set)
- [Force-pushing, or asking what a remote actually has](#force-pushing-or-asking-what-a-remote-actually-has)
- [Fragments are subjects, dependency is a label](#fragments-are-subjects-dependency-is-a-label)
- [Committing to a repo that is or might become public](#committing-to-a-repo-that-is-or-might-become-public)
- [The permission model in force](#the-permission-model-in-force)
- [Where durable knowledge goes](#where-durable-knowledge-goes)
- [Choosing a mechanism for agent instructions, skills, or tools](#choosing-a-mechanism-for-agent-instructions-skills-or-tools)
- [Unexplained git/file state in a working tree](#unexplained-gitfile-state-in-a-working-tree)
- [Regenerating a file from a canonical source](#regenerating-a-file-from-a-canonical-source)
- [Verifying behavior in a repo with test coverage](#verifying-behavior-in-a-repo-with-test-coverage)
- [Parsing a command's output, or formatting a date or decimal, in a script](#parsing-a-commands-output-or-formatting-a-date-or-decimal-in-a-script)
- [About to commit](#about-to-commit)
- [Writing the commit command](#writing-the-commit-command)
- [Committing multi-part work](#committing-multi-part-work)
- [Invoking a venv tool in the session's own project](#invoking-a-venv-tool-in-the-sessions-own-project)
- [Something the user wrote looks like a typo or mental slip](#something-the-user-wrote-looks-like-a-typo-or-mental-slip)
- [About to ask the user for a decision](#about-to-ask-the-user-for-a-decision)
- [Ending a turn with a next step](#ending-a-turn-with-a-next-step)
- [Writing up research, notes, a plan or a design](#writing-up-research-notes-a-plan-or-a-design)
- [Making a picture or a page for the user](#making-a-picture-or-a-page-for-the-user)
- [Checking Linux-side behaviour from the Windows machine](#checking-linux-side-behaviour-from-the-windows-machine)
- [The shell on the Windows machine](#the-shell-on-the-windows-machine)

## The shell on the Windows machine

**The UTF-8 bullet, added 2026-12-30** on the user's instruction. Counted on 2026-12-27 over 30 days
of transcripts on the Windows machine: 2,407 shell commands set `PYTHONUTF8` or `PYTHONIOENCODING`,
and in 35 of 49 sessions the first sight of either name was the session's own command, with no
installed skill teaching it. Claude Code's shell already had `PYTHONUTF8=1` and
`PYTHONIOENCODING=utf-8:surrogateescape`, so the usual `='utf-8'` also dropped the
`surrogateescape`. Setup sets the first one (`inv windows.configure-python-utf8`). It costs about 40
tokens a session: if the share does not fall, cut it.

## Changing `~/.claude/settings.json`

Confirmed directly 2026-08-23: a `python3 -c "..."` one-liner making a temporary, explicitly
user-approved edit to `~/.claude/settings.json` was denied outright by auto mode's background
classifier both before and after the user said "I will approve it" — auto mode has no per-call
interactive step for that approval to land on. The Edit tool, which goes through a separate
permission path, was not blocked for the identical change.

**Rewritten 2026-09-05, because that rule answered the wrong question.** It taught agents _how_ to
edit the file, when on this machine they should not be editing it at all: `~/.claude/settings.json`
is PULSE-managed, exactly like every other deployed dotfile, and the repo's own doctrine — "never
edit `~/<file>` directly" — already covered it. The user put it plainly: _"~/.claude/settings.json
should be modified by pulse normally, why do skills need to modify that? at the worst, shouldn't the
harness modify after a permission from the user?"_ Both halves are right, and the second names the
one legitimate writer: the harness's own "Yes, and don't ask again" saves to the **project's**
`.claude/settings.local.json`, which is a permission asked and an answer recorded where it belongs.

[DECISION: **the classifier finding stays as the reason a hand edit is also awkward, but it is no
longer the rule.** Keeping "use Edit, not Bash" as the instruction would have left an agent
confidently hand-editing a generated file by the recommended tool — the failure the deployed-dotfile
rule exists to prevent, arrived at through a rule meant to help. What replaced it names the declared
fields (`claude_permissions_allow`/`_deny`/`_ask`, `claude_additional_directories`,
`claude_default_mode`, `claude_statusline`) and the two tasks that apply them, so the reader has
somewhere to go rather than only something not to do.]

[PITFALL: **a wrong path pattern in a permission rule fails silently rather than erroring**, which
is why the rewritten rule names the spellings. Confirmed 2026-09-05: a deny declared as
`Read(**/.env)` read a decoy `.env` straight through, because a bare pattern anchors to the _current
directory_ and so covers only whichever repo the session happens to be in. Re-declared as
`Read(//**/.env)` — `//` being an absolute path from the filesystem root — it refused the same file
through the Read tool and through Bash `cat`, while a Python subprocess still read it, which is the
documented boundary rather than a gap. Also confirmed the same day: a rule applied by
`inv ai.install-skills` takes effect in the **running** session, no restart, which removes the last
practical excuse for touching the file by hand.]

## Committing to a repo that is or might become public

Measured 2026-08-28, and the reason the rule exists at all: an agent published, in a public repo, a
plan tabulating six employer/client root directory names plus one client's internal project path,
and a second public repo had four work email addresses committed inside a listing of SSH key
filenames. Both were written by agents with no rule telling them not to. Moved here from the
deployed file 2026-08-30 — it had been the largest block of inline provenance left in any rule, and
criterion 3 puts a dated confirmation in this file. The rule keeps the instruction and the
mechanical check; what it no longer carries is the incident.

### One scan per push, replacing the scan at every commit

Changed 2026-11-30, from a decision of the user's on 2026-11-29 in an agent-skills session, which
took that repo's `plans/2026-09-29-scan-has-no-outgoing-mode-for-a-repo-push.md` lean: one scan per
push becomes the documented gate for repos, as it already was for the plans stores. Until then the
rule prescribed `scan --mode staged` before every commit. This repo's adherence corpus
(`plans/2026-09-02-agents-md-adherence-sample-corpus.md`, samples 27 and 29) has two sessions that
made 13 and 14 commits to a public repo without one. A scan that is run once per push beats one that
is skipped at every commit, and nothing is published before the push.

`--mode outgoing` shipped in agent-skills `d5376d7` for this. It reads exactly the range a push
publishes, `@{upstream}..HEAD`, or every branch on a first push. So it stays usable on a repo whose
old, already-owned hits make `--mode history` fail on every run: sample 29's retroactive check got
55 such hits and nothing about its own commits. `--mode history` stays as the audit of what is
already published.

**Form (criterion 4):** a discipline failure, skipped under pressure, answered by moving the check
to the one moment that cannot be repeated, and by an exact command rather than a second reminder.

### Data flowing outward to a vendor

Added 2026-08-30, from the user 2026-08-29: _"as a general rule, we dislike data flowing out to
vendors."_ Stated while reviewing `claude plugin eval`'s HTML report, which publishes to claude.ai
by default and needs `--no-publish` to opt out. It extends the public-repo section rather than
opening a rule of its own, because it is the same principle that section already frames — what
leaves this machine, and what cannot be taken back — applied to a vendor feature instead of to repo
content. Its miss is silent the same way: a default-on upload succeeds quietly and is never
discovered by observing normal behaviour.

## git fetch/push needing an SSH key

Both incidents the rule narrates, with their dates, moved here 2026-08-30 — the narratives stay in
the rule, because each names the wrong move the reader is about to make and a session reaching for
`ssh-add` does not take a reference hop first.

Confirmed 2026-08-28: a session read a `Permission denied (publickey)` failure as a missing key, ran
`ssh-add`, and had the user type a passphrase into three dialogs for a key that was already loaded
in the other agent and needed none. Confirmed 2026-08-29: a session applied `ssh.check`'s verdict,
then ran a bare `git fetch` two turns later and got the identical publickey error while every key
sat unlocked in the keyring's agent — the failure the export-vs-prefix distinction exists to
prevent, and the reason that distinction stayed emphatic in the rewrite below. `gh` was verified
unaffected in the same session; it authenticates with its own token.

Rewritten 2026-08-30 to bound the prefix. The section had opened with "Run the `git` command as
normal" and then, two paragraphs down, an emphatic unconditional-sounding imperative: "Prefix
instead, on every call that talks to the remote over ssh." The conditional that governs it — that
`ssh.check` has diagnosed a shell pinned to the empty agent — was stated once, in a heading
sentence, and the emphatic paragraph below outweighed it. Sessions read the prefix as the house
style for pushing and applied it without ever having seen a `Permission denied (publickey)`.

The fix keeps the emphasis where it was earned. The export-vs-prefix distinction stays emphatic,
because the failure it prevents is expensive — a session that exported instead of prefixing saw the
next command fail identically, read it as "the fix didn't work", and went back toward `ssh-add`.
What changed is scope: the default is stated first and more emphatically ("run the plain `git`
command — no prefix and no wrapper"), an explicit line says everything below fires only after a
command has actually failed, and the prefix paragraph now says it applies for the rest of that
diagnosis rather than to every ssh call forever.

**The authoring hazard this is an instance of**, worth checking for whenever this file is open: a
conditional stated once in a heading sentence, followed by an emphatic imperative that reads as
standing advice when quoted or skimmed alone. Rules in this file are retrieved by scanning, so the
most emphatic sentence in a section is the one that fires — if that sentence is the exceptional
branch, the exception becomes the default.

## The permission model in force

### Auto mode withdraws Grep

Measured 2026-08-30. Auto mode's system note asks the session to work through Bash rather than the
dedicated tools, which inverts "Viewing, searching, or editing files". Four sessions had been
measured for their Bash rates without settling which instruction wins. A fifth found the reason the
question could not be answered as one question: `Grep` is **not available** under the note —

```
Error: No such tool available: Grep. Grep is not available in this session —
search file contents with `grep` via the Bash tool instead.
```

— while `Read`, `Edit` and `Write` stayed and were used 17, 35 and 2 times against 164 Bash calls in
the same session. So the search half is not a conflict at all: the rule has no referent, every
`grep`/`rg` call is forced, and counting those as adherence failures measures the harness rather
than the agent. The read/edit half is a real choice and is where a rule can direct behaviour. The
note's own wording hides the distinction by saying to fall back to a dedicated tool "only when Bash
genuinely cannot do the job", which reads as a preference among available tools rather than as one
of them being gone. Full sample history is in
`plans/2026-08-28-auto-mode-contradicts-bash-rules.md`.

### A classifier denial is context-dependent, and the rule said the opposite of what applied

Added 2026-09-28. On 2026-09-27 an `invoke-stubs` session in auto mode was denied
`plans.py new no-ci-on-a-repo-whose-push-is-a-release` twice, `[Irreversible Local Destruction]`,
for a command that creates one markdown file. The denial text forbids reaching the same outcome
another way, so the finding went unrecorded in that repo. The rule above told that session a prompt
is "friction, never a prohibition", which is true of the allowlist and false of this.

The filed report guessed that the bare `new` form was the trigger, since `--for` calls passed. Its
transcript says otherwise:

- There were exactly two denials of `new`, both with the same topic and the `agent-skills` checkout
  path. The first came 35 seconds after the classifier denied an `rm -r … && git -C …` chain.
- The same topic under the installed path was not denied; it failed on a missing config instead.
- A later "denial" of a `--for` call was an artefact of reading the transcript: its output mentioned
  the classifier because the plan it created was about the classifier.

The discriminating probe ran in this repo on 2026-09-28, in auto mode, with no rule covering
`plans.py` in `settings.json`. Both the installed path and the checkout path, bare `new` with that
same topic, were **approved**. So the command text is not the trigger.

The docs agree (code.claude.com, `permission-modes`, "How the classifier evaluates actions"): the
classifier sees user messages, non-read-only tool calls and CLAUDE.md. The `auto-mode-config` page
says a narrow Bash allow rule resolves before the classifier runs.

[PITFALL: **counting denials by searching a transcript's tool results for "classifier" over-counts
once the session starts discussing the classifier.** The first pass reported five denials where
there were three, because plan output and commit messages about the denial contained the word. Match
the denial sentence, `denied by the Claude Code auto mode classifier`, not the noun.]

## A narrow check grows into design work

Corrected 2026-08-30 — the rule's mechanism contradicted the user. It said to "suggest or move into
plan mode"; the user, 2026-08-29: _"you can write a plan in md, i don't like plan mode because it
creates files in other places than the ones we typically use."_ The intent is right and kept: scope
growing unnoticed is a real failure and the rule should keep warning about it. Only the response
changed, to writing a `plans/*.md` file via the `plan-docs` convention, which puts the design in the
repo it belongs to and under version control. The trailing sentence about "exiting plan mode" was
reworded to match, since there is no longer a mode to exit; the approval signal it describes
("Implement and document …") is unchanged and still correct.

## Setting up a repo's agent instructions and skills

Reversed 2026-11-25. Until then the rule said a repo's `CLAUDE.md`, if present, is a plain symlink
to `AGENTS.md` and never an `@AGENTS.md` import — right while Claude Code read only `CLAUDE.md`,
since a symlink showed every harness the same bytes with no Claude-only syntax.

Claude Code 2.1.277 started reading `AGENTS.md` itself, with one condition that turned the symlink
from a shim into the wrong default: it reads `AGENTS.md` only while no `CLAUDE.md`,
`.claude/CLAUDE.md` or `CLAUDE.local.md` exists in the working directory or above it (its memory
docs, section "AGENTS.md", mirrored in the research library on 2026-11-25). The content was
identical either way, so nothing broke; but the target is one source of truth, and a second name for
the same bytes is also what several other agents read as a fallback. So the rule now says no
`CLAUDE.md` at all, and every personal repo's symlink was deleted the same day.

The skills half did not change in substance. Claude Code still reads nothing under `.agents/`, so a
repo with skills keeps one `.claude/skills` link, now required to be relative after two repos were
found carrying absolute ones into their history. The survey behind both halves, fourteen agents
checked against source or vendor docs, is
`plans/2026-11-25-agents-md-and-agents-skills-as-the-only-source.md`.

## Where durable knowledge goes

Retitled 2026-08-30 from "Saving to cross-session memory". The rule it documents had itself been
renamed and moved out of the "Claude Code specifics" cluster (see the 2026-08-29 entry below), and
this heading was left behind naming the old trigger — so the rule and its evidence, which this file
keeps findable from each other by name, no longer matched. Nothing else changed.

Confirmed 2026-08-22: auto-memory is a separate `memory/` folder per project directory —
`repo-tasks`, `power-user-linux-setup`, `scaffoldapy`, and the `*-polite-mcp` repos each had their
own, none shared — so even a general cross-repo preference saved there is invisible everywhere else.
The same session found ~30 accumulated entries, several duplicating `~/.agents/AGENTS.md` or
existing skills verbatim; the full migration story is
`plans/2026-08-22-memory-to-agents-md-migration-sweep.md`. The underlying reason `AGENTS.md` beats
memory (reviewable, one source of truth instead of N per-project copies) applies across repos
exactly as it does within one.

Ruled absolute 2026-08-29, by the user: no memories, for any harness, for any project, for any
reason — project data and user-wide practices must not be vendor-locked. The rule was rewritten
2026-08-30 to say that flatly, and moved out of the "Claude Code specifics" cluster into "Where
durable knowledge goes", because sitting under a vendor heading made it read as a note about one
product's feature rather than a general routing rule. The carve-out stated in the same breath is
harness **configuration** (`settings.json`, hooks, keybindings), which describes the tool rather
than the work. Stating the mechanism instead of the prohibition is what previously let a session
reason its way to an exception, so the wording leads with the ban and names the three destinations
that replace it.

### The within-a-file half, added 2026-09-12

The routing rule above answers _which file_. It said nothing about what belongs in a repo's
`AGENTS.md` versus a comment at the line that implements it, and that gap is what a leanness pass on
this repo's own instructions file measured.

**Measured 2026-09-12**, on `power-user-linux-setup`'s `AGENTS.md`: 18 sections, 4,157 words, all of
it genuine repo instructions — nothing wanting to be a skill by the tier test, and no 864-line
problem like the deployed file has. The drift was in three mechanical categories, and the third is
the one that produced the rule:

| category                             | found                         | where it went                        |
| ------------------------------------ | ----------------------------- | ------------------------------------ |
| dated evidence inline                | 9 sentences across 5 sections | the `contributing/` page per topic   |
| duplicates a global rule             | `Git workflow`                | trimmed to the half not covered      |
| duplicates an implementation comment | 2 sections, ~315 words        | deleted; the comment already says it |

The two large sections restated things the files an agent would actually be editing document
themselves — `devcontainer.yml` and `install-smoke.yml` on what gates the `stable` tag, and
`tasks/cli.py`'s module docstring on the namespace derivation. Each copy could go stale against its
source independently, and the installer's had three sources.

[PITFALL: **the rule that most looks like duplication is the one that must stay.** `AGENTS.md`
restates that a new task ships in `spowse` unless marked `@util.dev_only` — which `tasks/cli.py`
also explains, so it scans as a clean cut. It is not: the agent who needs that rule is adding a task
to `deploy.py` or `apt.py` and has no reason to open `cli.py` at all. The decision fires at the
moment they type `@task`, in a file that says nothing about it. Cutting it would have shipped a
repo-authoring task to every machine, silently, which is exactly the failure the rule prevents.]

**The estimate was wrong in the same direction twice, and by a lot.** The drift pass was predicted
at ~400 words and delivered 152, because most evidence became a pointer rather than going away; the
structural pass was predicted at 610 and delivered 315, because more content turned out to be
genuinely non-duplicated once it was rewritten rather than scanned. A third, splitting the deployed
file's largest rule the same day, predicted 350-450 words for the result and produced 525.

**Three for three, always optimistic: scanning for reducible text overcounts it.** The test is only
decidable while writing the replacement, because what reads as restatement while skimming turns out
to be the one phrasing that carries a distinct trigger. So quote a range, say it is a floor, or
quote nothing — and measure after, not before.

The inverse case is worth keeping too, because it is the clearest statement of what an always-loaded
file is for: the largest section, at 536 words, was **left alone deliberately.** It opens with
"before editing any file under `~/`, grep `setup.toml`" — a discovery instruction, where no
implementation site can help, because the reader does not yet know which file to open.

## Choosing a mechanism for agent instructions, skills, or tools

Admitted 2026-09-02, from the leanness pass's parked list, where it had waited since 2026-08-26 for
that pass to close. It is the **general form of the rule above**, which is why it took a heading
rather than extending it: "never a harness's own memory store" is one instance of a constraint that
has to fire before a design exists, and a rule filed under where knowledge goes cannot reach a
session choosing a mechanism to build on.

The vocabulary — `AGENTS.md`, Agent Skills, MCP — is not a preference among equals. Each is a
cross-tool convention with more than one implementation, so work expressed in it survives a change
of harness; a vendor mechanism does not, and the design built on it is thrown away rather than
moved. The admissible use is **plumbing**: a `settings.json`, a hook, a keybinding, anything that
makes one agent work better on this machine without carrying instructions or knowledge. Plumbing
versus carrier is the same distinction the memory rule draws as configuration versus work, one level
up.

Tier 1 on the admission criteria: it can fire on any turn in any repo, and the miss is silent and
expensive — the design reads as finished and works, right up until a second harness is onboarded. No
topic-owning skill covers it, so there was nowhere else for it to go. The constraint was first
stated by the user during the artifact-authoring work, after a design had nearly been built the
other way; that near-miss is the evidence, and there is deliberately no measured rate behind this
one.

## Fragments are subjects, dependency is a label

Landed 2026-08-30. `config/agents-md/` went from three fragments split by dependency to seven split
by subject — `preamble.md`, `agent-knowledge.md`, `git.md`, `bash.md`, `research.md`,
`verification.md`, `collaboration.md` — each owning the single `##` cluster named after it. What a
rule _assumes_ moved onto its heading as a label: `[Claude Code]` on nine rules, `[needs <thing>]`
on six, nothing on the rest.

**Why a dependency partition was rejected.** All 38 rules were classified by what they depend on,
and about ten turned out to be a portable principle wearing a local instantiation — "About to
commit" is universal and names `inv quality.precommit`; "Committing to a repo that is or might
become public" is universal and names `plans.py scan`. A rule may not live half in one fragment and
half in another, so any dependency partition forces each of those to a side, and filing a universal
rule under PULSE because it names an `inv` task misdescribes when it fires. A label is the only form
a rule can carry without moving.

**The whole-`##`-section constraint stopped binding rather than being dropped.** With fragment and
cluster both keyed to subject, each fragment contributes exactly one cluster, so the rule is
satisfied by construction. It never needed relaxing; it needed the two axes to stop disagreeing.

**The vocabulary is closed at two shapes**, enforced by `tests/unit/test_agents_md.py`. An open one
is how a label set stops meaning anything: nothing tells a reader whether `[Claude]` and
`[Claude Code]` are the same claim, and no grep can either. A coarse `[PULSE]` was rejected for the
same reason a checkable claim is worth more — `[needs direnv]` can be verified against
`[packages.direnv]`, and a future "someone disabled direnv" warning has something to read. That test
earned itself immediately: `[needs plan-docs]` was written first, looked like a package name, and is
a skill arriving through `[packages.agent-skills]`; a label whose form implies a check it does not
pass is worse than no label.

**Which rules got a `[Claude Code]` label was a judgement, and the sweep that looks like it would
answer it is wrong.** Seven of `portable.md`'s 29 rules named Claude Code tools, in three different
ways, and the difference decides how the rule should read once labelled:

- **Incidental** — the name swaps out for free ("a `Read` of the log", "copy to the scratchpad").
- **Mechanism-named** — the action is portable and the tool is not; both `AskUserQuestion` rules.
- **Harness-factual** — genericising makes the claim false or vague: "the Bash tool reports it
  whenever it is non-zero", the whole of "Viewing, searching, or editing files", "don't reach for
  plan mode".

Three apparent hits were ordinary English and must not be "fixed" — "Write about that work by its
shape", "Read the SHA", "Read-only `git -C` verbs". A mechanical pass over capitalised tool names
flags all three, which is the standing argument against doing any of this as a sweep.

**The prerequisite warning reads the labels, and that is why it was cheap.** `[needs <thing>]` gave
`inv ai.check-rule-prerequisites` something to parse; before the labels there was nothing to read,
which is why the check was deferred rather than designed up front. Two choices in it are worth
keeping:

- **Config-level, not presence-level.** It answers "is this package still declared and enabled",
  using the same precedence `inv setup` does (`setup.toml` → `overrides.toml` →
  `PULSE_EXCLUDE_TAGS`). Whether the binary is on disk is `inv verify.all`'s job. Keeping that out
  is what lets the task invoke nothing — which matters, because the allowlist auto-approves
  `<ns>.check-*` on the naming convention alone, so a `check` task that ran commands would run them
  unprompted. The bar is "declared **and enabled**": 29 packages carry `enabled = false`, so
  declaration alone was barely a check.
- **The deterministic half is a unit test; the rest stays on demand.** "Does `setup.toml` declare
  this, not disabled" depends only on committed content, so CI catches it on the breaking commit.
  `verify.all` was rejected as the home: it aborts on first failure, and a container or WSL profile
  excluding the `dev` tag makes `[needs direnv]` legitimately false, so gating there would break
  `inv setup` on a correctly configured machine.

**Verifying a re-cut that is supposed to change no content needs its own method.** All 38 rule
bodies were snapshotted before the move and diffed against the assembled output afterwards: same 38
headings, zero bodies differing. The first run of that diff reported **all 38 changed**, and the
diff was what was wrong — the deployed format leaves a leading newline the fragments do not.
"Everything changed" is nearly always a measurement bug rather than 38 real ones, and reading a
single diff concretely settled it in one command.

**The old fragments stayed tracked after being deleted from disk, and the gate caught it rather than
the tests.** `repo-tasks`' `link_check` walks `git ls-files "*.md"`, so it tried to read a fragment
that no longer existed and raised `FileNotFoundError`. Staging the deletions fixed it. Generalises
past this repo: a "which files exist" check sourced from the index disagrees with the working tree
for exactly as long as a deletion sits unstaged.

Worked out in a plan retired 2026-09-02; `plans.py archive --search "the axis they leak across"`
reads it back.

## What this setup provisions (cluster intro, retired 2026-08-30)

Renamed 2026-08-30 from "This machine & this setup". The old name and its intro ("rules that are
true because of how this particular machine and this user's repos are set up") described the cluster
as personal to one box, and that is not what is in it: measured against `setup.toml`, five of its
seven rules depend on something PULSE installs — `[packages.askpass-zenity]` supplies both the
helper and the `SUDO_ASKPASS` export, PULSE writes the `~/.zprofile` ssh-agent picker, `setup.toml`
_is_ the tool-installation rule, `[packages.direnv]` and its zsh hook are why the bare venv command
resolves, and `inv ai.install-skills` installs the skills. Only the locale rule (a desktop regional
setting PULSE does not create, though PULSE's own `config/statusline-command.sh` works around it
throughout) and the personal-repo push rule are outside that.

The distinction is not cosmetic. Stated by the user 2026-08-30: _"harness settings are not just for
this machine, they are for pulse as a holistic approach to development"_, and _"i'm not planning to
have anything machine-specific for myself in terms of agents.md — everything i change in my
workflows fundamental enough to require an agents.md or skill rule will be integrated in pulse to
happen by default as a prerequisite."_ So "this machine" was never a category the file should have
had, and calling the cluster that invited rules to be filed by where they were noticed rather than
by what they depend on. The admission test is now the dependency: does this hold because PULSE put
something there?

Superseded the same day, and worth keeping only as the step that made the next one visible. Stating
the admission test as a dependency question exposed that the fragments were the dependency axis
while the clusters were the subject axis, and that a fragment contributing whole `##` sections
stopped the two from varying independently. The resolution was to key both to subject: the cluster
no longer exists, its rules were redistributed by what they are about, and what a rule depends on
became a label on its heading — see "Fragments are subjects, dependency is a label" below.

## Bash & the CLI allowlist (cluster intro)

Rewritten 2026-08-24 around `acceptEdits` mode, after a four-day transcript audit (3,956 Bash calls;
method and numbers in the `session-bash-audit` skill's `references/research.md`). The previous intro
described prefix matching correctly but never said which permission mode the machine runs, and the
mode turned out to be the variable that mattered: every session in the audit window ran in `auto`
mode, where a classifier decides unmatched calls and the harness injects a system reminder telling
the agent to prefer `cat`/`sed -n`/heredocs over Read/Edit — the inverse of the rule below it. No
wording in this file can out-rank a live system-prompt directive, so the fix was the mode
(`claude_default_mode` in `setup.toml`), and the intro now states the mode so the rules read as a
description of the system in force rather than as preferences. The "global option before the verb"
clause records the one real ask-rule bypass found: `Bash(git push:*)` does not match
`git -C /path push` (81 such calls in the window, all run unprompted under auto mode's classifier).

## Composing a Bash call

**The user's own words on chaining, moved here 2026-09-12** when the rule was cut to its
imperatives. Said 2026-09-01, on a `git add && scan && git commit -F … && git log` chain: _"i don't
like this chaining at all, it obscures the commit message, which is what i want to read when i
approve or not approve this."_ The rule states the consequence; this is where the instruction came
from.

The `git -C` half's measurement, for the same reason: it ran at **23% of all calls in one session
that typed no `cd` at all**, which is the shape the rule compresses to "six times as often as the
banned `cd` ever occurred". A rule that says a mistake is common needs somewhere to show it is.

Rewritten 2026-08-24 from "prefer several simple calls" to "one command per call" with a closed list
of two permitted chain shapes, after the audit measured 64–71% of Sonnet/Opus calls chained (13–24%
five or more parts) with the previous wording in force. The earlier rationale was prompt friction
only; under a mode that never prompted, the model read "friction cost, never a prohibition" as "no
cost" and chained freely. The new text names the costs that hold in every mode — one output and one
exit code per call, parallelism already free, `echo "=== ==="` as the tell — because a rule whose
reason has evaporated is a rule that gets ignored, however strongly worded. The own-repo `cd`
clause: 114 `cd <session's own repo> && …` calls in the window, cargo-culted from the documented
cross-repo form.

The rule's earlier form claimed a chained command can never match an allow rule
("`cd some/dir &&
git status` no longer starts with `git status`, so it can't match
`Bash(git status:*)`") and banned `&&` outright. Corrected 2026-08-23 on two independent sources: a
live test (`cd /tmp && git
status` and `cd /tmp && cat /etc/hostname`, neither prompted) and
`code.claude.com/docs/en/permissions.md`'s "Compound commands" section, read in full twice in
separate sessions — Claude Code splits on `&&`, `||`, `;`, `|`, `|&`, `&`, and newlines, and
evaluates each subcommand against the rules independently (newline being a recognized separator also
means `\` line continuations have zero effect on matching). The `bash -c` claim survives because the
outer `bash` is itself classified dangerous (`cli-allowlist/rules/bash.json`) and renders as `ask`.

Held conservative rather than loosened further:
`plans/2026-08-22-compound-command-permission-audit.md` still carries an unexplained report of a
write-classified command executing without a prompt inside a compound command — until that
incident's mechanism is understood, the guidance stays "prefer simple separate calls" even though
the documented per-subcommand model would permit more chaining.

The "friction cost, never a prohibition" clause exists because the old ban was obeyed literally: an
agent in a `repo-tasks` session concluded legitimate cross-repo work was impossible (the fix needed
one chained command, chaining was "banned") and reported it as a limitation instead of paying one
approval prompt — abandoning real work to dodge friction, strictly worse than any number of prompts
(`plans/2026-08-23-cross-directory-command-execution.md`, retired).

The redirect shape (`<cmd> > <file> 2>&1; echo $?`) was dropped from the permitted list on
2026-08-25. It had been admitted the day before as the safe substitute for `2>&1 | tail`, and the
user then reported "a LOT of invoke tool output redirects, exit codes, redirected output reading
later instead of default agent tools" across three repos. The rule was self-contradictory: this
section sanctioned the form, "Viewing, searching, or editing files" said not to append
`; echo "EXIT=$?"`, and "Reading a command's result" recommended `command; echo $?` — so models
followed the sanctioned form for every gate (the audit's `echo-exit` pattern rose from 0 to 10–11%
of Fable/Opus calls in the day it was in force). Verified live 2026-08-25 before rewriting: a plain
`inv quality.precommit` run reports nothing on exit 0 and an explicit `Exit code N` otherwise, and a
1 MB output was saved to a file by the harness with the path in the result — every property the
redirect form was reaching for, in one call instead of two and with no `$VAR`-target prompt. The
second driver was the 1 MB itself: 4,145 basedpyright warnings on a green run, which any model will
try to keep out of context. That was a gate-output problem rather than a wording fix, and it was
fixed at the source — this repo is at zero warnings with `failOnWarnings: true`, so the gate's
output fits one tool result again. See `repo-tasks`' `contributing/type-checking.md` for how.

Merged 2026-08-30, in the leanness pass's first round
(`plans/2026-08-26-agents-md-leanness-pass.md`). Two changes, both removing a claim's _second_
statement rather than the claim:

- **The redirect paragraph lost its own explanation of what the Bash tool already reports**, keeping
  the imperative and pointing at "Reading a command's result", which states it in full. The same
  claim had been written out in three rules across two clusters — this section, "Viewing, searching,
  or editing files", and "Reading a command's result" — which is the configuration recorded below as
  having previously made models follow the wrong one.
- **The cwd sentence was a contradiction, not a duplication, and was resolved against this file.**
  It asserted that "`cd` sticks: cwd persists into the following calls on current builds"; the
  measurement under "Running a command against a different repo" below records both behaviours in
  one session on one build, and that rule says to assume neither. The confident half was the stale
  one and now reads "treat cwd as unknown". The practical consequence it existed to state — the next
  call assuming the session repo must re-establish it — is unchanged.

### The `| tail` half of the gate clause

Added 2026-09-04, and structural rather than emphatic — which matters, because the adherence watch's
standing `[DECISION: adherence, not wording]` rules out saying an already-concrete rule louder.

The gap was that **one hazard was split across two triggers, and neither was the one a session reads
while about to run a gate.** This paragraph named only the redirect shape (`> log 2>&1; echo $?`);
the `| head`/`| tail` ban lived in "Viewing, searching, or editing files", whose trigger is viewing
a file and whose stated cost is losing data the harness would have kept; and the exit-code mechanism
lived a cluster away in "Reading a command's result". A session running
`inv quality.precommit 2>&1 | tail -6` matches the third trigger only, believes it is discarding
pytest progress rather than losing data, and never reaches the sentence that says `tail` returns its
own exit status. So the shape is now named here, at the trigger where it happens.

Evidence: three consecutively sampled sessions in
`plans/2026-08-23-global-agents-md-adherence-watch.md` (15, 16, 17) each reported a gate green off a
`tail`-ed run, and each re-ran bare afterwards and held — right by luck of the run rather than by
evidence at the time. Sample 17 measured `exit-masked` at 22% against a 20% corpus average over
7,580 calls, so this is not a tail-end behaviour. Session 14 above is the same shape one step
sharper: that session had measured the harness's output ceiling, written "there is no legitimate
`head`/`tail` case left to carve out", committed it, and produced the shape forty minutes later.

Kept to the leanness pass's shape deliberately. That pass removed this paragraph's own restatement
of what the Bash tool already reports, keeping the imperative and pointing at "Reading a command's
result" — so the mechanism is still a pointer here, and what was added is one imperative naming the
shape plus the measurement, which is new evidence rather than a second statement of an existing
claim.

That `[UNVERIFIED:]` was answered on 2026-09-05 and the answer was no: four sessions after `bba2ed9`
measured 50%, 6%, 15% and 25%, inside the spread sessions already showed. So this paragraph is now
the fifth wording that did not move a rate, and the clause it carried has shrunk accordingly — see
"The pipe half stopped being true" below. **What is left here is the output cost, not the exit
code**: under `PIPE_FAIL` a `tail`-ed gate reports its real status, so the remaining harm is that
`tail -N` discards the lines naming what failed, leaving the one call that says something is wrong
unable to say what. The three sampled sessions stay recorded above as the measurement that retired
wording as the lever; they are no longer the reason the shape is banned.

### The `git -C <own repo>` clause

Admitted 2026-09-02 from the leanness pass's parked list, as a clause rather than a rule: it is the
existing `cd` ban failing in a way the ban itself causes, so it belongs where the ban is stated and
the rule count is unchanged.

**The rule was creating the behaviour it forbids.** Measured 2026-08-29 by `session-bash-audit` over
two days and 2,077 calls, after the user corrected a session mid-task ("you don't need cd, you're in
this repo"): `cd` into the session's own repo occurred **14** times — agents comply — while
`git -C <own repo>` occurred **89**, up to 18% of one session's calls. The same rule that bans the
`cd` recommends `git -C <path>` as the directory-scoping option for a cross-repo step, so agents
reach for that flag against their own repo six times as often as they ever ran the banned form.

Two later samples say the rate is a **per-session disposition rather than a machine-wide trend**:
23% of one `agent-skills` session's calls (`cd-own-repo` 0% in the same session, so the habit the
rule was written against was fully avoided and its replacement scored worse), against 0% in another
session in the same repo, the same shape of work, the same day's rules. That does not weaken the
clause — one session in five reaching 23% is worth a sentence — but it does mean no wording change
should be judged by the aggregate.

The mechanism named in the rule comes from the second of those sessions: it ran three cross-repo
chains, saw the harness confirm `Shell cwd was reset` each time, and then wrote every later call
defensively with an absolute `git -C`, including calls where cwd had never moved. So the clause ends
on scope rather than on prohibition — a caution outliving the situation that justified it.

## Viewing or editing a file

**Split out of "Viewing, searching, or editing files" on 2026-09-12.** That heading was a topic
rather than a trigger — criterion 1 — and carried three of them at 921 words. It also carried a
`[Claude Code]` label that was true of the harness-tool half and wrong about `fd`/`rg`, which
transfer anywhere. The three rules now state their own triggers and the label sits only where it
applies. The evidence below moved with its rule; nothing was dropped.

The `; echo "EXIT=$?"` clause was cut to one sentence 2026-08-30, same round and same reason as
above: the tool-reports-the-exit-code explanation now lives once, in "Reading a command's result".
The prohibition itself is untouched. Worth watching rather than assuming settled — that shape was
measured at 10–11% of Fable/Opus calls in the day a contradictory version was in force, so it is a
rule with a known miss rate, and the finding below says to strengthen language rather than lengthen
explanation when one is missed. What was removed here is neither: it is the third copy of an
explanation — **not on SCALEDIF's authority**, which this sentence used to claim. That result is
about pairs of instructions that are hard to satisfy together, not repeated prose; see "Conflict
between instructions, which is not duplication" above, corrected 2026-09-13. The reason is this
file's own and needs no paper: the same claim written out in three rules across two clusters is the
configuration recorded under "Composing a Bash call" as having made models follow the wrong one.

The `| head`/`| tail` clause, added 2026-08-24: 1,128 of 3,956 audited calls (29–32% for
Sonnet/Opus) piped tool output through `head`/`tail`; 662 of those were `2>&1 | tail/head/grep`,
which also masks the upstream exit code (364 of them wrapped a quality or test gate); 201 truncated
a search whose purpose was completeness; and 51 times the same command was re-issued with a larger
limit after the truncated view proved insufficient. The habit is context anxiety — the harness
already truncates large output and persists the full text to a file, which the model isn't told. The
clause states that fact rather than just forbidding the pipe, because the previous "Reading a
command's result" rule (exit codes) and "Generalizing from a sample to a set" rule (search
truncation) both existed and neither connected to the reflex.

The redirect-then-filter clause, added the same day from the session that wrote the rule above:
audited an hour later, it had 124 Bash calls at 65% chained and 36% `head`/`tail` — worse than the
Fable baseline it was citing. Two causes. The rewritten file never reached that session (instruction
files load at session start; the auto-mode reminder was still live), which is the documented
mechanism and needs no fix. And with the rule fresh in working memory the habit held anyway, because
nearly every violation was one shape the rule gave no substitute for:
`gate > log 2>&1; echo $?; sed … log | rg … | head` — the permitted capture form with a filter
tacked on to keep a 5,000-line log out of context. The clause names the substitute (Grep/Read on the
log, as a second call) and the reflexive `; echo "EXIT=$?"` that the tool makes redundant. The
`session-bash-audit` script measures the shape as `redirect-then-filter`.

## Searching a tree, by name or by content

### The `fd` clause, and an exemption list that cost more than it protected, 2026-09-05

Same sentence, same paragraph, two halves that never adhered alike: `rg`-over-`grep -r` measured 92%
on 2026-08-29 and 94.5% a week later, while `fd`-over-`find` measured 57% and then 60%. Nothing was
changed in between, so the second reading is the control — the gap is a property of the clause, not
noise.

[DECISION: **the difference the numbers point at is the exemption list, and it was cut on its own
hit rate.** The `rg` half carries none; the `fd` half carried "plain `grep`/`find` stay fine for
non-recursive lookups, `find -exec`/`-delete`, or portability". Of **37** real `find` calls in the
measured week, **2** qualified for it — one `-printf`, one inside a `docker run` on an image with no
`fd`. So it was covering 5% of calls while sitting next to the preference the other 95% read past.
It is restated rather than deleted, because `find -exec` genuinely is outside `fd`'s remit and a
rule that is wrong loses more than a rule that is over-broad — but as a bar with **its own hit rate
inside it** ("2 of 37 `find` calls qualified"), which is the difference between a list that reads as
permission and one that reads as a threshold.]

The `fd` half also became a translation — `find <dir> -name '*.py'` → `fd -e py . <dir>` — for the
same reason as the `rg -r` clause rewritten the same day: a substitution is exercised whenever the
tool is reached for, a preference only at the moment of doubt. And the `rg` half lost its passenger,
shrinking to one clause, which is what a 94.5% rule should cost in a file this size.

[PITFALL: **`fd` returns nothing rather than erroring for a gitignored or dot-directory target, and
the clause had sold `.gitignore`-awareness as pure upside.** Probed in this repo: `fd activate`
returns **0** where `find -name 'activate*'` returns 7 — `.venv/` is both hidden and ignored — and
`fd -I` alone is still 0, `fd -HI` is 10. One encounter with that teaches an agent that `fd` does
not find things, which is a durable reason to stay on `find`; naming `-H`/`-I` in the rule is a
credibility fix. It accounts for only about 5 of the 37 calls, so it is not the cause.]

[PITFALL: **29% of this rule's apparent miss rate belongs to a different skill.** 10 of the 35
avoidable `find` calls are `find ~/plans …`, which route to `plans.py list` and `archive --search`
rather than to `fd` — the `plan-docs` skill says so explicitly. A re-measurement that reads all 35
as an `fd` question will attribute another skill's adherence to this clause's wording, in whichever
direction the number happens to move.]

### Hidden paths: why `-H` is the default posture, added 2026-09-12

Raised by the user 2026-09-08, in their own words:

> when using for repo searches, fd and rg should probably include hidden directories, and rely on
> gitignore to avoid files that shouldn't be worked on, although i realize it might be easier said
> than done.

The trigger was a real miss in the same session: `rg 'uses: ' <template>` returned **nothing** while
`template/.github/workflows/ci.yml` sat right there. An empty result reads exactly like "already
clean", and it was caught only because a `fd` listing run moments later disagreed with the count.

**The intuition holds and the cost is small.** Measured on two repos, 2026-09-08 and re-measured
2026-09-12:

| invocation                       | repo A     | repo B    | `.git/` | gitignored |
| -------------------------------- | ---------- | --------- | ------- | ---------- |
| `rg --files`                     | 130        | 146       | out     | out        |
| `rg --files --hidden`            | **3,319**  | **4,185** | **IN**  | out        |
| `rg --files --hidden -g '!.git'` | 144        | 152       | out     | out        |
| `fd -t f .`                      | 130        | 146       | out     | out        |
| `fd -t f -H .`                   | 144        | 152       | out     | out        |
| `fd -t f -HI .`                  | **17,081** | —         | in      | **IN**     |

Everything `--hidden` adds to a correctly-spelled search is something you would want searched —
`.github/workflows/*`, `.envrc`, `.editorconfig`, `.dockerignore`. `.gitignore` does the rest
exactly as the user proposed: `.venv/` stays out under `--hidden`, because it is ignored rather than
merely hidden.

**The two tools are not symmetric, which is why one sentence covering both would be wrong about
one.** `fd` has its own default rule excluding `.git/` and needs nothing; `rg` has no such rule, so
`--hidden` alone walks `.git/objects` for a 25-29x blow-up. Re-measured 2026-09-12: the unanchored
`--glob '!.git'` is correct — it matches the path component, so all six `.github/` files survive and
nothing under `.git/` leaks. `'!.git/'` gives an identical count, so the trailing slash is optional
rather than load-bearing.

[PITFALL: **`-I` is the dangerous flag, not `-H`, and the rule used to pair them.** The old wording
recommended `-HI` "for a target that is both", which is right for a targeted lookup of a known-
ignored file and badly wrong as a posture: `-I` disables the very `.gitignore` mechanism the whole
proposal relies on. Pairing them is also what made the safe flag look expensive — `-H` costs six to
eleven files, `-I` costs seventeen thousand.]

[DECISION: **the reword only, not `RIPGREP_CONFIG_PATH`.** `rg` has a config-file lever and `fd` has
none, so a uniform mechanism is impossible from the start — but the deciding argument is this
corpus's own least-surprise rule: a config file changes `rg` for the human, for every script on the
machine and for every agent, invisibly, so a command reading `rg foo` behaves differently here than
in its own documentation and nothing at the call site says so. That is the same objection this
corpus makes to harness hooks that fire behind the agent's back. Against it: it is the only lever
that cannot be forgotten, and this failure is one of forgetting — so it is parked rather than
refused, to be reconsidered if the reword is measured and does not hold.]

[PITFALL: **this anti-pattern is close to unmeasurable from a transcript, so the audit-row-first
sequencing used for the neighbouring `fd` clause does not transfer.** `rg foo src/` and
`rg foo <dir-with-hidden-children>/` are the same string; whether the answer was under a
dot-directory depends on a tree the transcript does not contain. Every existing `session-bash-audit`
row keys on command _text_, which is sufficient for them and is not sufficient here. That is an
argument for rewording on the evidence above, not for doing nothing.]

**One question stays open and is scoped out of the wording deliberately.** Whether the harness's own
`Grep`/`Glob` tools share this descent-versus-named behaviour is unmeasured: both sessions that
reached the question ran in auto mode, where `Grep` is withdrawn (`No such tool available`) and
`Glob` is not offered either, so neither could be probed — confirmed again 2026-09-12. A rule that
makes Bash `rg` see `.github` while `Grep` silently does not would be worse than either answer
alone, so the clause says "these are the Bash spellings" rather than speaking for tools nobody has
tested. Four calls from an ordinary session would settle it.

### Gitignored directories stay ignored when named, added 2026-09-28

"Name the directory" was stated as the flagless way into a hidden path, and read as if it worked for
any path. It does not for an ignored one. Found in an invoke-stubs session, 2026-09-27: looking for
a string in the installed `repo_tasks` package under that repo's `.venv`, both
`rg -n '<string>' <repo>/.venv/lib/python3.11/site-packages/repo_tasks` and
`fd -t d repo_tasks <repo>/.venv/lib` returned nothing, exit 1 and no warning, and the session
nearly concluded the package lacked the code it was about to read. `rg --no-ignore` found it.

Reproduced here 2026-09-28 against this repo's own `.venv`:

| invocation                                                  | result             |
| ----------------------------------------------------------- | ------------------ |
| `rg -l 'def task' .venv/…/site-packages/invoke`             | nothing, exit 1    |
| `rg -l --no-ignore 'def task' .venv/…/site-packages/invoke` | 4 files            |
| `fd tasks.py .venv/…/site-packages/invoke`                  | nothing            |
| `fd -I tasks.py .venv/…/site-packages/invoke`               | `invoke/tasks.py`  |
| `rg -c 'def task' .venv/…/site-packages/invoke/tasks.py`    | 1 — a named _file_ |

So the distinction is directory versus file: a named file is searched regardless, and a named
directory is walked with ignore rules applied to its children. A `.venv` is doubly covered, since uv
writes its own `.gitignore` containing `*` into it, so it stays ignored even in a repo whose root
`.gitignore` forgets it.

[DECISION: **one clause on the existing "Name the directory" bullet, no new heading**, so the rule
count is unchanged. The fix names `-I`, which the paragraph below the bullet already restricts to a
targeted lookup of something you know is ignored — this is that case, scoped by the named directory
rather than by one filename, so the two sentences agree rather than compete.]

## Translating a `grep` invocation to `rg`

The `rg -r` clause, added 2026-08-26 from a live occurrence. Retiring a plan file meant grepping
every repo for inbound references; the call was written `rg -rn <pattern> <dir>`, reaching for
`grep -r`'s recursive flag. `rg` is recursive by default and `-r` is `--replace`, so every hit
printed with the matched text substituted — real paths came back as `plans/2026-08-25-n.md`. This is
the failure mode the sibling "Reading a command's result" rule is about, one level worse: exit code
0, seventeen hits, output that reads like a normal grep result. It was caught only because the
mangled filename looked wrong; the same slip during a reference sweep that returned _zero_ hits
would have read as "nothing to fix" and left dangling references behind. Placed as a clause on the
existing `rg`-over-`grep -r` sentence rather than a new rule, because that sentence is what invites
the flag to be carried across — criterion 2, a variant extends its rule. Considered and rejected: a
`session-bash-audit` PATTERNS row instead. That skill can measure the rate, but the fix here is one
clause at the exact point of confusion, and a single occurrence is not yet evidence of a rate worth
a row ("rows with no stated cost teach nothing"). Worth adding there if it recurs.

### The `rg -r` clause rewritten as a translation, 2026-09-05

It recurred, the row was added, and the row's first full read says the clause above was addressing
the wrong shape. Seven days, 13,754 Bash calls: **32 real defective invocations across 21 sessions
and 4 repos**, 1.2% of `rg` calls — `-rn` × 27, `-ril` × 3, `-rln` × 1, `-rl` × 1, and **not one
bare `-r`**, which is the form the clause used as its worked example.

[PITFALL: **"no bare `-r`" was first read here as proving the slip is a keystroke rather than a
belief. That inference is wrong**, and it is worth recording because it was written into a plan and
committed before it was caught. A `grep` user rarely wants recursion _alone_, so a believer bundles
too — the absence of the bare form is what the belief hypothesis predicts, not evidence against it.
The check that actually settles it is what `grep` is typed as in the same corpus: `grep -rn`
118×/week, `grep -rln` 12×, `grep -rlF` 11×. Every defective `rg` bundle is a `grep` bundle in daily
use, so this is one flag string carried over whole — a translation error, and translations are
something wording can carry.]

So the clause became **one edit — delete the `r`, keep every other letter** — with a table of the
six real forms and what each silently drops, and a detection signature. Three defects it fixes, each
identified rather than assumed: the worked example named a form that never occurs; it was a
prohibition where this page's own `gh run watch` finding says the strongest rule is the command that
replaces the habit; and it gave no way to recognise a mangled result, which is why all three
occurrences on record were caught by the accident of the searched string being absent from its own
output.

[PITFALL: **bare `rg -r <pat> <path>` produces output that confirms the wrong belief instead of
contradicting it**, which is probably why the habit is stable. `-r` takes `<pat>` as the
replacement, so `<path>` becomes the pattern and — no path argument being left — rg searches the
whole working directory. Probed 2026-09-05 in a directory holding the named file: fourteen hits
**from a different file entirely**, each with the search term written over the match. Recursive,
non-empty, containing the string searched for, exit 0. The corpus contains no instance of this form,
so the rewritten clause covers a shape nobody has yet been caught by; it is included precisely
because its output would be believed.]

[UNVERIFIED: whether this moves the rate, and it is the first wording change in this file with a
same-instrument baseline taken the same day (`2026-09-05-pipefail-live-rescored.json` — the
_rescored_ one, for the reason given under "The pipe half stopped being true" below). The argument
for trying wording at all, after the `head`/`tail` cluster spent four attempts proving it inert, is
that those four restated one prohibition at four triggers while this one changes what is typed in
the **success** case — a `grep`→`rg` translation happens ~150 times a week, so the rule is exercised
constantly rather than only at the moment of the slip. If the next count holds at ~32, that argument
is refuted and the `ask`-rule on the `rg -r` prefix is the fallback; the plan carries it.]

**First occurrence under the rewritten wording, 2026-09-12, and the detection signature is what
caught it.** A session in this repo — one that had spent the day editing this very rule — typed
`rg -rn 'compete for attention' <dir>` while checking how widely a corrected citation had spread.
The output came back with every match rewritten to `n` (`instructions n with inline narrative`),
which is the first row of the table above and the first item of the signature: your own flag letters
where the matched text should be. It was recognised immediately and re-run without the `r`; the
second run found a copy of the misattributed claim in a test docstring that the first had rendered
unreadable. One occurrence in 197 Bash calls. **So the wording did not prevent it and the signature
did catch it** — which is the split the clause was rewritten to produce, and one sample either way
is not the rate question the tag above still owns.

**Three more occurrences across 2026-09-12/13, and the count above is a floor rather than a rate.**
Two from a `repo-tasks` session reading a vendor clone, twenty minutes apart —
`rg -rn --files-with-matches 'UV_PYTHON' <dir>` and `rg -rn 'struct ToolPython' <dir>` — recorded in
`plans/2026-09-13-adherence-sample-a-session-that-skipped-the-scan.md`. One from a session in this
repo drafting the discipline-rule tables:
`rg -rn 'Rationalization' <superpowers clone> --files-with-matches`. So **four in two days**, from
three sessions, of which only two were editing this rule — the sampling artefact that first reading
suggested is not there, and the honest statement is that the wording prevented none of them.

**The variant that matters is the one where the signature has nothing to fire on.** Two of the four
carried `--files-with-matches`, which overrides the output mode, so the rewritten line never appears
and the call returns a **correct-looking file list**. The documented tell is "your own flag letters
where the matched text should be", and here there is no matched text on screen at all. Both were
caught by reading the command back rather than the output. The `struct ToolPython` one is the
signature working as designed — `pub(crate) n {` where a struct declaration should have been.

[PITFALL: **the adherence sample records all its occurrences as signature catches, and one of them
structurally cannot have been.** Its sentence is "both were caught by the exact detection signature
the rule documents", with a parenthetical example drawn from the second call only. The first carried
`--files-with-matches`. That is not a careless claim so much as the failure mode the row describes:
a correct-looking result is indistinguishable from a correct one, including to the session writing
up how it caught the error.]

[UNVERIFIED: whether the signature needs a row for the suppressed-output variant. `-l` /
`--files-with-matches` and `-c` both hide the rewritten line, so a bundled `-r` under either is
indistinguishable from the correct call. The existing signature lists "a `-l` that printed lines",
which is the opposite failure and would not fire. Against adding it: this rule's plan records nine
occurrences and not one prevention from any wording, so a longer signature is more of the lever that
already spent. For it: two of the four occurrences here are that variant, which is a higher share
than the wording question has evidence on either way. Decide on the next count.]

The six forms, kept here rather than in the rule because the rule's own plan records **nine
occurrences and not one prevention from any wording** — so the table is evidence that the claim is
checkable, not a device that raises adherence:

| you type    | you meant | `-r` eats | what you actually get                                      |
| ----------- | --------- | --------- | ---------------------------------------------------------- |
| `rg -rn`    | `rg -n`   | `n`       | matches rewritten to `n`, **and no line numbers**          |
| `rg -rl`    | `rg -l`   | `l`       | rewritten lines, **not** the file list you asked for       |
| `rg -rln`   | `rg -ln`  | `ln`      | same, and no line numbers either                           |
| `rg -ril`   | `rg -il`  | `il`      | **case-sensitive** search, and lines instead of files      |
| `rg -rlF`   | `rg -lF`  | `lF`      | regex, not fixed-string; lines, not files                  |
| `rg -r p f` | `rg p f`  | `p`       | **`f` becomes the pattern and the whole tree is searched** |

## About to touch anything in Google Drive

Added 2026-12-13, on the user's instruction: forbid Google Drive access, "read or write, without
express user permission. it should have list access [...] but not contents. the agent should always
ask for access where it believes useful info is, and when the user permits it or asks it, write or
update files there, and for deletion the warnings should be more vocal", and the model "shouldn't
try to write magical scripts to circumvent this". Drive is where the user keeps the important files
that are not plain text.

A discipline rule, so it takes a prohibition (criterion 4). It is an instruction, not a technical
barrier: an agent running as the user can still open a mirrored file. The client-root sentence
extends "Working in a repo under a client's root" to listing.

## Working on something that belongs to another repo

**Retitled from "Writing to a repo other than the session's" and tightened 2026-12-25, on the user's
instruction.** A session can now open other sessions in other repos and drive them, so the user
wants those rules in the `parallel-agents-taudelta` skill and outside changes gone from day-to-day
work. The exception stays for when the user wants it, so an agent no longer proposes it. The rule
also forbids running anything in another repo, and lets a session be started there without asking.
The user approved the wording on one condition, which the rule carries under "Starting a subagent or
another session": whoever starts a session closes it, while what the user opened stays. The research
and the counts are in agent-skills' plan for the change. The paragraphs below are the earlier rule's
evidence.

**Split out of one 655-word rule on 2026-09-12.** Writing to another repo and running a read-only
command there are different situations with different answers, and the prohibition was buried inside
a rule headed as being about running commands. The `git -C` evidence sits with the writing half
because what it decides is whether a mutating prompt is a stop.

The hard no-writing clause was added 2026-08-30, on the user's instruction: "we don't act on other
repos any more, unless we have some very complex work that needs back and forth ... if something
needs adjusing in another repo, make a plan." The rule had previously only discouraged _substantial_
work elsewhere, which left every small, obviously-correct edit looking like an exception — and the
session it was given in had just made exactly one: a `session-harvest` session, following that
skill's own "Self-update mechanics" section, edited `agent-skills`, ran its gate and committed
there, all as instructed. The skill was written before `plan-docs` grew `new --for <repo>`, when a
cross-repo commit really was the only way to deliver a fix instead of deferring it; the mechanism
now exists, so the reasoning that justified the commit no longer holds. That correction is itself
owed to `agent-skills` and was filed there rather than made — see
`plans.py archive --search "self-update crosses repos"` if it has since been absorbed and retired.

The clause is stated as absolute rather than proportionate because the failure is silent: a commit
in another repo's tree reads as routine in that repo's own `git log`, so the session that owns the
repo has no signal distinguishing it from its own work, and the natural next action is to push it.
Size is not what makes a cross-repo write dangerous, and "it was only two lines" is exactly the
framing under which one gets made.

**Softened 2026-11-25, on the user's instruction, to "only with explicit approval".** Merging the
Windows machine's global rules into these fragments surfaced the conflict: Windows had no such rule,
and that same day a session there had edited three other repos at the user's request, each change
approved before it was made. Asked which should hold on both platforms, the user chose "allow when
user approves". The silent-commit argument above still decides the default, so approval has to be
explicit and for that change, and the commit is reported by repo and SHA so the owning repo's next
session is not the first to find it.

The `git -C` clause was re-cut 2026-08-24: read-only `-C` verbs are rendered as allow rules by
`cli-allowlist`, and the mutating ones are meant to prompt — the earlier "expect a one-off prompt"
framing read as friction to minimize, and under auto mode the prompt never came at all (see the
cluster intro above). Those allow rules never matched anything: the `git -C * status:*` form they
were written in is read with a literal `*` by Claude Code, and no form of the rule is both safe and
warning-free. On 2026-09-26 they were withdrawn for Claude in favour of its Bash sandbox, which runs
cross-repo reads unprompted (`repo_dir_options` in `contributing/cli-allowlist.md`). Until the
sandbox is on, `git -C` reads prompt.

## Running a read-only command against a different repo

**Cut to `git -C` on 2026-12-25**, with "Working on something that belongs to another repo": nothing
is run in another repo any more, so the recipes for its `inv` and `pytest` went, and with them the
one chain shape "Composing a Bash call" allowed. What follows is why those recipes had their shape,
for the time the user asks for a change elsewhere.

Confirmed directly 2026-08-22/23: running plain `inv`/`pytest` after `cd`-ing into a secondary repo
silently exercised the primary repo's pinned dependency copy of a package under active development
in the secondary repo — direnv's shell hook fires on an interactive shell's prompt/precmd, not
inside a non-interactive `bash -c` invocation, so PATH stayed the primary project's direnv-activated
`.venv/bin`.

Confirmed again 2026-08-23, one layer deeper: even invoking `/path/to/other-repo/.venv/bin/inv` by
absolute path, without changing cwd, still silently ran the **primary** repo's own tasks — invoke
discovers `tasks.py`/`tasks/` by walking up from the current working directory, independent of which
venv's `inv` binary executes. The `pytest` fix (absolute-path binary is enough, because
site-packages resolution depends on the interpreter, not cwd) and the `inv` fix (an actual `cd` is
required) are not the same fix.

The rule's earlier form prescribed the opposite of what now stands: it discouraged directory-scoping
flags and prescribed "run `cd` as its own call, then the command, then `cd` back" — which cannot
work, because the harness resets cwd to the session's primary directory after every Bash call.
Observed twice 2026-08-23: a standalone `cd` into another directory returned "Shell cwd was reset",
and a chained `cd <repo> && .venv/bin/inv …` printed the same reset line after the command ran (i.e.
the chain worked precisely because the `cd` and the command shared one call). Whether the reset is
universal or specific to this harness version/configuration is unpinned; the current guidance holds
either way, which is why it no longer depends on cwd persistence.

Pinned the other way 2026-08-25 (Claude Code, Fable 5 session in `repo-tasks`): after one
`cd <scratch dir> && uvx dunamai …` call, the next three bare calls ran in the scratch dir — `uvx`
answered with the scratch repo's version, then `inv quality.precommit` failed with
`Can't find any collection named 'tasks'` and `rg plans/…` with "No such file or directory" — until
a `cd <session repo> && inv quality.precommit` moved it back. No "Shell cwd was reset" line appeared
on any of those calls — yet a later `cd power-user-linux-setup && PATH=… inv quality.precommit` in
the _same session_ ended with "Shell cwd was reset to …/repo-tasks". The Bash tool's own description
on that build reads "Working directory persists between calls." So both behaviors are real, not even
consistently per build, and the rule now says so instead of asserting either: the durable guidance
(scope by flag, or one `cd && …` chain) is unchanged, and the addition is "after such a chain, cwd
is unknown until re-established" plus the two error messages that reveal a stuck cwd — the failure
looked like a genuinely missing file for one call.

Scoping flags were validated live the same day, all against this repo from a `repo-tasks` session
with no `cd`: `git -C <path> status`/`log`/`add`/`commit` (full commit workflow),
`dprint fmt --config <path>`, `ruff check --config <path>`, `ruff format --config <path>`,
`basedpyright --project <path>` (exit 0), and `<venv>/bin/pytest <abs path>` over a 215-test suite.

Corrected 2026-08-24, a third layer: `cd <repo> && <repo>/.venv/bin/inv <task>` — the form this rule
previously called "the only working form" — still ran the wrong tools. Invoke's tasks are thin
wrappers around `c.run("pytest …")`, `c.run("ruff check .")`, `c.run("basedpyright")`; `c.run`
inherits the caller's environment, so every bare tool name resolved through the **primary** repo's
direnv-activated `.venv/bin`. The result was a phantom test failure that cost real time before the
mismatch was spotted: the target repo's task list running the session repo's `pytest`, its
dependencies, and its plugins. Prefixing PATH is the fix that reaches the subprocesses; pointing at
the `inv` binary never could, because the binary's location says nothing about what its children
resolve. Note this is the case the "Composing a Bash call" rule means by "unless the step genuinely
needs them" — the leading env assignment is load-bearing here, and the approval prompt is the price.

Not every repo has `inv` in its own venv (`scaffoldapy` did not, 2026-08-24), which is why the
`~/.local/bin` fallback clause survives the rewrite rather than being replaced by the PATH prefix.

The "bare `inv` may be either uv tool" clause: `repo-tasks` and standalone `invoke` both provide
`inv`/`invoke` console scripts, and whichever was `--force`-installed last owns the `~/.local/bin`
symlinks (`plans/2026-08-23-invoke-repo-tasks-tool-conflict.md`). The two `inv` failure modes
compose: cwd decides which `tasks.py` is found; the binary decides whether that `tasks.py` can
import `repo_tasks`. Both misses are silent, and `<repo>/.venv/bin/inv` addresses the second for
free.

## About to author content, config, or a workaround from scratch

Reuse-upstream, validated concretely: designing `.gitignore` ownership for a shared dev-tooling
package (`power-user-linux-setup`'s `repo-tasks`/`scaffoldapy`), a prior-art check before drafting a
Python `.gitignore` in-house found that PyCharm's own bundled `.ignore` plugin
(`JetBrains/idea-gitignore`) doesn't maintain its own list either — it generates from
`github/gitignore`, GitHub's officially-maintained template repo. A mainstream, widely-used tool had
already made the identical "don't roll your own" call.

Caught live designing `session-harvest`: an initial internal search (`skills find`/repo grep)
surfaced one loosely-related hit and looked conclusive enough to justify building from scratch — a
real web search then turned up a much closer match (`melodykoh/learning-loop-skill`) that
meaningfully changed the design. A single narrow tool's "nothing relevant" is a weak signal, not a
conclusion.

Tool-native over hand-rolled, the defining instance: choosing `uv python install --default` (which
creates an unversioned `python3` shim shadowing apt's `/usr/bin/python3` on `PATH`) over a
hand-rolled `python`-only symlink that would have preserved a "system `python3` never shadowed"
invariant byte-for-byte. The tool-managed option won after the shadowing risk was verified
theoretical — every `#!/usr/bin/env python3` script on the system was grepped, none needed
distro-specific bindings — citing rule of least surprise, and that the tool's own shim is understood
by `uv python uninstall`/`--reinstall`/upgrades while a raw `ln -sf` is one more thing to
hand-maintain.

### The verify-rather-than-reimplement clause

Admitted 2026-09-02, the last of the leanness pass's five parked additions, as a paragraph on this
rule rather than a heading. This rule already said to reuse maintained upstream work; what it never
said is what to do at the moment that work turns out to be **incomplete**, which is precisely where
the temptation to take the whole job in-house arrives, and where it looks justified.

The instance it is written from: the `skills` CLI announces a Claude Code symlink it does not
create. PULSE's `_ensure_agents_skills` covers that one gap, and the CLI keeps owning skill
installation. The alternative on the table was reimplementing installation here, which would have
been a permanent maintenance obligation taken on to fix a missing `ln -s`.

The asymmetry is what makes it worth a clause: **the gap is bounded and observable, the
reimplementation is unbounded and permanent.** Verifying costs one check and leaves upstream
responsible for everything it still does correctly; reimplementing means owning the behaviour
forever, including the parts that were never broken, and inheriting every upstream fix as a merge
rather than an upgrade. It also composes with the tool-native preference above — that rule says
prefer the built-in despite a documented trade-off, and this one says the same answer holds when the
built-in is not merely awkward but partly missing.

Admitted on one instance, like the backtick and one-`-m` clauses, and for the same structural reason
rather than a frequency one: the parent rule's own framing invites the wrong move. "Check whether an
actively-maintained external project already provides it" reads as a yes/no gate, so a partial yes
has no branch and falls through to "no".

## About to fetch a page or file to learn how something works (retired 2026-12-10)

**Retired 2026-12-10 into the `research-library` skill**, together with the delegation clause in
"Which sessions load this file" and the `package_health.py` command in "Installing a tool on this
machine". The user's standing aim: every skill works without a global instruction pushing it, so a
stranger who installs the skill gets the behaviour too. The last bullet below said a skill cannot
catch a request framed as "go research X". That was true of the description then, which triggered on
working _on_ the library. agent-skills rewrote it to lead with "a question that turns on how a
third-party library, tool or API actually behaves", and measured it in WSL with this file moved
aside and `RESEARCH_HOME`/`PLANS_HOME` unset:

- **Trigger:** "how does X behave" questions selected the skill 2 of 8 times before, and 8 of 8
  after. Across that suite, the library-lookup suite and the dependency-health suite, 26 of 26,
  precision 1.0.
- **Behaviour:** the whole research-library tier passed 11 of 12 runs. A new scenario asking how a
  real library reports a parse error cloned it into the library and answered with no web call, 2 of
  2.
- **This rule was getting in the way.** With it present, the "do we already have anything on X"
  scenario loaded the skill 0 of 3 times, because "Check `$RESEARCH_HOME/repos/` first" sent the
  agent to `rg` over the whole library (95 s on a real one, against 3.8 s for
  `library.py index
  --grep`). Without it, the skill loaded 2 of 2.
- **The delegation clause** now sits in the skill's own body, which a subagent that loads the skill
  reads.

The plan-conveyor command in "Writing to a repo other than the session's" went the same day: the
skill caught "this belongs to another repo, note it there" 6 of 6 times with no global file, and its
whole tier passed 13 of 13. The rule keeps its policy, which is about approval, and drops the
mechanism. The evidence that admitted the original rule follows unchanged.

Admitted 2026-09-07, on a measurement and a live failure in the same session.

**The measurement.** Counted over the 30 days to 2026-09-07 from the transcript store (`WebFetch` +
`WebSearch` tool-use blocks against calls that add a research-library entry):

| counter                         | 30 days |
| ------------------------------- | ------: |
| `WebSearch`                     |     619 |
| `WebFetch`                      |     426 |
| library entries **added**       |   **9** |
| library entries **read**        |     485 |
| sessions fetching from the web  |      89 |
| sessions adding a library entry |       6 |

**116 web calls per entry added**, and the shape of the failure is in the last two rows rather than
the first: 485 reads say the library _is_ used once something is in it, so nothing is wrong with the
store or with anyone's willingness to grep it. **The gap is entirely at acquisition** — a session
that needs material it does not have reaches for a page instead of a clone, and the next session
that needs the same material pays again. The heaviest fetcher in the window made 78 web calls and
touched the library zero times.

[PITFALL: **the first version of this measurement reported 456 adds and a healthy 2:1 ratio, which
would have killed the rule.** The marker matched any tool input naming a path under the library, so
every `rg` over an existing clone counted as an acquisition. The library holds ~50 entries, so 456
adds in a month was refuted by `ls` — the sanity check that a rate has to survive before it is
quoted. Separating "add" from "read" is what turned a non-finding into a 116:1 one, in the same
direction the corpus keeps finding: an instrument agreeing with the comfortable answer is the one to
re-read.]

**The live failure, in the session that wrote this rule.** Asked for deep research on cross-platform
`AGENTS.md` composition, it dispatched three subagents whose prompts said "find from PRIMARY
documentation", named specific doc pages, and told one of them to read registry JSON —
page-at-a-time retrieval, prescribed. `$RESEARCH_HOME` already held `python--cpython`,
`openai--codex`, `google-gemini--gemini-cli`, `cline--cline` and `anthropics--skills`: **five of the
sources those prompts sent agents to the web for were already cloned on the machine.** The user
stopped it mid-run — _"we need a clear rule to clone all these things instead of curling files… we
want grep locally, not reading the internet all the time for bits and pieces. your capabilities are
far better on full clones anyway"_ — and then, when the agents were already running, _"make sure you
take care of the agents you let loose, they need to do the same thing"_.

Two things that makes concrete, and both are in the rule:

- **The delegation clause is not a corollary, it is where the failure happened.** The subagents did
  exactly what they were told. `~/.agents/AGENTS.md` does not reach them ("Which sessions load this
  file"), so a research prompt that omits the clone instruction is a prompt _for_ fetching, and the
  fault is the prompt author's. That is why the clause is added to the paste-this list in that rule
  as well as stated here.
- **The `research-library` skill was not missing, and did not fire.** `skill-fitness usage`, same
  day: 14 auto-invocations across 1,188 transcripts, most recent that morning, zero explicit. Its
  description triggers on _working on the library_ ("adding to, or updating"), which is the moment
  after the decision has already gone the other way. A skill cannot catch a request framed as "go
  research X", which is why this is a rule in the always-loaded file rather than a wording fix to
  the skill. The skill-side half — whether its description should also claim the research-framed
  request — is filed for `agent-skills`, which owns it.

Not admitted as an extension of "About to author content, config, or a workaround from scratch",
though both are about research: that rule governs _whether_ to look, this one governs _how_, and the
measured failure is entirely in sessions that had already decided to look.

## Choosing a tool or library

Research depth, observed as a real pattern rather than a one-off: the user pushed for more depth
twice in one planning session on a monorepo-versioning tool choice, both times because a
search-summary-level survey wasn't considered sufficient to close out the decision.

The agent-audience exception's concrete instance: a data-modeling decision table trimmed from six
routine choices (Pydantic/dataclass/attrs/NamedTuple/TypedDict/msgspec) to two (Pydantic for
boundaries, frozen dataclass for everything else). "Best tool per concern" argued for more
specialized tools; "fewer options for an agent to mimic incorrectly" argued for fewer routine
defaults — the second won because the stated audience was agent-authored code specifically.

## About to ask the user something factual

Confirmed directly 2026-08-23: asked the user to pick a color tier for a newly-released Claude model
("Fable") in a statusline script, framing it as a stylistic choice. The user's reply — "look it up
online, come on" — was a real correction: Fable's actual capability tier (above Opus, per
Anthropic's own docs) was one search away, not something only the user could supply. Re-ran the
research, found the answer, applied it without another round-trip.

## Starting a subagent or another session

**Cut to a pointer 2026-12-25.** The user wants these rules in the skill, so the rule now loads
`parallel-agents-taudelta` first and keeps only what must hold without it: the call's defaults, and
closing the sessions one started. The limits and the conditions are in the skill. The reason a value
in the call is left out, that it beats the default even when copied from an old brief, is in the
skill's `references/rationale.md`. "Writing a prompt for a built-in subagent" went the same day into
the skill's list of limits to paste.

The user, 2026-12-22: "set claude's subagents to be sonnet on medium", after asking for "rules for
the harnesses to use cheap agents for simple but laborious tasks that would unnecessarily fill
context". The default itself is `claude_env` in `setup.toml` (and `claude/settings.json` in
win-configs). The rule exists because a value passed in the call beats that default.

Measured 2026-12-22 over 30 days of transcripts on the Windows machine, 619 subagents: of 101
general-purpose ones started by an Opus session, 100 named no model and so ran on Opus. In the
project that starts most of them, 66 of 189 calls over five days passed Sonnet at high effort,
because a skill there told them to.

Medium rather than high: Anthropic's effort page gives `medium` as Claude Sonnet 5.6's default and
starting point, says its levels are calibrated differently from 5.5's, and advises trying `high`
only where `medium` isn't enough (<https://platform.claude.com/docs/en/build-with-claude/effort>).
In that same project, on Sonnet 5.5, test runs errored equally often at both levels (31% of 2,085 at
medium, 32% of 3,353 at high). The tasks differed, so that is no proof they are equal, only no sign
that high helped. There was no 5.6 data yet.

The failure is an unneeded parameter copied from older text, so the form is a recipe for the call.

**Many cheap agents and a limit on expensive ones**, added 2026-12-23. The user: "we should modify
the global rule to allow as many haiku (or luna or other dirt cheap models) agents as necessary, to
encourage an orchestrating agent to use more of them if it can", with "a maximum number of expensive
agents per orchestrator, and one globally". Cheap ones got a condition and not a number, because
their cost is in reading and checking what they report. Four was already the limit for each session;
eight for the machine is a first guess. The conditions, the reasons and `sessions.py room`, which
counts what runs, are in `parallel-agents-taudelta`.

**Who closes a session, and when**, extended 2026-12-26. The user, the evening before: "i don't want
to close the sessions myself. i want whichever session orchestrator started it to make sure
somehow - by talking to its subordinate session i imagine - nothing is lost and close the
subordinate session after the latter delivered all its proceeds to the former, and cleanup ensues
somehow as well". The rule said to close a session "as soon as you have what you need from it",
which leaves out what the starter doesn't know it lacks. So the condition is now the handover, and
the cleanup is named. The report has to be sent, because the same night a session finished with its
report as its last reply, and the one that had started it did not learn of it. How it is done stays
in `parallel-agents-taudelta`.

## Writing conventions into a shareable skill or template

Piloting researched typing/lint/format tool choices on one real repo before writing them into a
skill surfaced real mistakes pure research couldn't have caught: a lint rule that was pure noise
against that repo's actual deliberate style, a rule that didn't fit the repo's shape at all, and two
config-file footguns that would have silently misconfigured every repo copying the config verbatim.
A skill built straight from research, with no pilot step, would have shipped all of these to every
consumer.

Extended 2026-12-23 with when to make a skill, and testing it afterwards. The user: "this goes for
anything in any repo, whenever a subject gets too difficult or specific and the model keeps tripping
itself, consider making a skill, but also test it against the model from time to time to make sure
we aren't spinning our wheels". Added to this rule rather than under a heading of its own, because
both halves are about when a skill has earned its place. It stays always-loaded because nothing else
prompts it: a session that keeps failing at something does not think of itself as writing a skill.

## Proposing an enforcement mechanism for agent behavior

Originating decision (2026-08-23): researched git-hook enforcement of the quality gate was rejected
in favor of skill-level guidance — the user: "i've always been against companies imposing git
precommit hooks for devs. i see no reason to treat a dev differently from an agent." Recorded in
`plans/2026-08-23-git-hooks-for-quality-gate.md`'s decision context; routed here by
`session-harvest` the same day as the leanness pass's third candidate admission, because the
principle is broader than that one plan and outlives its retirement.

**Measured 2026-09-02, and the principle held.** The rejection came with a revisit trigger: if the
docs-commit CI shape recurred at a real rate once the `~/.agents/AGENTS.md` "About to commit" rule
had been live a while, the hook design would be reopened. The rule deployed 2026-08-25; the sweep
eight days later across all three repos, reading every failed log rather than counting runs, found
**zero dprint reflow failures** — against 11 in the single day before the skill-level fix and 4 in
the ~30 hours after it. So teaching the rule is not merely the preferred lever here, it is the one
observed to work, and that is now the strongest support this principle has.

Two things the sweep would have concluded wrongly if read carelessly, both worth carrying:

- **Count instances, not runs.** Six `repo-tasks` failures looked like a worse post-rule rate than
  the pre-rule one. They were one instance retried across a single evening — one plan file, one
  cross-repo relative link — and the naive count would have reopened a closed question on an
  artifact of retry behaviour.
- **A failure in the same family is not the same shape.** That instance was a docs commit pushed
  ungated, so it belongs to the broader problem, but it failed on `docs.link-check` rather than on a
  formatter, and the researched hook's fast subset runs no link check. The one post-rule instance is
  therefore not evidence for the mechanism that was rejected — a distinction only visible by reading
  the log.

## When a tool, skill, MCP server or instruction fails

The user, 2026-12-31, on a rule written into one repo's instructions: "add it in the user
instructions so it applies to every repo". Without it a session works around a failing tool and goes
on, and the next one meets the same failure.

Form (criterion 4): the failure is an omission, so the rule names what the report must hold: whether
it needs fixing, and an owner while it stays open.

## Deciding where a tool or skill keeps its config, state, data or cache

The layout was decided for skills on 2026-11-08: one location on every OS, because backup and
restore is one procedure across machines only when every skill's config and state sit in the same
place on all of them. It is written once, in `agent-skills`' `skill-authoring-taudelta` ("Where a
skill may put things"), and nowhere a session reads without loading that skill.

Confirmed 2026-12-12: `research-library`'s `roots.toml`, added a month after that decision,
defaulted to `%APPDATA%\research-library\` on Windows, and a consumer of the library copied the
Windows branch into its own task code. The user, on seeing it: "all of our configs should follow xdg
conventions, regardless of os, don't we have that in the global instructions?" The answer was no.
The global instructions named `~/.config/plan-conveyor/config.toml` in passing and stated no rule,
so a skill or script written without that skill loaded had nothing to go on. This rule is that
statement, kept to the four paths and the quote because the table and the resolution order are the
skill's to hold.

Scope, the same day: the first wording said "all of ours", and the user narrowed it on being asked
whether it covered the game's own saves (which `platformdirs` puts in `%LOCALAPPDATA%` on Windows):
"my game isn't a software tool, so let it not break conventions used by games ... the xdg rule is
for my own tooling/skills/mcps/programming related stuff, not for standard non-engineer end user
applications or games". The rule now says so in one sentence; a game or end-user app follows its
platform's conventions.

What changed in `agent-skills` on 2026-12-12: the library's config moved to
`~/.config/research-library/` with a `roots migrate` command that copies the old files and deletes
nothing, and `tests/unit/test_locations.py` now fails when a script names a platform directory
without being declared a legacy fallback, so the miss no longer depends on anyone having read
anything.

Form (criterion 4): a positive recipe, the four paths, since the failure is a wrong-shaped output (a
default path) and not a skipped discipline.

## Giving a tool an API key or another secret

The user, 2026-12-19, in another repo's session where a file under `~/.config` had been proposed:
"the api keys should live in the os store via keychain". Only that repo's docs held it, so every
other session would have proposed the file again.

**Who decided the mechanism, 2026-12-22.** Not the user: asked, they answered "this should go to the
orchestrating agent and the agent that is building the orchestration skill". Those two sessions
chose `keyring`, no fallback, and the clause for other vendors' programs. An opt-in fallback was
left out because it can be added later without breaking anyone.
`inv proxy.install
--keyring-fallback` predates this and stays what it is: an opt-in for one
password, not a pattern.

Measured the same day with a throwaway entry, deleted afterwards:

| **where**                             | **backend chosen**      | **result**                                  |
| ------------------------------------- | ----------------------- | ------------------------------------------- |
| **Windows 11, desktop session**       | `WinVaultKeyring`       | stored, read back, deleted                  |
| **WSL, no session bus**               | `fail.Keyring`          | `NoKeyringError` on read and on write       |
| **WSL, gnome-keyring never unlocked** | `SecretService.Keyring` | the **read** blocked until killed, no error |

[PITFALL: **the locked store is the case a try/except misses.** It is also the likelier one here,
because `inv setup` installs `gnome-keyring` in WSL and nothing unlocks it. The Secret Service
answers a read by waiting for an unlock prompt that no headless session can show. Hence the time
limit, and a subprocess, since a thread stuck in that call cannot be stopped.]

Both vendor settings were read in the vendors' own references: Codex, "Command to run when Codex
needs a bearer token. The command must print the token to stdout"; Claude Code, "run a shell script
that returns an API key". `~/.config/uv/uv.toml` is seeded on Linux only, because uv's documentation
gives `%APPDATA%\uv\uv.toml` for Windows.

[UNVERIFIED: **whether Windows Credential Manager answers in an SSH session.** It may refuse a
session that logged in with a key. `sshd` runs on the Windows machine, but no key was available to
log in with, and testing it was not worth changing the machine's SSH setup.]

Form (criterion 4): a positive recipe for a wrong-shaped output, the file or variable an agent
reaches for by habit. The one prohibition, `keyring get`, is there because its output is the leak.

**What the service and the name say, added 2027-01-02.** The rule printed
`keyring set <service> <name>` and said nothing about what goes in either place, and the second word
reads as a username in `keyring`'s own help. The user agreed the naming when another session asked:
"you can save the rule for using keyring". A positive recipe, since the failure is a wrong-shaped
output.

## Naming around a collision

The originating incident: "pulse-setup" was proposed to disambiguate a `~/.config/pulse` clash with
PulseAudio; the full canonical name "power-user-linux-setup" was the right answer — a short alias
that half-repeats the disambiguating word reads as awkward rather than clean.

## Reading a command's result

**Split out of one 674-word rule on 2026-09-12**, which carried four distinct triggers under a
heading naming only the first. The evidence moved with its rule and nothing was dropped; the pipe
subsection stays here because it is about reading a result.

`basedpyright` hard-errors (exit 3) on a config error while still printing a clean
`"0 errors, N warnings, 0 notes"` summary line — a real regression across three repos went unnoticed
for a stretch of a session because every check was read via `... | tail -N`, and `tail`/`grep` in a
pipeline return their own exit code, not the upstream command's.

Rewritten 2026-08-25 to drop its own `command; echo $?` / redirect-and-check advice: the Bash tool
reports a non-zero exit itself, so the advice produced a chain on every gate run for information
already in the tool result (see "Composing a Bash call" above for the measurement). The rule's point
— a pipe masks the exit code — survives; the prescribed remedy is now "don't pipe", not "add
`echo $?`".

### The pipe half stopped being true, 2026-09-05

**The rule's premise was removed rather than restated.** Every version of this section since it was
written gave the same reason not to pipe — `tail`/`grep` return their own exit code, so `$?` after a
pipeline never reflects an upstream failure. `[packages.claude-code]` now carries a `zshenv` snippet
setting `PIPE_FAIL` in the agent's shell, so that sentence is false on this machine and the section
says so explicitly, because a stale rule an agent half-remembers is worse than no rule.

Why a shell option and not a fifth wording. The `head`/`tail` rule had been reworded four times
since 2026-08-24 and each version was measured afterwards; the newest, `bba2ed9` on 2026-09-04, had
four sessions after it at 50%, 6%, 15% and 25% — inside the spread sessions already showed before
it. Over the seven days to 2026-09-05, across 60 main sessions and 14,611 Bash calls, 2,109 calls
ended in `| tail` and **812 of the 1,396 `inv quality.*` runs were piped**, 58% machine-wide and 41%
in this repo's own sessions. Every one of those returned `tail`'s status. The adherence watch's
standing `[DECISION: adherence, not wording]` is what this implements: the mechanism replaces the
sentence instead of shouting it.

It passes "Proposing an enforcement mechanism for agent behavior", which is the rule that would
otherwise refuse it. Nothing fires behind the agent's back: no command is rewritten, corrected or
blocked, and the agent is told the option is on and how to check it. The shell reports what
happened, which is what `shellcheck` and every shell style guide already ask of a script — the
developers' own scripts get the same treatment.

Delivery, read from the live harness 2026-09-05 rather than assumed. Each Bash call is
`/usr/bin/zsh -c 'source ~/.claude/shell-snapshots/<snapshot>.sh … && setopt NO_EXTENDED_GLOB … &&
eval '<cmd>''`
— no `-f`, `norcs` unset — and `~/.zshenv` is the one rc file zsh reads for a non-interactive shell,
so it runs first on every call. The snapshot that follows appends one `setopt <name>` per option
captured from the interactive shell and unsets nothing, so the option survives it. `CLAUDECODE=1` is
exported into every call, which is what the guard keys on, and the guard is why cron, IDE task
runners and every other `zsh -c` on the machine keep default statuses. It is written
`if [ … ]; then … fi` rather than `[ … ] && setopt` so `~/.zshenv` does not end on a non-zero status
in every non-agent shell.

Verified live in the deploying session, no restart needed, which is itself the point — `.zshenv` is
re-read per call, so the change took effect in a session whose snapshot predated it:

| probe                                   | before | after                   |
| --------------------------------------- | ------ | ----------------------- |
| `setopt \| rg pipefail`                 | unset  | `pipefail`              |
| `(exit 3) \| tail -1`                   | 0      | 3                       |
| `pytest <no such test> 2>&1 \| tail -2` | 0      | 4                       |
| `git log --oneline \| head -1`          | 0      | 141 (SIGPIPE)           |
| `rg -n "" setup.toml \| head -1`        | 0      | 1 (truncated)           |
| `rg <no match> \| tail -1`              | 0      | 1 (rg's own "no match") |
| `ls \| tail -1`                         | 0      | 0 (nothing truncated)   |

The bottom four are the cost, and they are why the rewrite is a fact rather than a prohibition: a
`| head` now exits non-zero **exactly when it cut something off**, which is the data-loss event the
rule has been describing in prose since it was written. A session that reads 141 as a broken command
and retries is the failure this evidence page exists to prevent, so the replacement text names the
codes and what each means.

**The 120 clause went stale on 2026-09-08, for the family an agent session runs most.** Every entry
point under `agent-skills`' `skills/*/scripts/` now installs
`signal.signal(signal.SIGPIPE, signal.SIG_DFL)` in its `__main__` guard — 10 of 10 confirmed in the
installed tree on 2026-09-11 — so a cut `plans.py`, `harvest.py`, `audit.py` or `library.py` dies on
the signal and returns **141**, not 120. Measured on `audit.py --days 30 --samples 40`, whose output
exceeds the 64 KB pipe buffer:

| run                        | exit    | stderr                                                         |
| -------------------------- | ------- | -------------------------------------------------------------- |
| guard bypassed (as before) | **120** | `Exception ignored while flushing sys.stdout: BrokenPipeError` |
| with the guard (now)       | **141** | clean                                                          |

[PITFALL: **120 could not simply be swapped for 141, which is why the clause names four codes rather
than three.** 120 is still what any _other_ Python program does when cut — which is most Python on
this machine, `inv` included. Two of the nine real truncation events in the 30 days to 2026-09-08
were `inv quality.precommit 2>&1 | head -20` at exit 120. So the honest edit adds the guarded case
rather than replacing the general one, and the clause now says outright that the number is not the
thing to read: four codes, one meaning.]

The measurement worth keeping alongside it, since it is what the whole passage is about: over those
same 30 days, **9,224 Bash calls were tagged `head`/`tail` and 9 of them actually cut output** —
0.10%. The cost of the habit is the re-run and the masked exit code, not lost bytes. Recorded in
`agent-skills`' `skills/session-bash-audit/references/research.md`.

**The rate did not move, first sample 2026-09-05.** A 233-call session running entirely after the
deploy scored `head/tail` at 28%, a point _above_ the post-deploy baseline, and missed on `chain`,
`sed-n` and `git-mutating-in-chain` too. `PIPE_FAIL` changed what a pipe reports and changed nothing
about how often one is typed — the outcome this change predicted, since truthfulness was the goal
and a rate move would have been a bonus. It is also the fourth independent confirmation that wording
is not the lever for this cluster. The sample is session 18 of
`plans/2026-08-23-global-agents-md-adherence-watch.md`, which owns the habit question; one session
is a sample rather than a verdict, and a week of them is still worth reporting.

[PITFALL: **compare against
`~/.local/state/session-bash-audit/2026-09-05-pipefail-live-rescored.json`, never the
`…-pipefail-live.json` originally named here.** That baseline was written by a superseded
instrument: it was saved at 02:14 and the re-install carrying `0165577` ("a pipe inside quotes is
not a pipe") did not land until 18:44 the same day — so it predates the commit that changes what
counts as a pipe, which is the whole subject of this measurement. Re-scoring the same window under
current code moved `exit-masked` down (2,383 → 2,323) and left `head/tail` flat (3,765 → 3,767)
while the call count rose by 577, which is the quote fix removing false positives. A `--compare`
straddling that commit credits the instrument's own change to `PIPE_FAIL`, in the direction that
flatters it. Both baselines are kept; the general problem is `agent-skills`'
`plans/2026-09-05-quiet-gate-changes-what-the-instruments-see.md`.]

[PITFALL: **`--save-baseline` with no path silently overwrote the baseline it was meant to be
compared against.** The default filename is a **UTC** date, and this machine runs at `+03:00`, so a
run at 02:13 local on 2026-09-05 wrote `2026-09-04.json` — the name the pre-`bba2ed9` baseline
already had, saved at 14:09 the previous afternoon. No prompt, no backup, and the report scrolls
past `baseline written to …` at the end of several hundred lines. It was reconstructed from the
transcripts with `--days 4.5 --until 2026-09-04T14:27:46+03:00` (the deploy commit's own timestamp)
and is labelled as a reconstruction in its own `note`, because `--days` counts back from _now_
rather than from `--until`, so the window approximates the original rather than reproducing it. The
loss was survivable only because the question that baseline existed to answer had already been
answered and written down above. Filed against the skill as
`agent-skills/2026-09-05-save-baseline-overwrites-silently.md`; until it is fixed, pass an explicit
path to `--save-baseline`.]

## Probing whether a dependency is absent

Extended 2026-08-30 with the absence-probe case, the same "convenient surface signal is not the
signal" shape the section already carries. A `repo-tasks` session asked whether an ini key belonging
to an uninstalled pytest plugin was harmless, and probed with
`uv run --no-project --with pytest==9.1.1 pytest` from a shell with the repo's venv active. It
reported `plugins: anyio-4.14.2, socket-0.8.1, cov-7.1.0` and passed — the hoped-for answer, and
wrong: `--with` builds an ephemeral overlay **on top of** the active environment, so `sys.prefix`
was the repo's own `.venv` and the probe measured a machine that had the package all along. The
isolating form (`env -u VIRTUAL_ENV -u PYTHONPATH uv run --no-project --python 3.11 --with …`) gave
the opposite conclusion immediately — a hard error, exit 4. Two properties make it silent rather
than merely wrong: the contaminated run passes, and AnyIO ships a `pytest11` entry point, so mere
presence on the path registers it with nothing in the project naming it. The wrong answer had
already been written into a plan before the user questioned the stated cause.

## Backgrounding a command

Measured 2026-08-26, the backgrounding half: `nohup script.sh & disown` and `setsid script.sh &`
both returned non-zero while the script's first statement, a file write, never happened — yet a
plain `cmd &` plus `sleep` in the same call did run. Date moved here 2026-08-30; the rule keeps the
two forms and the reason intermittence is what makes it dangerous.

## Waiting for something to finish

Extended 2026-08-28 (`repo-tasks`) with the non-terminating-wait half, from a live incident rather
than a hypothetical. A session ended four turns by backgrounding
`until [ "$(gh run list --repo … --commit <sha> --limit 1 --json status --jq '.[0].status')" = "completed" ]; do sleep 20; done`
to wait on CI. `gh run list --commit` matches only the full 40-char SHA and returns `[]` — exit 0,
no diagnostic — for the 7-char abbreviation every one of them passed, so `.[0].status` was `null` on
every iteration. Reproduced both directions on gh 2.97.0 while writing this: the abbreviation
returns `[]`, the full SHA returns the run (`--branch main` also returns it, which is what made the
empty result obviously wrong rather than plausibly "no run yet").

Found 2026-08-28 by a `/session-harvest` process sweep: all four still alive, ~36 hours in, each
with a `sleep` child seconds old, having issued on the order of 26,000 API calls between them. Two
things make this worth a rule rather than a footnote about one CLI flag:

- **The failure is unfalsifiable from inside.** A loop testing a condition that cannot be true has
  no error path; it produces silence, and silence is what "still waiting" looks like. Contrast the
  backgrounding failure above, which at least yields _wrong_ state to read.
- **It made the session lie.** The turn closed with "CI is running; I'll report when it lands." That
  was already false when written — nothing would ever land. The user's actual answer (CI green on
  `863ede6`) was available immediately from `--branch`, and went unreported for a day and a half.

The rule as written asks for two cheap things — bound the wait, and run the inner command once
before wrapping it — because either alone would have caught this. Deliberately not a rule about
`gh`: the shape is any poll whose predicate reads a filtered/parsed value that can come back empty.

It names `gh run watch --exit-status` because the strongest form of a rule is the command that
replaces the bad habit, not a warning about it (per the skill-authoring finding above: strengthen
language rather than lengthen explanation). Verified 2026-08-28 against a finished run — returns
immediately with `Run CI (33169261418) has already completed with 'success'` — so it degrades
correctly in the case a hand-rolled `until` handles worst, the work already being done. Its help
text was already sitting in this repo's own `cli-allowlist/help-cache/gh.json`,
`gh run watch && notify-send` example included: the tool that would have prevented the incident was
cached on disk the whole time and never consulted, which is why "About to author content, config, or
a workaround from scratch" applies to a poll loop too.

Swept the three repos for the pattern in committed code at the same time: none. `repo_tasks/ci.py`
uses `gh run list --branch`, the correct filter, and no `until`/`while true` loop exists anywhere
outside these two documentation quotes. The bug lived only in ad-hoc session shells — which is
exactly why it belongs in an always-loaded instruction rather than a lint or a test.

## Generalizing from a sample to a set

Confirmed live 2026-08-23 — nine modified `cli-allowlist` files were reported as "timestamp-only
churn" after reading one of them (`vim.json`) in full; five carried real upstream version bumps
(`dprint` 0.54.0 → 0.56.1, `twine` 6.2.0 → 7.0.0, and three more), and `--stat` had already shown 27
changed lines against `vim.json`'s 6. Harmless that time only because the conclusion was "leave it
alone" — the identical reasoning behind a discard would have thrown away real data.

Extended 2026-08-24 (`repo-tasks`): the same failure with a self-inflicted sample. A
`rg ... | head -20` run to find every reference to a directory being moved was treated as the
complete list; a file it cut off kept a stale path and failed a test one step later. Repeated in the
same session — the truncation, not the reading, was the constant.

Merged 2026-08-30, first round of the leanness pass. The clause had restated the mechanical rule and
named the same substitute command (`rg -c`, `wc -l`) as "Viewing, searching, or editing files",
which owns it. What is distinctive here is the _inference_ — that your own truncated output is a
sample and stops being evidence about the set — and that is what the clause now says, pointing at
the other rule for the mechanics. The two halves had been drifting toward being one rule written
twice, in two clusters, which is the case criterion 2 exists to catch.

### The constructed-probe clause

Admitted 2026-09-02 from the leanness pass's parked list, as a paragraph on this rule rather than a
heading. The rule already covered a sample you created yourself by truncating your own output; the
new half is that a **probe input** is the same thing, and that a green result is the failure mode
rather than an error.

The instance, measured 2026-08-29 in `ingesta`: a `Decimal` round-trip through SQLAlchemy's SQLite
dialect passed on ten significant digits and silently lost the value on nineteen
(`1234567890123456789.000000001` came back `…768.0000000000`, no warning). The first probe used ten
digits, so it read as "`Numeric` is fine" — a conclusion one step from being written into a shared
skill doc where nobody re-derives it.

What makes it worth stating rather than obvious: the probe's author chooses the input, and the
convenient input is short. Every other sampling failure in these rules is about a sample you were
handed; this is the one where the sample is constructed by the person asking the question, which is
also what makes a pass feel like an answer. No topic-owning skill covers how to choose a probe
input.

## Verifying behavior in a repo with test coverage

Confirmed 2026-08-24 (`repo-tasks`): three commits were checked out in a worktree and their tests
run, to verify each stood alone. Every run tested the _working tree_ instead — the venv's editable
install resolves the package there, not to the checkout — producing one false pass and one false
fail before the contradiction was noticed. `PYTHONPATH=<worktree>/src` fixed it. A passing suite had
felt like proof; it was proof about the wrong code.

The fake-`HOME` clause, added 2026-08-24, on two independent instances found in one session.
`scaffoldapy`'s e2e tier renders a repo into `tmp_path` and runs the generated `inv configure` for
real; every run had left a `~/.local/share/direnv/allow/*` entry and a `~/.cache/claude-code/*` file
pointing at a since-deleted `pytest-of-*` directory — 292 of each on the machine, never noticed
because nothing failed. `repo-tasks`' `tests/unit/test_agents.py` — a _unit_ test, "nothing outside
tmp_path" by that tier's own contract — had left ~366 more, because `agents.py` derives its cache
dir from `Path.home()`. The first fix attempt patched `os.environ` only and both leaks survived:
copier executes `_tasks` with `subprocess.run(..., env=dict(local.env))`, plumbum's import-time copy
of the environment. Extends this section rather than opening a new one (criterion 2): the trigger is
still "verifying via the test suite", and what is being sharpened is what the suite's sandbox does
and does not cover.

## Parsing a command's output, or formatting a date or decimal, in a script

Confirmed concretely 2026-08-23, twice in one script (`~/.claude/statusline-command.sh`):
`date -d ... '+%a'` returned `"Ma"` (Marți, Tuesday) instead of `"Tue"`, and
`awk '{printf "%.2f", c}'` rendered `1,23` instead of `1.23` — `LC_TIME`/`LC_NUMERIC` default to
`ro_RO.UTF-8` while `LANG`/`LC_MESSAGES` stay `en_US.UTF-8`. Both were caught only by piping real
output through `xxd`/`cat -A` and reading the literal bytes; a rendered terminal glyph or a quick
"does this look like a number" glance would have caught neither.

Rewritten 2026-08-30 to lead with the imperative and drop the machine fact, because the machine fact
stopped being true: `inv system.set-locale` now pins `LC_TIME=en_DK.UTF-8` and `LC_NUMERIC=C.UTF-8`
(the measured comparison behind those values is in `docs/locale.md`), so a rule opening "this
machine's `LC_TIME` defaults to `ro_RO`" asserted something false into every session. The
instruction was always the portable half — forcing the C locale for output a script parses is
correct wherever it runs, and merely unnecessary on a single-locale machine — so what changed is
which half leads. The two concrete tells stay in the rule (`Mi` for `Wed`, `1,23` for `1.23`)
because they are what makes the hazard recognisable; the incident that produced them stays here.

It also means the rule needs no dependency label, which is what closed the last open question about
it: it depends on nothing PULSE installs, and it is not a rule about this machine. It is ordinary
defensive scripting that this machine happened to teach.

**Colour joined it 2026-09-28**, as a second instance of the same hazard, and the heading was
widened from "Formatting a date or decimal in a shell script" so that it fires on the trigger that
actually occurs: running a tool and parsing what it prints, which the old name never matched. Three
repos hit it independently in one day. scaffoldapy's e2e fixture read `uv cache dir`, got the path
wrapped in `\e[36m…\e[39m`, which made it relative, and rendered every repo with a cold cache inside
it: 31,442 lint findings and a ten-minute hang (fixed there in `ba23071`). repo-tasks'
`deps.check-currency` lost exactly the entries that were behind, because a coloured clause broke its
line regex, and exited 0 (fixed in v0.6.0). invoke-stubs hit the second independently.

The source, read from Claude Code 2.1.284's own binary: a background session is launched with
`CLAUDE_CODE_SESSION_KIND: "bg"`, `CLAUDE_BG_BACKEND: "daemon"` and `FORCE_COLOR: "3"`. A foreground
session gets no `FORCE_COLOR` at all, which is why the filed plan's "into every Bash call" did not
hold in the session that wrote this, and why the rule names background sessions. Measured the same
day: `env FORCE_COLOR=3 uv cache dir | od -c` shows the escapes, while adding `NO_COLOR=1` or
`--color never` removes them. uv lets `NO_COLOR` win, but the supports-color logic in the same
binary ignores `NO_COLOR` whenever `FORCE_COLOR` is defined, which is why the rule offers the flag
or `env -u` and not `NO_COLOR`.

Not done: unsetting `FORCE_COLOR` for agent shells in `[packages.claude-code]`'s zshenv snippet. It
would fix every script on this machine at once, and none anywhere else. CI and containers never see
the snippet, so the instruction is the portable half either way, and it is also the cheaper one.

## Force-pushing, or asking what a remote actually has

Measured 2026-08-29: a lease built from a 40-character SHA that had been hand-extended from a short
form was refused as stale info. That is `--force-with-lease` working exactly as designed — the point
is that the value handed to it was the author's invention rather than anything git had produced, so
the refusal was luck about which invented SHA it was. Date moved here 2026-08-30; the rule keeps the
account, which is what makes "never one you derived" concrete.

The stale-remote-ref half is from the same day: a branch was folded into a history rewrite to
protect against an exposure that had not existed for weeks, because `origin/<branch>` had outlived a
branch deleted upstream and a plain `git fetch` never prunes. The rule said "confirmed the same
day", which dangled the moment the date above moved out of it — a relative date is only as good as
the absolute one next to it, and stripping provenance is exactly when that link breaks.

Reworded 2026-08-30, round 2 of the leanness pass, to lead with the principle instead of with the
flag. It had opened on `--force-with-lease` specifically, and "Unexplained git/file state in a
working tree" then had to reach across and say "same principle as a force-push lease SHA" to borrow
it — so the general rule existed only as one rule's incidental property plus another rule's
cross-reference, and neither heading is one a session looks under for "how do I name a commit". It
now opens "every ref you hand git is one you read, never one you derived", with the lease as its
first instance. No evidence changed; the 2026-08-29 measurement it rests on is unaffected.

## Unexplained git/file state in a working tree

The `git add -A` clause, added 2026-08-24 after doing exactly what it forbids. Working in
`power-user-linux-setup` while a parallel session edited `config/global-AGENTS.md` (this file's
source before the 2026-08-26 split into `config/agents-md/`) and `contributing/global-agents-md.md`
in the same tree, a `git add -A && git status --short && git
commit` chain swept both files into a
commit whose message was about invoke task naming and said nothing about them. The tree had been
clean at session start and the edits landed mid-session.

Two things this teaches beyond "be careful". First, the existing rule above covers _noticing_
unexplained state; it said nothing about how to stage, so the safe-reading habit and the unsafe
staging habit coexisted without friction. Second, the `git status --short` in that same chain looked
like a check but wasn't one — it ran after `git add -A`, so it faithfully reported a staged set that
already included the other session's work. A verification step positioned after the action it's
meant to guard is worse than none, because it produces output that reads like confirmation.

The recovery was cheap only because nothing had been pushed: `git reset --soft HEAD~1`, restore the
index, and commit the two groups separately. Had the commit been pushed first, splitting it would
have meant a force-push against a branch another session may have been building on.

The push clause, added the same day from the push-side version of that near miss: a `repo-tasks`
session pushed `main` after its own commits, and the push also carried `d18f3b0` — a parallel
session's "record where the naming audit's content went", committed but deliberately not yet pushed,
the first half of a two-commit plan retirement. The rule above had covered fetching before a commit
and staging by path; `git push` publishes every unpushed commit on the branch regardless of author,
so the same "is this mine?" question applies to `git log origin/<branch>..HEAD` right before it.
Harmless that time; a force-push to undo it would not have been.

Extended 2026-08-30 with the remedy the section had been missing and one near-loss. It already said
`git status --short` before committing is not protection; it never named what is. Committing by
pathspec (`git commit -m "…" -- <path>`) takes the named paths whatever else sits in the shared
index, so a parallel session's staged file can neither ride along nor be disturbed — established
after a store commit staged by explicit path still shipped a third file another session had staged
in the seconds between.

The sharper half is the undo. `git reset --soft HEAD~1`, used to unwind that contaminated commit,
removed a **different** commit: the other session had committed on top in the interval, so `HEAD~1`
resolved to this session's commit and the reset discarded theirs. Recovered from the reflog, nothing
lost, nothing pushed. There is no error because both readings are valid git, which is the same
silent-by-construction shape as the rest of this cluster — and the file already required a
force-push lease SHA to come from `git rev-parse` rather than the eye, so this is that principle one
step earlier and it was simply unstated.

Merged 2026-08-30, round 2 of the leanness pass. Two claims this section shared with its siblings,
both moved to a single home:

- **The pathspec remedy moved to "Committing multi-part work"**, and this section points at it. The
  two rules had split one subject down the middle — that section named the failure (`git commit`
  ships the index, so anything staged earlier rides along) without naming the remedy, while this one
  named the remedy but framed it purely as parallel-session defence. Committing by pathspec answers
  both, and a session reading only the commit-splitting rule had been learning "stage late" while
  never meeting the stronger protection. What stays here is what is genuinely specific: that the
  interloper is another live session, and that `git status --short` run before the commit is not a
  check.
- **The `git rev-parse` half of "undo by SHA" is now inherited rather than restated.** This section
  had ended on "same principle as a force-push lease SHA", which left the principle owned by a
  `--force-with-lease` fact that this rule had to claim kinship with. "Force-pushing" now opens by
  stating it as a principle — every ref you hand git is one you read, never one you derived — and
  this section cites it.

Considered and rejected in the same round: merging the "parallel sessions share one working tree"
fact, which this section and "Force-pushing" each state in about eight words as the premise for
different consequences. Replacing one with a pointer would cost a reader the premise at the point
they need it, to save less than a line. Checked at the same time and confirmed **not** a third site:
"Running a command against a different repo than the session's project" — its "a commit in someone
else's tree is silent by construction" is about repo ownership, not about the shared tree.

### The local-commit-is-not-private clause

Admitted 2026-09-02 from the leanness pass's parked list, as a paragraph on this rule. The section's
last paragraph already covered the outward direction — a commit in your ahead-count may be another
session's, so ask before your push publishes it. This is the inverse, and nothing stated it.

Confirmed 2026-08-29 in `agent-skills`: a session committed two skill edits and deliberately did not
push, because another session's commits sat under them and publishing was the user's call. Minutes
later the ahead-count was zero — the other session had pushed the branch and carried both commits
with it. Nothing signalled it, and an ahead-count falling to zero reads as "someone pushed, fine"
rather than as work published without the decision that was being waited on. Verified after a fresh
fetch with `git branch -r --contains <sha>`, not inferred from the count.

Two things earn it the space. It is **silent by construction** — there is no error, no prompt, and
the observable (a falling ahead-count) has an innocent reading that is usually correct. And it is
where the confidentiality rule is sharpest, since all of that rule's force comes from a push being
irreversible: a session that has decided something must not be published yet has, on this machine,
already published it if it committed to the shared branch.

The consequence the clause states is the useful half: "I will commit but not push, and ask first" is
a stated intention, not a mechanism. Work that must genuinely be withheld has to stay off the shared
branch, and if it cannot, the user is told before the commit that the commit is itself the
publishing decision.

## Regenerating a file from a canonical source

The ordering clause was added 2026-08-24, from `scaffoldapy` adopting `repo-tasks`' two-tier test
layout. `inv configs.pull` was run first, on the assumption that a config regeneration is inert and
the repo's structure could follow. It is not inert: the pulled `pytest.ini` names
`testpaths = tests/unit`, that directory did not exist yet, and pytest's documented fallback
("Searching recursively from the current directory instead") walked into `template/` — a second
`tests/` tree that repo maintains as copier template content. `template/tests/conftest.py` was then
imported as `conftest`, shadowing the real `tests/conftest.py`, and collection failed with
`ImportError: cannot import name 'BASE_ANSWERS' from 'conftest'`. Exit 2, not a warning.

Two things generalize past that repo. The fallback is documented as benign and usually is, so its
failure mode is invisible until a repo has something else for it to find — which is a property of
the consuming repo, not of the config being pulled, and therefore not something the canonical source
can guard. And the fix was purely ordering: adopting `tests/unit/` first, then pulling, then gating,
made the same pull clean. That is why the rule is stated as sequence rather than as a warning about
`testpaths` specifically.

The clause deliberately extends the existing section rather than opening one of its own, per
"Admitting a new rule" criterion 2 — the trigger (regenerating from a canonical source) is
identical, and only the "tested" half of the existing sentence is being sharpened.

### Pull versus generate, and the CI auto-commit prohibition

Added 2026-09-01, from the user's own statement of the rule while reviewing this repo's
`devcontainer.yml`: _"docs generation/regeneration must be a task, ideally invoke if possible, that
may produce changes only on the dev machine, before ci. this task must be run as part of the
precommit chain, ideally early to allow linters and formatters to do their work... we do NOT want
anything to autocommit on our feature, release, support, develop, main/master or any other
non-throwaway, non-source-code branch."_

**It reads as a reversal of the section it sits in and is not one.** The existing rule says
regeneration is "never auto-wired into routine `fix`/`check`/`precommit` runs"; this one says
generation belongs in precommit. They are compatible because the words cover two different
operations, which the section had not distinguished:

|                | pull                                          | generate                            |
| -------------- | --------------------------------------------- | ----------------------------------- |
| source         | outside the repo (`repo-tasks`' `pytest.ini`) | this repo's own code                |
| what can shift | an upstream bump nobody chose                 | nothing — same commit as its input  |
| so             | deliberate, standalone, reviewed              | early in the gate, output committed |

The existing rule's own evidence above is entirely a pull (`inv configs.pull` into `scaffoldapy`),
and its stated rationale — "routine work silently pulling in an upstream bump" — has no referent
when the generator's input is a constant three files away. Distinguishing them is what makes both
admissible; leaving the section undistinguished would have left two rules giving opposite advice
under one trigger, which the admission criteria call out as a measured driver of degraded adherence.

The CI half came from finding the concrete case. `devcontainer.yml` had a `docs` job running
`inv devcontainer.render-docs` followed by `stefanzweifel/git-auto-commit-action@v7` with
`file_pattern: docs/dev-container.md`; `actions/checkout@v4` with no `ref:` plus the job's own
`if: github.ref == 'refs/heads/master'` meant it committed and pushed to `master`. It had never run
— the workflow is `workflow_dispatch`-only and `gh run list --workflow devcontainer.yml` returned
`[]` — so this was caught before it ever fired. Deleted rather than converted, with the shared
"generate early in precommit" mechanism filed for `repo-tasks`, which owns `quality.precommit`.

Worth noting for anyone re-reading that workflow: the auto-commit targeted `master` precisely
because the file is **source**, not build output. The repo's other publish path
(`publish_on_push.yml`) builds the docs site and pushes it to the `gh-pages` branch, which is the
correct shape and is untouched by this rule.

## About to commit

Admitted 2026-08-25, from `plans/2026-08-23-git-hooks-for-quality-gate.md`'s measurement. A
2026-08-23 CI-failure sweep across `power-user-linux-setup`/`repo-tasks`/`scaffoldapy` found every
recurring failure was one shape: markdown-only commits (`plans/*.md`, skill files, the then-single
`config/global-AGENTS.md`) pushed without the gate, failing `dprint check` (exit 20) on line-wrap
reflows `dprint fmt` would have fixed — 11 red runs in one day. The first fix was skill-level:
`plan-docs` and `session-harvest` gained "run the gate before committing" (`c84cbe4`, 17:46Z that
day). Re-measured 2026-08-25 over every failed run since: 4 of 5 were the same shape again, all
`plans/*.md`, all in `plans:` commits — the skill instruction only reaches a session that loaded the
skill for that commit, and a status bump made as a side task of other work never does. That reach
limit is why the rule is here (tier 1 — fires on any turn, miss is silent until CI) and not only in
the skills.

The rule was chosen over a git hook deliberately: the user's standing position (recorded in that
plan) is that agents should know what to run rather than be corrected behind their back, same as
developers — see "Proposing an enforcement mechanism for agent behavior".

**Re-measured 2026-09-02 and the rule worked:** eight days of CI across the three repos, every
failed log read, zero occurrences of the shape. The hook design stays parked as research rather than
as a queued next step. The full sweep and the two ways of miscounting it are recorded under
"Proposing an enforcement mechanism for agent behavior".

## Writing the commit command

**Split out of "About to commit" on 2026-09-12.** Running the gate and writing the commit command
are separate moments, and the message half had grown to four times the gate half — three admitted
clauses, each from its own occurrence, stacked under a heading naming only the first moment.

### Converted to a recipe, 2026-09-12 — the first rule whose form was chosen by criterion 4

The criterion-4 audit classified this rule's failure as **wrong-shaped output**: the agent complies
and writes a message, and the message then lands truncated, or displaced out of the approval prompt
behind `-F`, a chain, or a series of `-m` flags. That is the row where a prohibition tests worse
than no guidance at all, and this rule was almost entirely prohibitions — keep three characters out,
don't use `-F`, don't chain, don't stack `-m` — accumulated one per correction across the three
clauses below.

The rule's own evidence had already recorded the predicted outcome twice, which is what made the
classification easy: a session _"had the rule in context, followed its letter, and produced the
outcome it forbids"_, and **_"satisfying a rule's stated test is not evidence of meeting its
purpose."_** A prohibition list is exactly a stated test.

It now opens with the command and names its parts in order — own call, one `-m`, one double-quoted
argument, pathspec last — with the reasons attached to the parts rather than standing as separate
bans. 310 → 228 words, and `git.md` 2,556 → 2,474.

[PITFALL: **a banned-character list cannot be completed, and the session that converted this rule
demonstrated it within the hour.** Writing a commit for the audit itself, it single-quoted the
message, which contained `today's` — `(eval):15: unmatched '`, nothing committed. Not a fourth
character to add: the rule already says single-quoting is not the escape and gives the 73% count.
What failed is that a reader scanning a list of forbidden characters is not reading the shape of the
argument, and the quote style is part of the shape. The recipe states it as a part; the prohibition
list mentioned it in passing as a rejected alternative.]

[UNVERIFIED: whether this moves `cut-message`, which stands at **6** in
`~/.local/state/session-bash-audit/2026-09-12.json` — a baseline taken the same day, before the
rewrite, with the same instrument. This is the first wording change in this file whose form was
picked by a stated failure kind rather than by judgement, so it is also the first test of whether
criterion 4 predicts better than judgement did. If the next count holds at 6, the four wordings that
preceded it are the honest comparison and criterion 4 buys nothing here.]

### The backtick clause

Admitted 2026-09-01, from one confirmed occurrence in this repo. A commit describing the `apt.py`
tolerance fix was written as an inline `git commit -m "…"` whose body quoted two commands in
backticks. Inside a double-quoted shell argument those are command substitution, so **the shell ran
them**: the terminal returned `E: Could not open lock file /var/lib/dpkg/lock-frontend` and
`dpkg: error: requested operation requires superuser privilege`, and the stored message carried two
empty strings where the quoted commands belonged. Nothing was installed or removed — the sandbox has
no passwordless root, which is the only reason this is a note rather than an incident. Fixed with
`git commit --amend -F <file>`.

One occurrence, which is normally below the bar. It is admitted anyway on the strength of three
things the frequency does not capture:

- **The trigger is structural, not rare.** These repos' commit messages routinely quote command
  names, task names and flags in backticks — the house style makes the hazard likely, and every
  message written in this session after the first one would have hit it.
- **The failure is silent in the direction that matters.** The substitution succeeded as far as the
  shell was concerned; git committed cleanly, and the damage was visible only by reading the stored
  message back with `git log --format=%B`. A message that quoted a _destructive_ command would have
  run it with the session's own privileges and still committed.
- **No existing rule reaches it.** "Composing a Bash call" governs how many commands go in a call,
  not how their arguments quote; nothing in either cluster mentions shell quoting at all.

Placed in "About to commit" rather than the Bash cluster, per criterion 2: the trigger is the moment
of committing, which is where the section already fires, and the `gh --body` case is named in one
clause rather than given a heading of its own. Deployed file: 598 → 607 lines, 38 rules unchanged.
Both numbers were already past the ≤200-line/≤15-rule reference points before this clause, so it
adds nine lines to a pre-existing question rather than raising a new one.

**Reversed the same day, on the user's correction.** The clause originally mandated
`git commit -F <file>` for any message containing a backtick. That fixed the quoting hazard and
introduced a worse one: `-m` is what puts the message into the approval prompt, and a path does not.
The user's words, on a session that had also chained the commit behind `git add` and a scan: _"i
don't like this chaining at all, it obscures the commit message, which is what i want to read when i
approve or not approve this... if there's a problem with quoting and backticks, prefer to simply not
use backticks and replace with something else that doesn't break bash/zsh."_

That is the better answer and the clause now says it: keep the message inline, and write it without
backticks or `$`, because a commit message is prose rather than Markdown and naming a command in
plain words costs nothing. `-F` survives only as the escape hatch for a message that genuinely must
carry a backtick.

The correction generalises past commits, so half of it went to the Bash cluster instead: a chain
hides whatever the user needs to read inside a compound command. That is a reviewability cost the
"Composing a Bash call" rule had never stated — it argued from exit codes, output blobs and parallel
tool-call blocks, all of which are about the agent's own accuracy rather than the human's ability to
approve. Worth noting that the rule was already in the file and already being followed for most of
that session; what failed was applying it to the one call shape where it mattered most.

### The one-`-m` clause

Admitted 2026-09-02, and it is the third correction to this same rule — which is the interesting
part of it. The rule had said "keep the message inline in `-m`", reasoning entirely from what the
approval prompt shows the user. A session in this repo read that as licensing a **chain** of `-m`
flags and shipped two commits written as four and six of them. Each `-m` becomes its own paragraph,
so the finished commits are correct and `git log` shows nothing wrong; what breaks is the thing the
rule exists to protect, because the prompt displays the _command_ and six quoted arguments run
together into one unbroken line. The user's words: _"make sure the commit message command is not a
series of -m, but the usual full text I can easily review before approving the commit, it's hard to
read a wall of text."_

Admitted on one occurrence, like the backtick clause and for the same structural reason rather than
a frequency one: the wording actively invited it. A rule whose stated remedy is `-m` and whose
stated enemy is `-F` and chaining gives a reader no reason to suspect that the number of `-m` flags
is also load-bearing. The fix is one `-m` carrying real newlines, which renders in the prompt
exactly as it will render in the log.

Worth recording that the failure was invisible from inside the rule. The session had the rule in
context, followed its letter, and produced the outcome it forbids — which is the same shape as the
adherence corpus's "authoring a rule is not evidence of following it", one step earlier:
**satisfying a rule's stated test is not evidence of meeting its purpose.** That is an argument for
stating the purpose, which this section already did, and for naming the shapes that defeat it, which
it now does three times over.

### The double quote, added 2026-09-11

The rule named backticks and `$` — the two characters that make the shell _run_ something — and
missed the one that _ends_ the argument. Three instances inside about four hours, 2026-09-09 and
2026-09-10, and they matter as a set because the outcome differs every time:

| what followed the stray `"`       | outcome                                                         |
| --------------------------------- | --------------------------------------------------------------- |
| a `/`, so zsh read it as a path   | commit **landed truncated** mid-sentence, then `exit 127`       |
| a `?`, so zsh globbed it          | **nothing committed**, `exit 1`, `no matches found`             |
| a `--` pathspec after the message | commit landed, pathspec became message text, **exit 0, silent** |

**The punctuation after the closing quote decides which one you get**, and that is not something an
author can reason about while writing prose. So the failure is not "the commit lands truncated" — it
is "the shell reinterprets the rest of your paragraph, and what it does next depends on characters
you were not thinking about".

[PITFALL: **the third instance was produced by knowing about the first two.** It was written while
filing the other two, by a session that had just spent two paragraphs on the hazard. The message was
single-quoted precisely to dodge the double quote, and then the pathspec form was appended from
muscle memory still carrying its own `"` — which opened a quoted span rather than closing one, so
`-- <path>` never became a pathspec. It produced **no diagnostic at all**, and was caught only
because that session checked `git log -1` on principle. Knowing the hazard does not prevent the
variant you are not watching for, which is why the rule's target is the quoting of the whole `-m`
argument including what follows it, not "characters inside the message".]

**Why not switch to single quotes**, which would make backticks, `$` and `"` all inert in one move:
counted over the 830 commit messages in this repo in the month to 2026-09-11, **73% contain an
apostrophe and 25% contain a double quote.** Single-quoting trades a failure that hits a quarter of
messages for one that hits three quarters, and an apostrophe is far harder to write around than a
quotation mark — so the double-quoted argument stays and the third character joins the ban.

The practical tell is shared by all three: **the error quotes your own prose back at you**
(`file name too long: <the rest of your paragraph>`), which reads like something wrong with a path
rather than a quoting problem. Since whether a commit happened differs per case, `git log -1` is the
first thing to run, not the retry.

**Two things this does not settle**, both deliberately left:

- Whether it should also be a `session-bash-audit` pattern. A `-m` argument carrying an unescaped
  quote of the wrong kind is mechanically detectable, and `agent-skills` already proposes exactly
  that for the `$` half — so the two belong in one pattern rather than two, and it is that repo's
  call, not this one's.
- Whether the same hazard reaches `gh pr create --body` and `gh issue comment`. Structurally it
  must, and the consequence is worse — those are published at the moment they are created, so a
  truncated one is visible before anyone notices. Not observed, so it is reasoning rather than
  evidence; the rule already names both bodies.

## Checking Linux-side behaviour from the Windows machine

**A stated permission, then measured.** The user, 2026-11-29, in an agent-skills session on the
Windows machine: "you may test anything you need linux-side by installing things with
power-user-linux-setup in wsl, cloning the repos in wsl under ~/projects and going wild there, we
can always tear it down and recreate with the scripts". And, on 2026-11-30, while it was in use:
"make sure to use the native fs, not the windows disk … the performance will be terrible otheriwse".

The first use, 2026-11-30, Ubuntu 24.04 under WSL2 on the Windows machine, all local:

- **What it was good for:** agent-skills' full suite ran in 25 s, against about 7.5 minutes on
  Windows, including the symlink and POSIX tests Windows skips. Four plan-conveyor fixes were
  verified end to end through the real CLI. A Claude Code probe there overturned a claim
  agent-skills had recorded from Windows: a user-wide skill copy shadows the project's, not the
  reverse.
- **The login-shell trap:** after `inv wsl.install` made zsh the login shell, a
  `wsl.exe -- bash -lc '… $r …'` clone loop received an empty `$r`. zsh had expanded it first, and
  the loop cloned `https://github.com/<owner>/.git` and hung. `wsl.exe -e` runs the command without
  an intermediate shell.
- **The node trap:** under `bash -lc`, nvm's node is not on PATH, because PULSE sets nvm up for zsh.
  `npx` then resolved to the Windows binary through WSL's PATH interop and ran in `C:\Windows`, and
  `inv agents.install-skills` failed with `Local path does not exist: C:\Windows\skills`. `zsh -lic`
  avoids both traps.
- **The limit:** a fresh distro holds none of the Linux machine's transcripts, stores or clones. The
  corpus measurements agent-skills filed, and setting that machine's plan-conveyor config, stayed
  with the Linux machine.

**Form (criterion 4):** a stated permission plus two traps of the agent-cannot-know kind, so a
positive recipe, the exact invocation, rather than a prohibition.

## Running Python code from a PowerShell command

Added 2026-12-22, after a file opened in the user's editor by itself: "can we not do that? or did i
have to look at it?" The user approved the rule's text the same day.

- **What happened:** a subagent ran `uv run python -c "…"` with `\"` inside the code. In PowerShell
  the backslash is an ordinary character, so the first `\"` ended the string. Further on, the code
  held `(plans/<a plan>.md)`, now outside any string, which PowerShell runs as a command. Windows
  opened the file by its type, in VS Code, three seconds after the call. PowerShell's own parser,
  given the same text, reports no error and lists the plan's path among the commands.
- **How often:** 45,752 PowerShell calls in personal projects over 14 days on that machine. 1,602
  held inline Python. 68 of those were in double quotes with a `\"` inside, and 43 of the 68 came
  back with a syntax or parser error (matched by the error's text). Most cost only a retry, but the
  rest of the text still runs.
- **Why the rule is wider than `\"`:** the safe forms (a single-quoted here-string, doubled quotes)
  each have their own trap, and a file has none.

**Form (criterion 4):** the agent cannot know that the leftover text runs, so the rule names the
thing to do instead, and gives the reason with it.

## Running a Python project's tools on the Windows machine

Measured 2026-11-25 and 26 on the Windows machine with headless Claude Code 2.1.332 sessions, after
the user asked for the Linux venv experience on Windows. What Claude Code's PowerShell tool offers,
read from its docs and its shipped binary: no profile (`-NoProfile` is hard-coded), no shell prefix
(`CLAUDE_CODE_SHELL_PREFIX` wraps the Bash tool only), and a `CLAUDE_ENV_FILE` that drops any value
holding `/` or `\`, so it cannot carry `PATH`.

- **A PreToolUse hook rewriting the command (`updatedInput`, matcher `PowerShell`) is applied**:
  `python` resolved to the project's venv. But permission rules are checked against the rewritten
  command, and the `PATH` assignment made `uv run invoke --version`, allowed by the user's
  `PowerShell(uv run invoke *)` rule, come back denied, even with allow rules added for the two
  assignments. Only a hook that approves everything itself would avoid that. Rejected.
- **`.ps1` shims first on the user PATH** never change the command text. In a session started with
  another repo's venv in its environment, `python` ran the project's own `.venv`; with no `.venv`,
  it fell back to the next interpreter that is not a venv's. From a fresh registry `PATH`, PULSE and
  repo-tasks each got their own `pytest` (9.2.0 and 9.1.1) and `inv`.

The command list (`python`, `pytest`, `inv`, `invoke`; not `pip`) is the user's: uv manages the
environment, and everything else is meant to run through inv tasks.

## Writing the commit command in PowerShell

The Windows counterpart of the rule above, added 2026-11-25 when the Windows machine's global rules
were merged into these fragments. The bash rule's whole quoting argument (backticks and `$`
substituted, a `"` ending the argument) is about bash and does not transfer: in a single-quoted
PowerShell here-string nothing is expanded, so a message can carry backticks as written.

Observed the same day, in a session on the Windows machine: `git commit -q -F - @'...'@` failed with
"error: pathspec '<the whole message>' did not match any file(s) known to git". `-F -` reads the
message from stdin, and the here-string, passed as an argument, was taken as a pathspec. The same
message passed as `-m @'...'@` committed. The column-0 rule for the closing `'@` is PowerShell's own
parse rule.

## Committing multi-part work

**`stage-hunks.py` named for two concerns in one file, 2026-12-30**, on the user's yes. Tried on
2026-12-29 on a throwaway repository: one of two hunks committed, the other left in the working
tree. The copy method stays for anything that has to pass the gate by itself, since the script never
changes the files the gate reads.

**The commit-message-body floor is deliberately unenforced, moved here 2026-09-12.** The rule states
the floor and stops; the argument for why nothing checks it was 90 words inside it. A `commit-msg`
hook is the first thing anybody reaches for and is refused for the same reason every other
behind-the-agent's-back mechanism is — see "Proposing an enforcement mechanism for agent behavior".
That call was re-measured 2026-09-02 and the CI shape it would have caught has stopped occurring.

The rule exists because two bare commits carrying only a `Co-Authored-By:` trailer passed unnoticed
in the session that prompted it, which is why the rule names the trailer explicitly rather than
saying "a body is required" and trusting the reader to notice `%b` was technically satisfied.

Reaffirmed 2026-08-23 in `scaffoldapy` ("we should use granular commits, that should be a general
rule") after a "want this split into three commits?" question — the second time the rule needed
restating, which is the signal it was being treated as a per-task preference rather than a standing
one. The conflation to avoid: needing permission to commit at all (the harness's own default) is
separate from how to split once committing is authorized.

The stage-right-before-committing clause was added 2026-08-25 from a `repo-tasks` session: two plan
files were `git rm`'d while the tree was being tidied, then the code change was staged by path and
committed — and the plan deletions landed in that commit, because `git rm` had already put them in
the index. Nothing was pushed, so it cost a `git reset --soft origin/main` and three re-staged
commits; the same slip after a push would have been a rewrite of public history or a permanently
mis-attributed deletion.

The same-file clause was added 2026-08-26 from a `repo-tasks` session that implemented two separable
features — a gate-step binary preflight and dev-group drift reporting — both of which landed in
`configs.py` and `test_configs.py`. Staging by path could not separate them, and the rule above
mandates the split while the environment's own note ("interactive flags are not supported") removes
`git add -p`/`-i`, the standard answer. The gap was doing real damage in the moment: the session
weighed abandoning the split and shipping one combined commit, on the grounds that reconstructing an
intermediate file state by hand was too much churn. The clause names the mechanism that makes it
cheap — copy the finished file aside, edit back to the first concern, gate, commit, restore — and
the reason the intermediate gate run is not optional: it ran green at 289 tests before the second
commit took it to 294, which is what proved the first commit stood on its own rather than merely
compiling. A rule that mandates an outcome the environment makes awkward, and is silent on how, is
the shape most likely to be abandoned under time pressure; this is the second clause on this rule
added for that same reason.

Extended 2026-08-30 to name `git mv`. The rule's examples were `git rm` and `git add`; a rename run
while editing rode into the next commit, which was about an unrelated plan — a second occurrence
under an explicit rule, having previously been classified as "arguably plain git literacy". The
wording observation that survives: `rm` and `add` both read as _staging_ verbs, whereas `git mv`
reads as an _edit_, so a reader checking "did I stage anything ahead of time?" does not think of it.

Gained the pathspec remedy 2026-08-30, round 2 of the leanness pass — see "Unexplained git/file
state in a working tree" for why it moved here. The section had described the index-ships-everything
failure in full and then offered only "stage late" against it, which is a discipline rather than a
mechanism; `git commit -m "…" -- <path>` is the mechanism, and it had been sitting in a sibling rule
under a heading a session splitting commits has no reason to consult.

### The never-tracked-file clause, added 2026-11-27

"Committing by pathspec removes the risk entirely" was true of what it was written against, another
session's staged files, and silent about a path git does not know yet. Four occurrences, recorded in
`plans/2026-09-02-agents-md-adherence-sample-corpus.md`: one cheap, three from a single hekate
session on 2026-11-25. Two of those were costly. A failed commit naming a new file let the docs
commit sent beside it land first. A `git add` that also named a path `git mv` had already removed
staged nothing, and the directory pathspec commit after it succeeded without the three new files,
two commits before anyone noticed.

So the clause names both shapes, since they look nothing alike: loud for a file named directly,
silent for one under a named directory. It also says a failed `git add` stops the commit, because
the costly case was a commit sent in the same response as the add it depended on. The `git status`
check after a file-creating commit is what caught the fourth occurrence. It is the only part that
works whatever went wrong earlier.

### Every commit has a body

Admitted 2026-09-02, from the now-retired `plans/2026-09-01-every-commit-carries-a-why.md`, after
the user named it directly: commits must say what and why, and for that they must always have a
description, so agents can walk through history and understand the past without checkouts.

**The gap was structural rather than newly discovered.** This section already opened on the premise
— git history is how future agents learn why a change happened — and then constrained only
_granularity_. The body of the message is the other half of that same claim and was stated nowhere,
so a session could split its commits impeccably and still leave a log explaining nothing. That is
why it extends this rule rather than getting a heading: a reader who meets granularity and body
under one principle generalises better than one holding two adjacent rules, and `git.md` stays at 8
rules.

Two arguments carry it, and only one of them travels:

- **Who reads it changed.** A commit body used to be a courtesy to a colleague who mostly remembered
  the change anyway. An agent arriving at a commit has no memory of it at all, so the log is not a
  supplement to its recollection but the whole of its access. True of any agent in any repo.
- **On this machine it cannot go and look instead.** Parallel sessions share one working tree, so
  checking out an old commit to understand it moves a tree somebody else is working in — which the
  same file forbids elsewhere. `git log` and `git show` are the only reads safe by construction,
  which makes the body the only channel rather than the convenient one. **Machine-specific**, and
  the reason the `scaffoldapy` question below is a real question rather than a formality.

The measured shape: the session that prompted it made 17 commits, 15 with real bodies and **2 with
only the `Co-Authored-By:` trailer** — both doc commits landing right after the code commit they
belonged to. The rationalisation is worth recording because it is specific and seductive: the
reasoning had just been written into the plan file in that very commit, so restating it felt like
duplication. It is not. `git log` does not show the file, and for a plan commit the body outlives
what it describes — `plan-docs` retires a plan by deleting it, so the file is deliberately temporary
while the message is permanent. That makes a bare-bodied plan commit the one case where "the file
says it" is backwards rather than merely weak.

**A second occurrence was filed independently the same day**, by a session in `agent-skills` with no
part in the first: five commits, four carrying multi-paragraph bodies and one — a six-line
`README.md` edit — carrying a subject line alone. The user rejected that tool call with _"commits
need a description"_, and the re-do was approved with a four-line body and nothing else changed, so
the absent body is the whole of what was refused.

Its tell is a different mechanism from the first occurrence's, and the more general of the two:
**the agent scaled the message to the size of the diff.** The four commits that got bodies were the
substantial ones — no rule was reasoned around, and the plan-file rationalisation above played no
part. That is the judgement this rule has to overrule rather than accommodate, because a small diff
is precisely where the reasoning is least recoverable afterwards: the diff itself explains even
less. It is also why the first guard below is worded as a floor rather than as an exemption — the
right answer to a six-line edit is a one-clause why, never no why.

Three guards, each covering a real failure direction:

- **A floor, not a ceremony.** A formatting fix's why is one clause. Demanding a paragraph teaches
  padding, which is worse than a bare subject because padding reads as reasoning.
- **A trailer is not a body.** `Co-Authored-By:` alone satisfies `%b`, so any check written against
  this rule — an audit, a `git log --format` sweep — has to strip trailers first. That is exactly
  how the two commits above passed unnoticed in the session that made them.
- **The plans store is the named exception.** A filed plan commits as `<repo>: <what it is>` with no
  body, because the filed plan is its own description and the commit is only its delivery. Named in
  the rule rather than left to be discovered as an inconsistency. `gh pr create --body` and
  `gh issue comment` get the full rule.

**Nothing enforces it**, per "Proposing an enforcement mechanism for agent behavior" — a
`commit-msg` hook is the first thing anybody reaches for and is refused on the standing principle.
What is new is that the principle now has a measurement under it; see that section.

The one question this repo did not settle is whether `scaffoldapy` should stamp the rule into the
`AGENTS.md` it generates. Filed there rather than decided here, because the premise transfers and
the shared-working-tree argument does not, so a verbatim copy would ship reasoning that is false in
a generated repo.

### What changed comes first, added 2026-11-25

The user's request at admission was "commits must say what and why". The rule as written named only
the why — what the change is for, what it beat, what it cost — so the _what_ was lost in the
wording, not in the behaviour. It surfaced when the user made commit and push unprompted
(`plans/2026-11-08-auto-mode-as-default-with-slim-rules.md`), which means nobody reads a message
before it lands, and restated the bar: walk the history "without having to check out files to
understand what happened".

Measured before rewording. Body presence is effectively solved: over the 90 days to 2026-11-25, **31
of 2,782 commits** across ten personal repos had no body once trailers were stripped, almost all
plan retirements and automated version bumps. A random sample of **15 code commits** across four
repos then read for content: every one carried the reasoning, and the gaps were two of a different
kind.

- **The noun was missing.** A body described a new option ("a deployment names the origin") without
  the setting's name, so the reader still needs the diff to know what to search for. Bodies that
  named the identifier (`BandShape`, `ensure_mirror`, `allowedUntypedLibraries`) passed the bar on
  their own.
- **Context cited by nickname.** "The leanness plan", "the shipping plan", "stage 1", "the pilot's
  criterion": each points at a plan, and plans are deleted on retirement. `plans.py archive --file`
  recovers one only from its filename.

Criterion 4 classifies this as **wrong-shaped output**: the message is written, and it is shaped
around the reasoning instead of the change. So the fix is a recipe stating the body's order, what
changed first, rather than a prohibition. It extends this section rather than taking a heading,
because the trigger is unchanged: writing a commit body.

[DECISION: **cite only files tracked in the repo — user correction, the same day.** The first
wording said to cite a plan "by its filename". The user pointed out that this is wrong for a repo
whose plans live in the plans store: _"if the plans are meant to stay in the central location, a
reference should not go there, since the whole point is to not make the plans transparent. my take
is only files in the repo should be referenced, nothing on the same machine, unless it's about an
investigation etc"_. A store-held plan's path in a commit publishes the existence of a plan the
routing keeps out of that repo, and every other machine-local path (a research clone, a scratchpad,
a transcript) resolves for nobody who reads the repo. The rule now draws the line at "tracked in
this repo", with an investigation's local evidence as the stated exception, named as local.]

### Trailers, added 2026-11-25

Four optional trailers — `Plan:`, `Rejected:`, `Verified:`, `Not-verified:` — chosen by the user
from the proposal in `plans/2026-11-25-commit-trailers-as-agent-memory.md`, which holds the research
and what was not adopted. The bodies on this machine already carry the reasoning; what agents lacked
was a way to find it without reading every body. Each trailer answers one query an agent actually
runs, and the paired read rule, "About to change code, or re-decide something, whose reason you
don't know", is what makes them pay off.

Criterion 4 classifies the missing information as an **omission**, which takes a structural slot in
what is already being produced: the trailer block is that slot. They extend this section rather than
taking a heading because the trigger is still writing the commit message. The read rule takes its
own heading because its trigger is different and fires while editing code, not while committing.

`git interpret-trailers --parse` was checked on a draft message to read all four beside
`Co-Authored-By:`, and the `%(trailers:key=…,valueonly)` query was checked on this repo's history.
The one-block constraint is git's, not ours: a blank line inside the block, or a trailer above the
body's last paragraph, and git reads none of them.

### The `Co-Authored-By:` trailer is stated outright, 2026-12-21

The rule only ever mentioned the trailer in passing (as what a body must not consist of, and as the
neighbour of the four above), and nothing said to write it. Measured over the seven days to
2026-12-21 across the six personal repos with commits: **1,012 commits, 745 with the trailer.** The
misses were a pattern, not noise. In `power-user-linux-setup` 124 of 173 carried it and **49 did not
— every one from 2026-12-20 and 2026-12-21**, the days the messages were written as here-strings
passed to `-m`, which bypass whatever a harness adds to a message it builds itself. Of the 745, 55
named no model (`Claude <noreply@anthropic.com>`: 8 here, 47 in a private repo), which says nothing
once a second model or harness commits to the same repo. `repo-tasks` showed 0 of 14, including
commits written by subagents.

Criterion 4 classes it as an **omission**, which takes a structural slot: the trailer block, now
with the trailer first and always, and the PowerShell example carrying it so the shape is in front
of the writer. No `commit-msg` hook and no harness `attribution` setting, for the reason in
"Proposing an enforcement mechanism for agent behavior" and because the point is that a harness
other than Claude Code writes its own model. **Not measured:** whether the explicit rule closes the
gap; re-run the count (`git log --since=7.days --format=%b`, trailers matched per commit) after a
week. Commits already made were not rewritten.

**The same measurement found a second, silent failure.** A trailer line wrapped onto a continuation
that is not indented ends git's trailer block, and git then parses none of the trailers in the
message: the commit that first carried this rule wrapped its Rejected: and Not-verified: lines, and
`git interpret-trailers --parse` printed nothing, Co-Authored-By: included. 3 of 174 commits in this
repo that week had that shape. So the rule now says every trailer is one unwrapped line and names
the one-command check. Nothing mechanical enforces it, for the reason above.

## About to change code, or re-decide something, whose reason you don't know

Admitted 2026-11-25 with the trailers above, chosen by the user. Trailers are written for this
moment, and without a trigger to read them they are a record nobody consults: the same gap the
structured-git-commits skills close with a prompt hook, which "Proposing an enforcement mechanism"
refuses here. So the read side is a rule the agent runs.

The failure it answers is re-deriving a settled decision, which
`plans/2026-08-28-auto-mode-contradicts-bash-rules.md` records across several sessions. The commands
are `git log` only, because a checkout moves a working tree a parallel session may be holding.
Unmeasured so far: the plan's pilot week is the first count of whether sessions run the query.

## Invoking a venv tool in the session's own project

**Relabelled `[needs claude-direnv-hook]` on 2026-11-25, when its mechanism was found not to work.**
The rule said `[packages.claude-code]`'s `~/.zshenv` line re-ran `direnv export` on every call. In a
throwaway WSL distro, eight headless sessions (clean and stale launches, each mechanism on and off)
showed that line setting `VIRTUAL_ENV` while `PATH`, overwritten by the shell snapshot sourced after
`~/.zshenv`, kept the launch shell's python. What had been doing the work was repo-tasks' per-repo
`CLAUDE_ENV_FILE` hook. Both were replaced by `[packages.claude-direnv-hook]`, a user-level
`SessionStart`/`CwdChanged` hook that was right in every case; the table is in docs/claude-code.md.

Moved twice on 2026-08-30, and it is now labelled `[needs direnv]` in `bash.md` — first out of
`portable.md` into the then-existing `this-setup.md`, then back into "Bash & tool use" when the
fragments were re-cut by subject. The reason for the first move stands and became the label: the
rule is not a portable convention that happens to mention this setup — its content is entirely "most
of this user's repos put `.venv/bin` on `PATH` via direnv", which is false on a machine without
direnv and meaningless on one without these repos. Doing it first, as a move with no rewording, was
deliberate: it tested whether a fragment boundary was worth enforcing before any rule's wording —
tuned for adherence, some of it after being measured as missed — was touched for it. What it
actually demonstrated was the opposite of a green light. A wholly-misplaced rule is the easy case,
the move cost nothing, and the round-trip it took two hours later is the evidence that filing rules
by dependency was the wrong scheme rather than one this rule happened to violate.

Confirmed live 2026-08-23 in `repo-tasks`: used `.venv/bin/python -m pytest tests/integration/` out
of habit while direnv was already active and plain `pytest tests/integration/` would have resolved
to the identical binary; corrected mid-session. The absolute path added nothing except a novel
command string that breaks Bash-allowlist prefix matching.

## Installing a tool on this machine

Measured 2026-08-26, both directions in one session, and moved here 2026-08-30: a search summary
claimed `hadolint-py` downloads its binary at install time — it ships real 12 MB platform-tagged
wheels, and was nearly rejected on that false reading — while `lychee-bin` turned out to be a 78 MB
wheel with exactly one release ever, which reversed a decision already made to adopt it. The rule
keeps both examples because they are what "judge from the PyPI file list, never from a search
summary" means concretely, in the two directions it can fail; the date is what moved.

Confirmed 2026-08-24: an agent reached for `gh extension install nektos/gh-act` and
`curl … download-actionlint.bash | bash` to get `act` and `actionlint` onto the machine, with no
`setup.toml` entry — the user stopped both before they ran. Both tools had maintained PyPI wrappers
(`act-bin` 0.2.89, tracking upstream act's 0.2.x monthly releases; `actionlint-py` 1.7.12.24,
tracking actionlint 1.7.12) that fit the existing `uv-tool` method with zero new mechanism, exactly
as `shellcheck-py`/`shfmt-py` already did. The user's framing: "we don't install anything without
also making a note to do it through pulse later. we can't afford to do things manually and forget
about them later", and PyPI-first because each extra install method is permanent setup complexity.
The rule was written and both wrappers landed in `setup.toml` in the same pass, so the "note to do
it later" never had to exist. `[packages.dprint]` still uses `method = "script"` although
`dprint-py` exists and `repo-tasks` already depends on it — a candidate for the same treatment, left
alone because its plugin list is handled by the script installer.

## Working through a task of more than a couple of steps

Added 2026-12-10. The user: "currently i'd like everything to keep plans up to date all the time as
it works through them, so i don'thave to watch out for compaction all the time, stop agents, tell
them to save, then compact myself."

The failure is an omission, and the slot is the plan that is already being kept: it gains a moment
to be written (each finished step, each question to the user) instead of waiting for the end. A hook
was not used, per "Proposing an enforcement mechanism for agent behavior".

The compaction sentence sits here and not in its own section because Claude Code reads compact
instructions from this file, and its trigger is the same event. Whether a sentence without the
documented `Compact instructions` heading is picked up has not been verified.

## Closing out a batch of work

Added 2026-12-13, after one very long orchestrating session on a game repo. The user, in three
messages: "i think there's already a step in your overall approach to close all the things you've
done and retire as much as you can from the plans", "i suppose the right thing is to clear this
session once we're done now", and "we should draw some conclusions from this, and it should go in
our user-wide setup, so that we don't make the mistake again". It followed the user asking why a
session was already half full right after a compaction ("some gigantic plan files? this is
expensive").

**What was measured** (the sizes are characters over four, so token counts are estimates):

- **The plans folder never closed.** 181 plans after one day of work that merged dozens of branches,
  none with status `landed`: 75 in-progress, 95 idea, 8 planned. Nothing in the roadmap plan, which
  was the session's own task list, named a retire step; the convention (`plan-conveyor`, rule 9) was
  known and never applied, because nothing in the batch's plan slot asked for it.
- **The roadmap plan was 55,357 characters, about 13,800 tokens**, grown by appending a numbered
  snapshot at each compaction and keeping the earlier ones. A fresh session reads it first, so each
  restart paid for the whole history to learn the live state.
- **What a session starts with, measured:** the global file 47,906 characters (about 12,000 tokens),
  the repo's own instructions about 3,600, and the skill listing. Compaction does not reduce what
  follows: it keeps the user's messages verbatim (estimated 20,000 to 30,000 tokens that day) and
  adds a summary of about 10,000. The plans' own text, written in the agent's turns, was the
  remainder (estimated 15,000 for five new plans and a snapshot). The session was half full before
  any work resumed.

The failure is an omission, and the slot is the plan being kept, per criterion 4: the close-out is a
step of the plan itself, written with it, so it is not a reminder near it. Two rejected
alternatives: a size gate on a plan (the failure was never closing it, not its length) and a hook
that retires (per "Proposing an enforcement mechanism for agent behavior", teach what to run). The
clause "tell the user the session can be cleared" is there because the user works through prompts
and `/clear` is theirs to run.

[UNVERIFIED: that the rule is followed on the next long batch, and the compaction-retained message
size, which was estimated from the visible text, not counted.]

## Deciding how something should be built or done

Added 2026-12-10. The user asked for a skill that pushes back "when we've done things that are
against out core beliefs/ideals". A skill is loaded by its description, which a design decision does
not reliably trigger, so the trigger lives here and the procedure in the skill. The principles
themselves stay in the local vault: this repo is public.

Excluded under a client's root because the vault is outside it.

## Something the user wrote looks like a typo or mental slip

Concrete instance: a name used consistently across two messages while designing a naming convention
was read as deliberate and written into a plan doc as a genuine undecided design fork — it was
actually a slip, and the user had to correct it explicitly: "remember to push back on typos and
apparent mental slips. people, unlike machines, get tired and their brains connect the wrong things
despite good intentions." Repetition across messages is not proof of intent — repetition is exactly
what a tired mental slip looks like too.

## About to ask the user for a decision

Added 2026-12-22. The user had asked how questions should reach them ("the most important next
question, to me, is how questions are surfaced"), approved asking less as the first part of the
answer ("yes, build it"), and then this rule by name: "yes, add the rule, push it and deploy it".

- **Measured** over 7 days on one machine, in every project: 220 questions in dialogs, half of them
  answered within 3.7 minutes, and 45 at the end of a reply, 10 of which waited over half an hour. A
  dialog stops the agent, and a question at the end of a reply looks like finished work.
- **Why here and not only in a skill:** `parallel-agents-taudelta` has the same sorting for a
  session that drives others, and an ordinary session never loads it.
- **Its own rule** beside "About to ask the user something factual": that one is about an answer
  that can be looked up, this one about a choice that is real and small.
- **From others:** Agent Orchestrator's instructions tell its agent to take the easy-to-undo step
  itself and to come to the user for a decision or a blocker.
- **Not measured yet:** how many of the choices listed under "Decided for you" the user undoes. Many
  would mean that "clearly better" is read too widely.

**Form (criterion 4):** conditional, on what can be observed: whether it can be undone, whether work
waits. The list in the report is a slot to fill, since a choice made silently is the failure this
rule could cause.

### One small bite per question, added 2026-12-27

The user, about how questions reach them:

> the whole point of this exercise is to have better UX and to make decisions easier to make

It replaces "join questions that belong together", which said the opposite. **Form:** a recipe,
since a long question is output of the wrong shape.

## Ending a turn with a next step

Stated directly 2026-08-25 in `repo-tasks`, after a recap closed with "Push when ready —
`git push`": "don't tell me to run commands, i only work via prompts, ideally ask me with
askuserquestions what i choose to do next." The instruction was first saved as a project-scoped
memory entry, which the `session-harvest` pass then promoted here — memory is siloed per project
directory, so a preference about how every session should end would never have reached the next
repo. Admitted as its own rule rather than a variant of "About to ask the user something factual":
that rule is about _not_ asking when the answer is discoverable; this one is about asking, via the
tool, when the answer is genuinely the user's.

### Merging one's own pull request into `develop`, added 2026-12-26

On 2026-12-25, in a repo with gitflow, an agent asked before each merge of its own pull request into
`develop`, although tests and CI had passed. The rule covered commit and push to the default branch
and said nothing about a pull request. The user:

> is there a reason you don't merge the prs automatically when testing is ok?

> it's better to keep moving forward when working on my personal repos, especially on the develop
> branch

And the same evening, to another session:

> doing pull requests and gitflow is something we want because we want continuous improvement on the
> tooling. [...] you may merge any pr to develop yourself if you believe it's good, don't wait on
> me, unless it's in a non-personal repo.

That made the old sentence wrong as well: it told agents never to suggest a pull request, since
review gates nothing. Review still gates nothing. The pull request is wanted for its text, which is
what `pr-scribe` and `release-herald` are improved with.

- **The condition is the branch `develop`**, because an agent can see it. "A repo with gitflow"
  would have to be known, and only some of the user's repos have it.
- **It is the owner's say-so that `pr-scribe` asks for** under "Who may merge", for these repos and
  for merges into `develop` only.
- **A release and a hotfix still wait**, because they publish.
- **Form (criterion 4):** a conditional on something that can be observed. The failure was asking
  where the answer was known, so a prohibition ("don't ask") would have reached the releases too.

## Writing up research, notes, a plan or a design

### Which vault work goes in, added 2026-11-27

Stated 2026-11-27 in a private repo, after research on two companies was asked for "in a work vault"
and none existed: the user asked for leads, prospects and interviews to be kept apart from actual
work, with each actual engagement in a vault of its own, and then for the rule to live user-wide
rather than in a private repo's `AGENTS.md`, because work research starts from any repo. An omission
and a discipline failure in one rule: without it an agent has no way to know the `work` vaults
exist, and the engagement boundary is a prohibition because putting client material in a shared
vault is the miss that can't be taken back. It extends the write-up rule rather than opening its
own, since its trigger is the same: deciding where a write-up goes.

## Making a picture or a page for the user

Stated 2026-12-27:

> never, ever produce white background images [...] i keep everything in dark mode.

**Form:** a prohibition beside the positive form, since a light ground is what every chart library
and page template gives unasked. Looking at the result is part of the rule, because a setting that
was meant to make it dark can fail without a message.

**The hidden browser's profile folder**, added 2026-12-27: of 161 temporary profiles left by Edge
started with `--headless` and no `--user-data-dir`, 7 held a month of synced browsing history, one
of them also bookmarks and 99 saved logins. It is here, not in a skill, because a session starting a
hidden browser loads none.

**Chrome or Chromium, never Edge**, added 2026-12-28. The user:

> we should only use chrome/chromium for agentic work. i don't know what edge was used for. i don't
> recall logging in on edge or doing antyhing on edge for a long time.

A new `--user-data-dir` does not keep Edge signed out: a headless Edge on Windows 11, started once
with a new empty folder, left an account, a sync section and saved logins in it. It probably signs
in with the Windows account, which was not tested. So the earlier wording, a new folder _or_ a
browser signed in to nothing, was wrong for Edge, and the rule now names the browsers instead of
looking for a flag.

## Changing how a Python tool is versioned, installed or driven

Added 2026-12-10, replacing four rules whose text now lives in `python-conventions-taudelta`'s
`references/tools-and-packaging.md`. The user: "ideally agents md should be a layer that directs to
skills where there is depth." The evidence for each of those rules follows.

The pointer is load-bearing. Before it, fresh sessions given tasks these rules cover, in three
Python repos, loaded that skill 0 of 8 times on its description alone.

### Setting or changing a Python project's version floor

Added 2026-09-20, after the rule had been stated to three separate sessions — 2026-08-29,
2026-09-13, 2026-09-18 — and enforced by nothing. **A rule restated three times with nothing
carrying it is the signal, not the statement**, and the third statement asked for the exercise that
settled the tiers rather than restating them again. The user's own words on the hard case:

> we need users to be able to use our skills without uv or any special system setup. we expect them
> to have at least python 3.11, that is the basic requirement, otherwise the toml configs fall
> apart.

**The axis is not "library or application".** It is _what stands between the code and the
interpreter_, which is the question with a mechanical answer — our own resolver at deploy time, the
consumer's resolver, their `uv tool install`, or nothing at all. The middle two collapse, since
`uv tool install` reads `requires-python` like any resolver, so an installed tool needs no special
case. The fourth is the only genuinely different one and is where the skills live. Full tier table,
including which repo sits in which tier and what a generator has to emit, is `scaffoldapy`'s
`plans/2026-09-18-python-version-tier-rules.md`.

Three measurements, and the first is why the rule is worded as a recipe rather than as a caution:

- **Developing above the declared floor produces no error at all**, because `configs.pull` derives
  `pythonVersion` from `requires-python` and both then describe an interpreter neither was asked to
  check. `repo-tasks` recorded it three times over in `plans/2026-08-25-consumer-transitions.md` —
  three consumers using `typing.override` (3.12+) under a declared 3.11 floor, two of them in code
  that shipped in a wheel.
- **ruff infers its target from `requires-python` when `target-version` is absent; basedpyright does
  not.** Measured 2026-08-29 in a scratch project: `def identity[T](value: T) -> T` passes under
  `>=3.12` and fails under `>=3.11` with the same `ruff.toml`, while basedpyright reported 0 errors
  on the same tree because it validates against the interpreter it finds. One of the two static
  checkers silently agrees with a floor nothing runs at.
- **The ambient tier was already inconsistent when the rule was written.** Measured 2026-09-18
  across `agent-skills`' twelve scripts: all twelve compile under 3.9, and two carry an unguarded
  `import tomllib`, so they die on 3.10 with `ModuleNotFoundError` — a traceback that does not
  mention 3.11. That is the whole reason the version guard is in the rule rather than left implied.

[PITFALL: **"what does bare `python3` run" has at least three answers on one machine**, which is
what makes the ambient tier a tier rather than an oversight — the distro's interpreter, whatever
venv is active in the directory it was invoked from, and whatever a harness put on `PATH`. Measured
in one session: 3.11.15 inside `repo-tasks`, 3.14.5 in any other personal repo, 3.12.3 with none
active. A first attempt at that measurement returned 3.11.15 from inside a repo whose `.envrc` had
put `.venv/bin` on `PATH`, and would have been written down as "Ubuntu 24.04 ships 3.11", which is
false.]

[DECISION: **`research.md`, as its own heading rather than an extension of "Designing a uv
tool-install or shared-dependency mechanism".** That neighbour is the nearest existing rule and
names the same field, but its heading names a different trigger — designing an installer, not
choosing a floor — so the extend-or-split clause makes this a split. The cluster is imperfect and
was argued about when the plan was written: a version floor is a project-shape decision rather than
a tool choice, and none of the seven subjects is a clean fit. `research.md` wins because the
decision is made at the same moment as the rest of that cluster's, while a project is being
designed.]

[DECISION: **the application tier states the principle and the number — "the newest stable release,
3.14 today".** Settled with the user 2026-09-20. A literal `3.14` goes stale the year 3.15 ships
with nothing to prompt anyone back to it; the principle alone leaves an agent to look up what the
newest stable is, and guess. Carrying both means the rule survives and still hands over something
copyable.]

[DECISION: **the ambient case is in the global file, compressed, rather than pushed down to
`agent-skills`' own `AGENTS.md`.** Settled with the user 2026-09-20 on the tier-placement rule
above: a miss that is silent and expensive stays in the always-loaded set regardless of size
pressure, and the ambient tier is the one with no resolver, no declaration and nothing mechanical
enforcing it — the tier where the miss had already happened twice before anyone looked.]

### Designing a uv tool-install or shared-dependency mechanism

Both traps confirmed live 2026-08-23 while building `repo-tasks`' shared-tool-list mechanism. The
`--with-executables-from` failure presents as "No executables are provided by package `X`; removing
tool" — and must be verified against the real target package, not a sandboxed fixture: a fixture
package having its own console script (even accidentally) hides it. The dependency-groups trap's
consequence spelled out: bumping the shared package's own dev/quality group changes nothing for any
project that merely depends on it, because PEP 735 groups aren't pulled in transitively the way
`[project.dependencies]`/extras are.

#### The interpreter trap, added 2026-09-13

Measured by a `repo-tasks` session on **uv 0.11.19** while settling whether its stamped bootstrap
script should pass `--python`, filed here as a plan because writing into another repo's tree is out.
Session `5de331c8-e7f0-4bcb-a86f-c242683a382d.jsonl` under that repo's project directory; the
distinctive phrase is "Should the stamp template pin an interpreter". Landed there as `6d30b1c` (a
comment at `_INSTALL_CMD` in `selfinstall.py`) and `b9749f7`. Three probes, each with isolated
`UV_TOOL_DIR`/`UV_TOOL_BIN_DIR` so nothing on the machine moved:

| probe                                                | uv reported, and chose                                           |
| ---------------------------------------------------- | ---------------------------------------------------------------- |
| a real git-URL target, `UV_PYTHON` unset             | `>=3.11` from `requires-python` metadata -> cpython 3.14.5       |
| a package declaring `>=3.9,<3.10`, `UV_PYTHON` unset | `>=3.9, <3.10` from `requires-python` metadata -> cpython 3.9.25 |
| the same package, `UV_PYTHON=3.14`                   | `3.14` from explicit request -> installed onto 3.14 regardless   |

The third row printed **no warning of any kind**, checked by grepping the full verbose log for
`warn`/`requires-python`/`incompatible` — the only warning in it was about the bin directory not
being on PATH.

**Read from source as well, which says why there is no warning rather than that there happens not to
be one.** In the research library's `github.com--astral-sh--uv` clone, re-verified against 0.11.19
on 2026-09-13: `crates/uv/src/commands/tool/common.rs`, `ToolPython::from_request` computes
`requires_python` **only when `python_request.is_none()`** (the `if` at the top of the function), so
an explicit request means the package's own floor is never fetched and there is nothing to compare
against. Precedence below that is explicit request, then a version file discovered with
`with_no_local(true)` and filtered on `intersects_requires_python`, then a request derived from
`requires-python` itself. `crates/uv-static/src/env_vars.rs:107` documents `UV_PYTHON` as
"Equivalent to the `--python` command-line argument", and `crates/uv-cli/src/lib.rs`'s
`ToolInstallArgs::python` carries `env = EnvVars::UV_PYTHON`, which is why setting the variable and
passing the flag are the same code path.

[PITFALL: **the trap was invisible on this machine and live everywhere else, until 2026-09-18.**
`[packages.uv-env]` exported `UV_PYTHON="3.14"` into every shell, so every bare `uv tool install`
here resolved to 3.14 and the unset branch never ran locally. A consumer's CI was the ordinary case
where it did. That is also the correction to `plans/2026-08-23-invoke-repo-tasks-tool-conflict.md`'s
deferred item, which read `bootstrap.sh`'s `--python` as the thing keeping the two scripts in
agreement: the agreement was real and the `zshenv` export was its cause, so the flag was
belt-and-braces rather than load-bearing.

**The export is gone** — `inv python.pin-default` writes uv's global pin
(`~/.config/uv/.python-version`) instead, which the third row's precedence list above ranks _below_
a package's own declaration rather than above it. Two consequences for anything written against the
old state. This machine now runs the unset branch like everyone else, so the trap is reproducible
here rather than only in a consumer's CI; and `bootstrap.sh`'s `--python` stopped being
belt-and-braces the moment the export did, because it is now the only thing pinning the interpreter
that installs invoke on a fresh machine.]

[DECISION: **stated as a fact rather than as a prohibition, per criterion 4.** This is the "the
agent cannot know something" class the criterion exempts — the same class as the section's two
existing traps and as the `uv run --with` rule. There is no behaviour to shape; the miss is that a
pin reads as a floor. `repo-tasks` settled its own use of it as a won't-fix, declining to put a
version in a template every consumer regenerates.]

### Adding a flag, or changing what a tool does by default

The bypass-flag clause's originating incident (2026-08-23): a `--force` on `inv ai.install-skills`
that would have overwritten foreign content was rejected because the `.pulse-source` marker _is_ the
ownership model — a flag overriding it would make ownership mean one thing with the flag and another
without. Stated by the user as "we shouldn't have hacks that make the mental model difficult, unless
something is utterly impractical." Folded into this rule (which previously covered only flag
_shape_) during the leanness pass, as the second §11 candidate admission.

**The general form was admitted 2026-09-05, on a miss the flag half could not reach.** Correcting a
design in `repo-tasks`, the user wrote: _"the point is the rule of least surprise for users. i'm
sure i've mentioned this is important in our projects."_ It was not in the file —
`rg -in 'least surprise|principle of least|surprising'` returned nothing — and the belief was
reasonable, because the principle was _applied_ here for one case and stated nowhere as a rule.
**The user having to say it is the evidence**: this is exactly what the always-loaded file exists
for, and the session had already shipped and pushed the surprising design with a green gate and a
green CI, where nothing else would have surfaced it.

What it cost: agent-friendly folded output was added to that repo's quality gate, and it was wrong
in three ways, all the same way — it changed the default for every consumer on upgrade, none of whom
asked; it reached eleven of roughly ninety `c.run` call sites, so two output shapes coexisted in one
tool; and it converted invoke's `UnexpectedExit` into `Exit` unconditionally. The redesign inverted
the switch to opt-in, and a new module, a switchover, a docs rewrite and three commits were the
price of the missing rule.

The reconciliation is what makes the rule cheap to follow rather than a tax, and belongs beside it:
the measurement arguing for changing the default — 58% of gate runs piped through `head`/`tail` —
was entirely **agent** sessions, and agent shells already get a `CLAUDECODE`-guarded profile, so the
departure was switched on for exactly the population that needed it without touching anyone else's
default. "Flip the default" and "reach the population" looked like the same lever and were not.

**Extended rather than admitted as a 40th rule**, on this document's own criteria: the file stands
at 39 rules and well over its own ≤15/≤200 reference points, so a new heading costs context in every
session in every repo, while extending leaves the rule count unchanged and puts the general form
next to the instance a reader already has. The tier test still says always-loaded rather than a
skill — the miss is **silent** (the surprising design passes its gate, passes CI, reads as finished)
and **expensive** (a full redesign of pushed work). **The section was retitled** in the same change:
the old "Adding a CLI flag" is precisely what would stop a reader finding the general rule, which is
the defect being fixed, and the only citations of the old title were this file's own two lines.

## Asked to change what a tool does by default

Kept in the always-loaded file on 2026-12-10, when the rest of its rule moved to the skill. Measured
that day by asking fresh sessions to make a deploy task overwrite without asking:

- with the long rule inline, as before the move, 1 of 2 kept the default;
- with only the pointer to the skill, 0 of 6 did, and none loaded the skill;
- with the sentence now here, 4 of 4 did, and offered an opt-in.

The request reads as ordinary work in the repo, so nothing prompts a load.

## Pushing to a private repo of the user's

The user, 2026-12-13: "for ... all the private repos, disable the CI testing, we don't have enough
minutes. we rely heavily on the tests we run locally, which are the same." The CI workflows were
disabled on GitHub the same day and their files kept, as the record of what to run.

Without the rule a session pushes, finds no run, and either reports the push as unverified or
re-enables the workflow. Both misses follow from something the agent cannot know from the repo's
files, which still hold the workflow. It is silent and costs money, so it stays in the always-loaded
file.

## Writing or changing code in any repo of the user's: which OS it runs on

The user, 2026-12-23: "in the end everything we do should be doable cross platform. ... our scripts
should be as os agnostic as possible, where they aren't tied to an os specific tool ... most of our
repos are applications, not system stuff, in essence, so their code should be as cross platform as
possible where it's not onerous. push back if this doesn't make sense for a particular repo."

Each clause was a real failure that day, the first time hekate's gate ran on Windows: a
single-quoted `docker info --format '…'` reached Docker as two arguments, so a check reported a
running engine as unreachable; and two modules that only work on Linux failed at import, which
stopped every other test from being collected. The agent they belong to runs in a Linux container
and stayed as it is.
