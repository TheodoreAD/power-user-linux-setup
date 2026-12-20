---
status: landed
updated: 2026-12-20
---

# Herdr status sidebar and replies

## Context

The user, 2026-12-20, in one message: "show the earlier replies folded under the last one"; "what is
the slim progress bar showing?"; "we should have all the info we have today in the status line in
the session timeline window as well, in some way that's pleasing to the eye. the directory is
already in the spaces, which reminds me, i don't like the colored square with the initial, i'd like
the entire directory name to replace that, perhaps with the same styling, but with more muted
colors. the projects could keep the larger font, but should be slimmer and perhaps without rounded
edges, so they look more like dividers, and also try something with top and bottom lines as borders
with no background fill instead of the box and see if it makes sense."; "in the session teimline the
mononoke turn image should be aligned with the text, its bottom is too low."

Then: "the git changes red and green bars in the files in the session timeline should reflect the
magnitude of the change, find an appropriate scale that shows differences up to 1k lines", and "in
the script deconstruction, the flow change elements like && || | should be indented to reflect which
command they are a part of, such that the first level of indentation is always one shell command".

Then: "the mononoke turn icons for the session timeline should have some size/importance metaphor
attached to show how large a turn has been in terms of tokens/cost used. we also could measure
cached tokens. i'm not sure what the best indication of "how much of the 5h/7d window this consumed"
is, and use that to assign more and more fierce spirits/creatures/flora/fauna etc".

Then, on the status strip: "the context, cache cost and time could all have glyphs", "and they could
be in line with the rest with model and git and pythong", and "you can also drop the approximate
sign, it doesn't add any value". All three are done.

The next round, the same day:

> in the timeline: the top row should have: durations, dollar amount, prompts, subagents, terminals,
> file changes, tool calls, git info, python/node/rust/go/etc env info; the bottom row should have:
> model, context window, cache, token windows, token stats. all of them should be using cascadia
> cove nerd font with the proper glyphs as in the status line. if you think this is a bad idea, push
> back. the pixel graphics go well with the monospace font i think. the turn headers should have the
> date if not today, human readable, yyyy/mm/dd if not this year, mm/dd if this year, time in hh:mm,
> with a tooltip for the exact date and time, then the dolalr amount, and then the rest of the stats
> that are below the prompt now following. the event bar should be below the reply, since it refers
> to the rest of the elements. the git added/removed counters should use the monospace font and the
> bars should use thin vertical segments instead of a contigous line. the explored part should use
> monospace font for the search patterns and the paths with slack-style code highlighting.
> everything that is a regex should get regex highlighting. paths should have their own background
> color to stand out easily.

And: "would it be possible to disable the status line in claude when we launch it from herdr? it
will already be in the timeline. the alternative is to disable it completely, but not delete it,
leave it behind an env var or some other easy to flip switch." On naming: "it could do a bit of
effort to see what went on not just the last turn if the last turn was very short ... with a stretch
goal of not being harness dependent."

After seeing that round:

> there should be a little space between the glyphs and the text ... the windows shouldn't say left,
> and the time could come right after without a separator. the input and output token groups could
> have their own pills ... the context window doesn't need a percentage while it has the glyph ...
> the git changes could have a pill like the model ... the cache and token windows don't need a
> progress bar ... the explored items look weirdly squashed now. they could overflow their line. the
> reply should be under the very slim progress bar, which i still don't know what shows. the event
> ribbon (what do we even call it?) should sit below that line, the visual separation would help.

Done as: a pie for the context and a battery for each limit, the ribbon under the bar on a closed
turn and under a line below the reply on an open one, and the name "activity ribbon". The slim bar,
asked about twice, became a plain line, the user's choice.

Then, the same evening:

> the prompt and the replies should be more "together" somehow, flow, and the line below the reply
> should be end to end, not partial. the activity ribbon should stand out a bit more, somehow. can
> the space after a glyph by half a monospaced character? ... the boar and horned beast are very
> difficult to make out, perhaps you need to use the ataraxia pixel learnings to draw something
> nicer ... and see how to scale, some turns can cost more ... the times look weird as HHh MMm, the
> space between them is weird, maybe we can live without it, and use a slightly different color for
> the numbers and the units

All done. The reply no longer folds on its own, so a long one is cut short until asked for, the
user's choice. And last:

> in the status lines, the tokens should drop the decimals, it's too much info, and the token window
> info should be in its own pill, just like the context windows and the cache. the first line should
> group by pill: times and money, turns and agents and commands and files and tool calls, git,
> python, node, go, rust etc. this way everything is inside a pill, and we can standardize the text
> colors. all the numerical values not related to git should have the same color. figure out how the
> rest should be for the best experience.

Done (`8d6ddbc` and `fd5995a`).

## Where it stands

Everything asked is built, pushed, loaded in the running app and green in CI. **Next: the user looks
and says what to change.** What the look has settled is in `contributing/session-panel.md`, "How it
looks"; parked product work is in `plans/2026-12-20-herdr-setup-shape-and-maintenance.md`.

The user, 2026-12-20, on the turn creatures: "some of them are very large compared to others", and
of the options chose even steps. They now stand 16, 18, 22, 24, 28, 32 and 38 px tall, held there by
a test. The dollar steps did not change: they fit 135 days of history.

Then: "the dollar amounts should have a green dollar sign. the wall clock time and agent time should
have different glyphs. all time glyphs should have the same color, but not the current dark gray
that doesn't stand out at all, it hsould be muted but noticeable. the glyphs shouldn't have the same
color as the text." Done: `timeColor` and `price` in `views/ui.js`. The cache's glyph keeps its own
colour, which says whether it is warm.

Built but never seen for real, so check it when the chance comes:

- [UNVERIFIED: regex colouring of a long command's patterns, and the stand-in icons without the Nerd
  Font]
- [UNVERIFIED: Rust and Go versions in a real project of either]
- [UNVERIFIED: naming a live session of another agent, or with a local model]
- [UNVERIFIED: dragging a space onto a project header; the panel and sidebar on Linux]

The creature pictures were judged on an off-screen render by a throwaway script that was not kept.
More art work would want that render as an invoke task.

## Recommended direction

- [x] Earlier replies folded under the last one
- [x] A tooltip on the token bar; the sprig level with its time
- [x] Flow operators indented under their statement
- [x] File change bars on one scale, full at 1,000 lines
- [x] Sidebar: the folder name in a muted chip instead of the letter square
- [x] Sidebar: project headers as slim dividers with top and bottom lines
- [x] Turn creatures that grow with what the turn cost
- [x] Status line facts in the timeline; limits on Windows wait for the open question
- [x] Naming looks past short turns, and takes other harnesses
- [x] Header in two rows with Nerd Font glyphs
- [x] Turn header: date, time, cost, then the turn's stats
- [x] Event bar under the reply; file bars in segments
- [x] Explored rows with path chips and regex colouring
- [x] Status line hidden inside Herdr, with a switch
- [x] No Plans tab without the plan-conveyor skill
- [x] Glyph spacing, pills, level glyphs, wrapping patterns, the ribbon under a line
- [x] Reply with its prompt, ribbon band, half-character glyph gap, seven creatures, durations
- [x] Long replies cut short; header pills, one number colour, whole token counts
- [ ] Close out: ask the user what to change, then retire this plan

The turn's share of the 5 hour window is stood in for by its cost at list prices. A closer measure
would be how far the status line's `used_percentage` moved during the turn, which needs the saved
input above, counts other sessions' use too, and moves in whole percents.

## Migrated to

The user, 2026-12-20: "the panel looks good enough now ... we can probably retire the initial plan
now."

- What the panel and the sidebar do: `docs/herdr.md`.
- How it should look, why it is built this way, the cost measure and the long reply:
  `contributing/session-panel.md`.
- What was never seen working: `plans/2026-12-20-herdr-session-panel-remote-and-later.md`.
- Product work: `plans/2026-12-20-herdr-setup-shape-and-maintenance.md`, which already had it.

Not migrated: the step checklist and the quoted rounds of looks, which the code, the two documents
and the commit messages cover.
