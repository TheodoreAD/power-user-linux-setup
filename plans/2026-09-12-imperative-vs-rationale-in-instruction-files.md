---
status: in-progress
updated: 2026-09-13
---

# Imperative against rationale: what the community does, and where this file sits

## Context

Opened on the hypothesis that `~/.agents/AGENTS.md` mixes directive and justification in one breath
and pays for it. The hypothesis is right about the shape and wrong about the remedy: the community
does not strip the why, it **puts the why somewhere else and keeps the directive short.**

Measured rather than surveyed. The research library already held **182 measurable agent instruction
files** (`AGENTS.md`/`CLAUDE.md`/`GEMINI.md`, incl. `openai/codex`, `git`, `telegram-desktop`,
`sst/opencode`, `raycast/extensions`), so the comparison is against real files rather than against
advice about files. Landed as `inv ai.measure-instruction-shape` (`tasks/instruction_shape.py`),
which reproduces every number below exactly; it classifies each sentence independently for a
directive (sentence-initial base-form verb, or a deontic modal) and for rationale/provenance (causal
markers, dates, incident verbs). A sentence carrying both is the shape under test.

## Evidence

### The corpus measurement

| metric                                        | `~/.agents/AGENTS.md` | community mean | median | the 8 files over 2k words |
| --------------------------------------------- | --------------------: | -------------: | -----: | ------------------------: |
| body words                                    |             **8,058** |            596 |    369 |               2,086–3,285 |
| directives per 100 words                      |               **1.7** |            3.4 |    3.0 |                   2.0–4.1 |
| mean sentence words                           |              **23.0** |           11.5 |   10.7 |                  9.1–14.0 |
| directive sentences also carrying rationale   |              **5.1%** |           1.0% |   0.0% |                  0.0–2.4% |
| bullet share of content lines                 |              **1.2%** |            68% |    74% |                     0–72% |
| directives carrying a nuance/exemption clause |              **6.5%** |           3.3% |   0.0% |                   0–16.2% |

**Directive _share_ of sentences is normal** — 39.6% against a 36.5% mean. That is the finding that
reframes the hypothesis: this file is not short of imperatives, it is long in the words wrapped
around them. At 1.7 directives per 100 words against a 3.4 mean it delivers **half the instruction
per unit of always-loaded context**, and it is below the floor of every large file in the corpus.

[PITFALL: **size does not explain it, and that was the obvious way for this measurement to be
wrong.** A 369-word median invites the objection that a 8,058-word file is being compared against
sticky notes. Controlled: only 8 community files clear 2,000 words and the largest is 3,285, so
`~/.agents/AGENTS.md` is **2.5× the largest agent instruction file in the corpus.** Within that
large-file group every gap holds or widens — mean sentence length 9.1–14.0 against our 23.0,
directive density 2.0–4.1 against our 1.7. `openai/codex`'s own `AGENTS.md`, written by the people
who wrote the harness, runs 4.1 directives per 100 words in 13.6-word sentences.]

[PITFALL: **the first pass over-counted mixing by 33%, via two markers that are not rationale at
all.** `rather than` and `instead of` are contrastive halves of a directive ("translate rather than
reach for the old spelling"), not justifications, and counting them put us at 6.8% mixed. Removing
them from the lexicon and re-running **both** corpora identically gives the 5.1%-against-1.0% above.
Hand-checked against a per-sentence dump before trusting the aggregate, which is what surfaced it.]

**Where we are closest to normal is hedging** — 6.5% of directives carry a nuance or exemption
clause against a 3.3% mean, but `telegram-desktop` runs 16.2%, so we sit inside the observed range
rather than outside it. Worth saying, because the other four metrics are outliers and stacking a
fifth that isn't would be the easy overclaim.

### What the community actually prescribes

The `agents.md` spec prescribes **nothing** — "AGENTS.md is just standard Markdown. Use any headings
you like" — so every norm below is emergent, not specified. That is itself worth knowing: there is
no authority to be out of compliance with.

- **Anthropic's own `skill-creator`** says both halves, and the second cuts against a naive trim:
  "Prefer using the imperative form in instructions", and **"Try to explain to the model why things
  are important in lieu of heavy-handed musty MUSTs."** Rationale is positioned as a _substitute_
  for MUST-stacking, not as noise competing with it.
- **`obra/superpowers`' `writing-skills`** is the fullest treatment (679 lines) and answers
  structurally rather than by ratio: `## Overview` is "core principle in 1-2 sentences",
  `## Real-World Impact` is **optional and last**. Token targets: frequently-loaded skills <200
  words _total_. So the why is admitted, compressed, and **segregated** — not interleaved.
- Its **"Match the Form to the Failure"** table is the sharpest thing in the corpus, and it says the
  imperative/rationale question is the wrong axis. Classify the baseline failure first: a discipline
  failure (knows the rule, skips it under pressure) takes prohibition plus a rationalization table;
  a **wrong-shaped output takes a positive recipe and is made worse by prohibitions**; an omission
  takes a structural slot; conditional behaviour takes a conditional on an observable predicate.
  With a measurement behind it — in head-to-head wording tests the prohibition arm produced more of
  the unwanted content than the recipe arm and **trended worse than the no-guidance control.**
- Two rules from the same page bear directly on our hedging: **"No nuance clauses"** (appending one
  nuance clause to a winning recipe degraded it from consistent to noisy) and **"Exemption clauses
  don't scope"** ("this limit doesn't apply to code blocks" still suppresses code blocks).

### The research, re-read rather than re-cited

**Gloaguen et al. 2026, `arXiv 2602.11988`** (ICLR 2026 workshop; the ETH Zurich result this repo
already cites without its ID) is the one that answers the question directly, verbatim from v2:

> while instructions in the context files are well followed by coding agents, repository overviews,
> although popular and recommended by model providers, are not helpful. We conclude that while
> context files are useful for specifying non-standard coding practices, any attempts to improve
> performance should be rigorously evaluated before deployment.

Instructions are followed; overviews are not helpful; the value is in **non-standard practice** —
which is the same class this repo's own notes already flag as high-return (`sudo -A`,
`inv ssh.check`, `LC_TIME=C`). The v1 abstract still on the SRI Lab page puts it the other way up:
"unnecessary requirements from context files make tasks harder, and human-written context files
should describe only minimal requirements."

[PITFALL: **the two published abstracts differ and a single fetch would have reported either as
_the_ abstract.** The SRI Lab page carries v1's wording, arXiv carries v2's, and the "repository
overviews are not helpful" sentence exists only in v2. A first fetch produced a summary containing
that sentence, a second produced a verbatim abstract without it — which reads as one fetch having
hallucinated, and neither had. Resolved by asking for the abstract verbatim, by version, from both
hosts.]

[DECISION: **`arXiv 2601.03269` is misattributed in `contributing/global-agents-md.md` and the
citation has to go.** The file says "Instructions compete for attention with inline narrative (arXiv
2601.03269) — relocating provenance here buys adherence independent of the token saving. **This file
exists because of that finding.**" The paper is "The Instruction Gap: LLMs get lost in Following
Instruction", on instruction compliance across 13 LLMs in enterprise RAG. Its actual sentence is
that instructions "often compete for attention with **lengthy knowledge snippets**" — retrieved
documents, not authored prose. The paraphrase swapped the referent and an architecture was built on
the result. Confirmed twice, against `/abs/` and `/html/v1`, both returning the same title and an
explicit no to the narrative question.]

The conclusion may survive its citation — `2602.11988` supports a version of it — but the support
has to be swapped, not quietly kept. Same class as this corpus's own recorded PITFALL about a
byte-exact, confidently wrong Codex finding: precision downstream of an unchecked premise reads as
rigour.

[DECISION: **`arXiv 2510.14842` was misattributed twice, and the second is the one that mattered.**
Read in full 2026-09-13, not just its abstract, which is what the earlier tag asked for. The number
was the known half: "up to 7 points for two instructions and up to 4 points for ten" is the gain
from their Instruction Boosting method, already corrected here on 09-12. **The half nobody had
checked is the word "conflict".** This page cited the paper under the heading "Merging
near-duplicates", which reads their conflict as semantic overlap. It is not. A soft conflict is "a
pair of instructions that are difficult, though not impossible, to follow simultaneously", scored by
sampling responses and counting how often at least one of the pair went unfollowed — and their own
illustration is three instructions that duplicate nothing: word count, sentence count, and words per
sentence, where "following any pair of these instructions is easier than following all three". The
paper never tests deduplication, and its remedy is a post-generation Detect+Repair / Best-of-N loop,
which an instruction-file author cannot run. The quoted degradation sentence survives verbatim; the
lever it was being used to justify does not.]

[DECISION: **what the paper does support is more useful to this file than what it was cited for.**
Pairs that are hard to honour together is a live shape here and duplication is not: the corpus
measurement above puts hedged directives at 6.5% against a 3.3% mean, and superpowers' "no nuance
clauses" and "exemption clauses don't scope" both describe a clause pulling against the directive it
is attached to — which is a soft conflict in SCALEDIF's own sense, inside one sentence. That is a
better reason to keep watching hedging than "we are closer to normal here than on the other four
metrics", which is all this plan had.]

[PITFALL: **two citations on this page, audited a day apart, were both wrong in the same way, and
neither was wrong about its quote.** `2601.03269` swapped the referent of "compete for attention"
from retrieved documents to authored prose; `2510.14842` swapped the referent of "conflict" from
hard-to-satisfy pairs to near-duplicates. In both cases the sentence quoted is real and the paper is
real, and the error is one noun downstream of it. A check that verifies the quote exists passes
both. The check that catches it is asking what the paper's term _denotes_ and whether the remedy
being justified is one the paper tested — the latter is what settled this one, since the answer was
that they never tested any remedy an instruction-file author could apply.]

### The conflict this turns up, which is not ours to settle quietly

`superpowers` names our house style an anti-pattern outright:

> ❌ Narrative Example — "In session 2025-10-03, we found empty projectDir caused..." **Why bad:**
> Too specific, not reusable

`tests/unit/test_agents_md.py`'s docstring protects exactly that shape, naming the SSH rule's
three-passphrase-dialogs passage as narrative that **earns its place** "because it names the wrong
move the reader is about to make and nobody takes a reference hop before making it". Both positions
are argued; neither is measured. And the ETH result does not adjudicate it — an incident narrative
is neither an instruction nor a repository overview, so it is the third thing, unmeasured by the one
study that measured the other two.

## Open questions

[NEEDS CLARIFICATION: does the narrative that "earns its place" actually earn it? It is the one
claim in this corpus with a house exemption, a test protecting it, and no measurement either way.
`session-bash-audit` can measure the miss rate of a rule whose narrative is compressed to its
mechanism against one that keeps it — the SSH rule is a bad candidate (its failure is rare), the
`| head` and `echo $?` shapes are good ones (known rates, high volume).]

[NEEDS CLARIFICATION: is the 1.2% bullet share a defect or a deliberate register? Every large
community file except one runs 28–72% bullets. Prose was chosen here for rules whose conditions do
not decompose into a list, and no measurement says bullets beat prose for those. But 1.2% is not a
choice made per rule, it is a house voice applied to all of them.]

## Recommended direction

Nothing here proposes trimming for its own sake, which this corpus has already tried three times and
measured as spent (`plans/2026-08-26-agents-md-leanness-pass.md`).

1. ~~Fix the citation first.~~ Done, in two passes — `2601.03269` is gone from "Evidence out of the
   deployed file" and `2602.11988` carries the split with the instructions-followed /
   overviews-unhelpful sentence quoted (09-12); the SCALEDIF bullet then lost both its number and
   its heading, since the paper's "conflict" is not duplication and it tests no remedy an
   instruction-file author can apply (09-13). A second SCALEDIF reference, under
   `Viewing or editing a file`, was citing it for removing a repeated explanation and is corrected
   to this file's own measurement instead.
2. ~~Adopt "match the form to the failure" as an intake question.~~ Done — **criterion 4**, with the
   prohibition-versus-recipe measurement under its own heading. The criteria had asked whether a
   rule states a trigger, duplicates, and files its evidence, and never what _kind_ of failure it is
   answering. Costs no words in the deployed file.
3. ~~Take the sentence length before the word count.~~ Done across all six clusters as a
   re-punctuation pass, not a trim: **23.0 → 17.9** mean sentence words, mixed 5.1% → 3.1%, hedged
   6.5% → 4.5%, directives per 100 words 1.7 → **1.9**, on 8,058 → 8,012 words. Nothing was deleted;
   the 46 words are connectives, verified against a word-level diff per fragment.
4. ~~Leave hedging alone for now.~~ Overtaken — hedging fell to 4.5% as a side effect of 3, because
   most nuance clauses were trailing a directive in the same sentence and splitting separated them.
   No exemption was removed, so nothing was decided about the boundaries themselves.
5. ~~Land the measurement script.~~ Done — `inv ai.measure-instruction-shape --corpus <dir>`, with
   the lexicon decisions pinned in `tests/unit/test_instruction_shape.py` rather than left to be
   re-argued. Re-measure with it after any of the above so the comparison stays like-for-like.

[PITFALL: **the median moved 373 → 369 on the port, and neither number was wrong.** The scratchpad
took `sorted(values)[n // 2]`; `statistics.median` averages the two middle values, which is the
right answer for the corpus's even count of 182. Worth recording because a re-run that silently
disagrees with a plan by four words reads as the corpus having changed. Every other figure
reproduced to the decimal.]

## Where it stands after the pass, 2026-09-12

| metric                   | opened at |    09-12 |    09-13 | community mean | large-file range |
| ------------------------ | --------: | -------: | -------: | -------------: | ---------------: |
| mean sentence words      |      23.0 | **17.9** | **17.4** |           11.5 |         9.1–14.0 |
| directives per 100 words |       1.7 |  **1.9** |  **1.9** |            3.4 |          2.0–4.1 |
| mixed directives         |      5.1% | **3.1%** | **3.3%** |           1.0% |         0.0–2.4% |
| hedged directives        |      6.5% | **4.5%** | **3.9%** |           3.3% |          0–16.2% |
| body words               |     8,058 |    8,012 |    8,034 |            596 |      2,086–3,285 |
| bullet share             |      1.2% |     2.8% |     2.7% |            68% |             0–72 |

Roughly half the sentence-length gap closed without deleting a claim, and directive density is now
at the edge of the large-file range rather than below it. **The remaining half is not reachable by
re-punctuation**, which is the honest limit of this lever: 17.9 against 9.1–14.0 needs either
bullets (this file runs 1.2% bullet lines against a 68% mean) or fewer claims per rule, and neither
was in scope here. Word count barely moved, and was never the target.

**The 09-13 column closes the shape half of finding 1's tag, and it took two landings to read.**
Between the two columns the file lost finding 1's rewrite of `Writing the commit command` (310 → 228
words, `git.md` 2,556 → 2,474) and gained a third `uv tool-install` trap (+110). Net +22 words, and
sentence length went **down** 17.9 → 17.4 across both. Mixed directives drift up 0.2pp and hedged
down 0.6pp, both inside the noise a two-rule change produces.

[DECISION: **a rule can be added to this file without making its shape worse, and the lever that
does it is the one already validated here.** The uv clause was first written in the file's ambient
voice and measured at ~24 words a sentence, taking `research.md` 19.7 → 20.1 and its directive
density 1.8 → 1.7. Re-punctuated before landing — nothing deleted, ten connectives gone — it lands
the fragment at **19.2**, below where it stood before the rule existed, with the density back at
1.8. So the sentence-length pass is not a one-off cleanup that decays as content arrives; it is a
step that belongs in writing a rule, and the measurement is cheap enough to run per fragment while
editing. That is the answer to the obvious objection to a re-punctuation pass, which is that the
next ten rules undo it.]

### The bullet experiment, run on `Searching a tree` — answered, rule by rule

Converted the three places that genuinely enumerate: the `find`→`fd` translations, the four things
`find` can still do, and the three ways past a hidden path. The prose around them stayed, because
the silent-miss explanation and the `-H`-against-`-I` contrast are arguments rather than lists.

| measured                 | before | after |
| ------------------------ | -----: | ----: |
| `bash.md` bullet share   |   3.8% | 10.0% |
| `bash.md` sentence words |   16.8 |  15.4 |
| assembled bullet share   |   1.2% |  2.8% |
| assembled sentence words |   17.9 |  17.5 |

[DECISION: **bullets are applied rule by rule where the content is already a list, and the 68%
community share is not a target for this file.** One rule of roughly ten moved its fragment six
points, so reaching 68% means enumerating rules whose conditions interlock — and a conditional
broken into bullets loses the ordering that made it a rule rather than a menu. The experiment was
worth running because it converts "we are 66 points off the norm" into a number per rule: about
0.16pp of assembled bullet share per rule converted, which prices the rest of the gap at more rules
than this file has.]

The remaining sentence-length gap is therefore real and mostly not reachable by form changes. 17.5
against a 9.1–14.0 large-file range is claims per rule, which is the lever the user declined at the
leanness pass's opening (`plans/2026-08-26-agents-md-leanness-pass.md`) and nothing here reopens.

## The criterion-4 audit, all 47 rules, 2026-09-12

Classified from the **incident** recorded in `contributing/global-agents-md.md`, not from the rule's
current wording — the wording already encodes the form somebody chose, so reading it back is
circular. The session running this audit wrote criterion 4 and rewrote most of these rules the same
day, which is a reason to read incidents and not prose.

### The headline: the taxonomy covers about a third of the file

| failure kind the rule answers                    | rules | the four kinds? |
| ------------------------------------------------ | ----: | --------------- |
| **a non-obvious fact the agent cannot discover** |   ~20 | **no**          |
| stated user preference, or orientation           |    ~8 | **no**          |
| conditional behaviour                            |    ~5 | yes             |
| discipline (knows it, skips it under pressure)   |    ~4 | yes             |
| omission from an artefact already produced       |    ~2 | yes             |
| wrong-shaped output                              |    ~2 | yes             |

[DECISION: **criterion 4 is a partial criterion and must say so.** The largest category by a wide
margin is a rule that exists because the agent cannot know something — `uv run --with` overlays the
active environment, `gh run list --commit` matches only a full SHA, `rg -r` is `--replace`,
`SUDO_ASKPASS` is set. That is not a failure of form at all; there is no prohibition-versus-recipe
choice to get wrong, and forcing one of the four labels onto it would be filling in a box. It is
also **exactly the category Gloaguen et al. found context files are good for** — "useful for
specifying non-standard coding practices" — so the biggest group is the one with the most external
support and the least to learn from criterion 4. The criterion applies where a rule answers a
behaviour; it should say that rather than imply every rule has an answer.]

### Three findings, in order of what they are worth

**1. `Writing the commit command` is the mismatch the measurement predicts, and its own evidence
already records the predicted failure.** The failure is wrong-shaped output: the agent complies and
writes a message, but the message ends up truncated, or displaced out of the approval prompt behind
`-F`, a chain, or a series of `-m` flags. Superpowers' table says a shaping failure takes a positive
recipe and is made **worse** by a prohibition, and this rule is almost entirely prohibitive — keep
these three characters out, don't use `-F`, don't chain, don't stack `-m`. The evidence file records
the outcome that predicts: _"The session had the rule in context, followed its letter, and produced
the outcome it forbids"_, and separately _"satisfying a rule's stated test is not evidence of
meeting its purpose."_ Three corrections have each added another prohibition to a rule whose failure
kind says prohibitions are the wrong lever. The recipe form states what the command **is** — one
`git commit -m`, message in double quotes, prose with no backtick/`$`/`"`, blank lines inside the
argument, pathspec last — and leaves nothing to negotiate.

**2. The two discipline rules are correctly prohibitive and missing the half that makes prohibition
work.** `Composing a Bash call` and `Viewing or editing a file` are genuine discipline failures by
the strict test — the rule is known and skipped anyway. The sharpest instance is in this corpus
already: a session _"had measured the harness's output ceiling, written 'there is no legitimate
head/tail case left to carve out', committed it, and produced the shape forty minutes later."_
Prohibition is the right form for that. What superpowers prescribes alongside it — a rationalization
table and a red-flags list — is the one thing never tried here, against **five** wordings measured
inert (four `head`/`tail` rewrites plus `PIPE_FAIL`). The standing
`[DECISION: adherence, not wording]` rules out saying it louder, and a rationalization table is not
louder; it is a different mechanism.

**3. The omission cases split, and only one is a real mismatch.** `About to commit` looks like the
omission row and is not: that row assumes a template with a slot, and "run the gate first" is a step
in a sequence rather than a field in an artefact. Its prose form measured to **zero occurrences over
eight days**, so nothing is wrong with it. `Every commit has a body` **is** the omission row — the
artefact is the message, the slot is the body, and the recorded tell is that _"the agent scaled the
message to the size of the diff."_ It is currently a floor with three guards and deliberately
unenforced, which is the prose-reminder form the table calls wrong. Stating the message's shape as a
contract is the change criterion 4 asks for, and it costs no enforcement mechanism.

### What the audit says about criterion 4 itself

It is **operable** — every rule classified without argument, and the boundary cases (is
`About to commit` an omission?) resolved by reading the row's own assumption rather than by taste.
It is **not universal**, per the decision above. And it found a mismatch with a measurement behind
it on its first application, which is the outcome that justifies keeping it.

### Finding 1 landed the same day

`Writing the commit command` now opens with the command and names its parts in order — own call, one
`-m`, one double-quoted argument, pathspec last — with each reason attached to the part it explains
instead of standing as a separate ban. Every claim survives, the 73% apostrophe count included. 310
→ 228 words; `git.md` 2,556 → 2,474; hedged directives in that fragment 6.5% → 4.7%. The prediction
and the number to judge it on are in `contributing/global-agents-md.md` under the rule's own
heading.

[PITFALL: **a banned-character list cannot be completed, and this session proved it within the
hour.** Committing the audit itself, it single-quoted a message containing `today's` and got
`(eval):15: unmatched '` with nothing committed — then reported it to the user as a _fourth_
character at a different layer, which was wrong. `echo 'today's baseline'` reproduces it exactly:
the rule already covers this and gives the 73% count as the reason single-quoting is not the escape.
The real lesson is the one that argued for the rewrite: a reader scanning a list of forbidden
characters is not reading the shape of the argument, and the quote style is part of the shape. The
old form mentioned it in passing as a rejected alternative; the recipe states it as a part.]

### The `cut-message` re-read, 2026-09-13

Read exactly as prescribed — `audit.py --days 3 --compare 2026-09-12.json` — the row comes back at
**3** against the baseline's 6. That reads as a halving fifteen hours after the rewrite landed, and
it is not one. Three things have to be corrected before the number says anything, and two of them
are properties of the instrument rather than of the file.

**The two runs measure different corpora.** `cut-message` is an absolute count, and `--days` selects
whole transcript _files_ by mtime rather than calls by timestamp. The baseline was saved at
`days=6.0`, the prescribed re-read runs at `days=3`, and neither number is normalised by anything.
So 6 and 3 were never comparable — and under mtime selection a resumed old session drags its whole
history back inside the window regardless of either.

**The row double-counts a resumed session.** Over `--days 7`, 649 of 9,012 calls — 7.2% — appear in
more than one transcript, because a resumed session's file replays its parent's history. For
`cut-message` that is 7 tag hits over **5 distinct calls**, two pairs sharing a timestamp and a
byte-identical command across two session ids. The 2026-09-12 baseline's 6 carries the same
inflation by an unknown amount. Filed for `agent-skills` as
`2026-09-13-audit-counts-a-resumed-sessions-calls-twice.md`, with the dedupe-key question open.

**The row has no denominator.** A count of cut messages says nothing without the count of messages
that could have been cut. Against message-carrying calls — `git commit -m`, `gh pr create --body`,
`gh issue comment --body`, a population containing all 7 hits and only 2 `-F` escapes — the corpus
splits cleanly at the rewrite (`2f21557`, 2026-09-12T20:26:11Z):

| window             | cut-message | message-carrying calls |  rate |
| ------------------ | ----------: | ---------------------: | ----: |
| before the rewrite |           7 |                    559 | 1.25% |
| after the rewrite  |           0 |                     12 |     — |

[DECISION: **the prediction is unread rather than confirmed, and the falsifier named at the handoff
could not have fired.** Zero hits in 12 opportunities is what a 1.25% base rate produces by chance —
expected count 0.15. Reading a real drop to zero at that base rate takes roughly **128
message-carrying calls** after the rewrite, which at this corpus's 71-a-day working mean is about
two active days. The stated falsifier — "a re-read that holds at 6 means criterion 4 predicts no
better than the four wordings before it" — tested a count over a different window of a row that does
not measure a rate, so it would have reported on the instrument either way.]

[DECISION: **the re-read for this rule is against the denominator, not against the row.** Re-running
`--compare` will keep producing a number that moves with which transcripts were touched. What
answers the question is cut-message hits over message-carrying calls since `2f21557`, which the
`--json` dump gives directly. The threshold is stated above so the next session can tell "not yet"
from "no effect" without re-deriving it.]

[UNVERIFIED: whether the rewrite moves `cut-message` at all. Unblocked at ~128 message-carrying
calls after 2026-09-12T20:26:11Z; at 12 as of 2026-09-13T14:52+03:00. The shape half of this tag is
**answered** — see the 09-13 column in "Where it stands after the pass" above; only the rate half
remains.]

### What the re-read says about the hold on finding 2

The two findings move **disjoint rows**. Finding 1 is the only change here that plausibly touches
`cut-message`; finding 2's rationalization table targets `Composing a Bash call` and
`Viewing or editing a file`, whose rows are `chain`, `head/tail`, `sed-n`, `cat-view`, `heredoc` and
`exit-masked`. So the confound the handoff described — "unable to attribute a change to either" —
does not hold between the rows themselves. What survives is the weaker and less testable version: a
rationalization table plus a red-flags list is a word addition to an always-loaded file that this
plan has already measured as delivering half the community's instruction per unit of context, and a
dilution effect would land on every row at once, `cut-message` included.

[DECISION: **draft finding 2 now, land it after the `cut-message` denominator arrives.** The user's
answer, 2026-09-13. Drafting is the expensive half and it costs nothing to do early; deferring only
the commit keeps the one row that could be confounded clean, for a delay of about two active days.
The draft and its measured cost are below, so landing it later is an edit and a gate run rather than
a rethink.]

### Finding 2, drafted and costed — not landed, 2026-09-13

Two tables, one per rule, each ending in a red-flags line rather than a separate section. Every row
comes from an incident already recorded in `contributing/global-agents-md.md`; none is invented.

Into `Composing a Bash call`, after the gate paragraph:

| the excuse you are about to accept | what is actually true                                                                               |
| ---------------------------------- | --------------------------------------------------------------------------------------------------- |
| it is a friction cost, not a ban   | that clause is about approval prompts; the one output blob and the lost exit code are unconditional |
| this is one logical step           | the prompt shows the whole chain, so what the user needs to read sits in the middle of it           |
| cwd may have moved                 | it moved once, for the cross-repo step, and a caution outliving that is not caution                 |
| I will label the parts with echo   | the label is the tell that this was several calls                                                   |

**Red flags, in your own typing:** an `echo "=== "` between steps, a `git -C` aimed at the repo you
are standing in, a `&&` before `git commit`.

Into `Viewing or editing a file`, after the `echo "EXIT=$?"` sentence:

| the excuse you are about to accept         | what is actually true                                                                   |
| ------------------------------------------ | --------------------------------------------------------------------------------------- |
| I am only discarding pytest progress       | `tail -N` discards the lines naming what failed, which is the one thing the run was for |
| this log would flood the context           | the harness already truncates and saves the full text to a file whose path it gives you |
| I measured it, there is no legitimate case | a session wrote that sentence, committed it, and produced the shape forty minutes later |

**Red flags, in your own typing:** a `| tail` after a gate or a test, a `sed -n` on a file you could
Read, a second run of the same command with a bigger `-N`.

#### What it costs, measured rather than estimated

Spliced into a copy of each file and measured with `inv ai.measure-instruction-shape --path`, which
is what the landing run should reproduce:

| file                           | words | d/100w | sentW | mix% | hedged% |
| ------------------------------ | ----: | -----: | ----: | ---: | ------: |
| `config/agents-md/bash.md`     | 1,908 |    1.9 |  15.4 |  3.2 |     5.6 |
| the same, with both tables     | 1,967 |    1.8 |  15.6 |  3.2 |     5.6 |
| deployed `~/.agents/AGENTS.md` | 7,924 |    1.9 |  17.5 |  3.3 |     3.9 |
| the same, with both tables     | 7,983 |    1.9 |  17.5 |  3.3 |     3.9 |

**59 words, 0.74% of the always-loaded file**, with every other metric unchanged to the printed
precision. That is the cheap end of the range the hold was weighing — the dilution objection is
answerable at this size, and would not be at 200.

#### Three deviations from the prescribed form, each deliberate

- **The red flags are one line, not a section.** Superpowers gives them their own `##` heading. This
  file has no heading level below the rule, and a second heading per rule would double the rule
  count the leanness plan is tracking.
- **The rows come from recorded incidents, not from baseline testing.** Superpowers is explicit that
  the table is built from excuses captured by running the scenario against a subagent without the
  skill. Nothing here was captured that way.
- **No "letter versus spirit" clause and no loophole list.** Both are prescribed alongside the table
  and both are prohibitions, which the same page says a discipline failure tolerates — but this
  corpus has five wordings measured inert on exactly these two rules, and adding prohibitions is the
  lever that spent. The table and the red flags are the part that is a different mechanism.

[NEEDS CLARIFICATION: is a table built from recorded incidents the same instrument as one built from
baseline testing? The recorded incidents are what a session actually did, which is stronger evidence
than an excuse it typed — but they are the corpus's own paraphrase, written afterwards, and
superpowers' rows are verbatim agent speech. The one verbatim row here is the third in the second
table, which quotes a session's committed sentence back at it. Testing the rest would mean running
pressure scenarios against subagents, which this corpus has not done for any rule.]

[UNVERIFIED: whether the table moves any of `chain`, `head/tail`, `sed-n`, `cat-view`, `heredoc` or
`exit-masked`. Landing condition is the `cut-message` denominator above, not a date. Take a fresh
baseline at the moment it lands, and note in that baseline's `--note` that the audit's
absolute-count rows were still inflated by resumed transcripts unless `agent-skills` has shipped the
dedupe by then.]

## The audit's replay dedupe has shipped

agent-skills `28099cd`, 2026-09-13: finding 2's fresh baseline needs no inflation note.
