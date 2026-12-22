---
status: idea
updated: 2026-12-20
---

# The Herdr customization as its own product: repo, base, install, upkeep

## Context

The user, 2026-12-20:

> we want to share this customization, make it something we can create a site for an showcase, make
> it into a product people can enjoy and interact with via github issues. for now i want to share it
> with friends, and it should be easy for them to install. i still don't recall how much it uses
> python, uv, javascript, typescript etc., and it is getting larger, so it should move to its own
> repo. we also have a plan to move it from winconfigs, unless we've already done that. perhaps it
> would be nice to move the commits history with cherry pick to maintain its story, maybe we want to
> make a devlog later. update the pin and adjust what needs adjusting. the prs tab stays and i want
> a lot more things done with it in the coming weeks, but i need to first figure out which project
> will simulate creating a lot of prs, commits, squash, merge, rebase, reviews and so on to have
> data to build on. we are not changing the upstream, we are building our own thing, and what i'd
> like to understand is if the base we are building on is very large, and we shouldn't try to
> replace it because of the maintenance burden for keeping up with herdr, or if it's small and we
> should use whichever part of the code is useful to us, the same for the color
> theme/layour/whatever, i'm going to keep wanting to customize and i need to understand how large
> the problem is, and what languages we use, what quality tools and so on, since i'm a python dev
> and tooling expert, but have little js/ts experience. grill me for more

Also that day: "you may save the statusline to cache, but shouldn't we have something different
powering the herdr setup? the coupling is odd." and "i don't have a problem with us writing rust if
that is better instead of js".

## Settled

- It becomes its own repo and a product: friends first, later a site and issues from others.
- We build our own thing. Upstream contributions maybe later, after the task tracking work in nexus.
- One setup for now, kept decoupled inside: "the point is for people to get the same experience as
  my for the time being and adjust via feedback". Without the forest theme it keeps a stock look:
  "we could keep a stock font, even if custom, with all the normal symbols if we don't load the
  mononoke theme".
- First friends run vanilla Herdr on Windows, WSL and Ubuntu; Mac maybe later. Cross-platform, or
  branches by detected OS.
- Every tab stays: Files, Changes, PRs, Issues, Session, Plans. PRs work is an open item.
- Plans is per folder, not per session, so it becomes its own panel; the timeline is the only
  session view and needs no tabs. Its name may stay "Timeline", though "Session" reads clearer
  beside PRs and Issues.
- A tab whose skill is missing is not shown (Plans without plan-conveyor), with a hint to install
  it.
- Not to look like the Herdr team's: an enhancement on top of Herdr, made for the community.
- The repo can be public, with nothing personal or specific to this machine in it, history included.
- Auto-naming is on by default and makes no churn: "it should be designed in a way that doesn't
  create churn unless the sessions have actually moved since the last time it was computed". A local
  model maybe later, as an option.
- As harness-agnostic as is not too hard: "soon we will onboard github cli and antiravity cli and
  others maybe".
- The munza pin is at `35425e6` (done: `59eed66`). The move out of win-configs was done on
  2026-11-28. The status line scripts save their input for the panel, as an interim.

## The theme, in the user's words

> the mononoke theme should be woven into the whole ide in the end, but we are keeping it light for
> now as we define the major features to avoid churn. the theme is suppposed to have enchanting
> quiet elegance, like walking into the mononoke forest, where there is wonder and quiet and
> harmony, and the stag god may be seen with its luminous horns leaving flora growing from every
> hoof mark on the ground. it should suggest creativity that sparks from harmony and inner peace.
> with pixels, because that's wholesome and heart warming. none of the conflict from mononoke, just
> the nature with its creatures, not the humans.

The art stays original: our own stag spirit, not the film's character. The mod and font keep the
name "mononoke" as the theme's name (see the decision under Open questions); the product is not
marketed by the film's title.

## How large the base is

| **Layer**                       | **Size and language**                                | **Who changes it**               | **Verdict**                                |
| ------------------------------- | ---------------------------------------------------- | -------------------------------- | ------------------------------------------ |
| **Herdr app, core, server**     | Rust, about 8 MB in `herdrdev/herdr-app` and `-core` | vendor, a release every few days | never replace, never fork                  |
| **Mod API**                     | `herdr.d.ts` and `gpui-kit.d.ts`, JavaScript only    | vendor                           | our only contract with them                |
| **Shipped mods, `main`**        | about 9,000 lines of JavaScript                      | vendor, rewritten on start       | use as they are, or clone one to change it |
| **munza mods we use, + Issues** | about 20,000 lines of JavaScript, 1,500 of Go        | two people, quiet since 11-26    | small enough to own                        |
| **Ours**                        | about 3,000 JavaScript, 3,400 Python, 2,100 tests    | us                               | n/a                                        |
| **Themes and layout**           | about 400 lines of JSON                              | us                               | trivial                                    |

Apache-2.0 and MIT both allow copying the upstream mods into our repo with their notices. The sizes
were counted on the afternoon of 2026-12-20; ours has grown since, so recount before quoting it.

A mod's interface can only be JavaScript: the app runs mods in its own JavaScript shell, with no
Node, DOM or WebView. Rust is possible only for helper programs (which `exec` runs) or by forking
the app, which the table rules out. A Rust helper would remove the need for Python and uv on a
friend's machine, at the price of building and publishing binaries per OS.

## Languages and quality tools today

- **Python**: the two helpers (stdlib only, run by `uv run`), invoke tasks, all tests. ruff,
  pyrefly, pytest, C901.
- **JavaScript**: the interface. **No formatter, linter or type check at all.** Behaviour is tested
  by running the mods under node with stand-ins (`tasks/herdr_preview.py`), skipped without node.
- **TypeScript**: none written, and none planned (the user, 2026-12-21: stay with the current
  setup): JSDoc types in plain .js give the same checking with no build step (inv quality.js-check).
  The app drops type declarations and a strict `jsconfig.json` into every mod folder, so
  `tsc --checkJs` works with nothing added. Measured 2026-12-20: session-panel 388 errors, 342 of
  them missing parameter types; 17 with that rule off; Branch PR 185.
- **Go**: Branch PR's helper (upstream), built on install.
- **JSON, patch, text art**: layout, themes, six patches, the creature maps.

## Recommended direction

1. **A new repo** holding all of it, its history carried over with `git filter-repo` from this repo
   and win-configs. filter-repo keeps each commit's message, author and date and drops other files
   from the few mixed commits; cherry-picking would mean resolving those by hand.
2. **Copy the upstream mods in** at the pin, one commit per mod, then our changes as ordinary
   commits. The patches, `_ADDED_PATCHES` and "delete the folder to update" all go. Later upstream
   work is merged from a vendor branch.
3. **A Python installer with uv**: `uvx` from the repo, one command. It checks for the app, copies
   mods, layout and themes, and wires the status collector. Branch PR's helper ships as release
   binaries, so friends need no Go.
4. **Our own status collector** in the product: a small program set as the status line command that
   saves the input and then runs whatever status line the person had. No dependence on anyone's
   status line script.
5. **Tooling for JavaScript**: Biome (format and lint) and `tsc --checkJs` in the gate, types added
   as files are touched.
6. **This repo keeps** `[packages.herdr-app]` and one line that runs the product's installer.

## Next steps

- [x] Session auto-naming, default on (`namer.py` in herdr-sessions)
- [x] No Plans tab where plan-conveyor is missing, with a hint once
- [ ] Split the session panel's helper into a harness adapter (Claude Code) and a neutral model, so
      Copilot CLI, Antigravity CLI and others slot in beside it
- [ ] Plans as its own panel; the timeline without tabs
- [ ] Create the repo and move the history, scanned for personal and machine details
- [ ] Vendor the upstream mods and drop the patches
- [ ] Installer and collector, tried on a clean Windows user, WSL and Ubuntu
- [x] JavaScript gate: `inv js.*` (`tasks/js.py`), in `quality.fix`/`check`/`precommit`. Biome and
      `tsc --checkJs`, pinned by `config/herdr-app/package-lock.json`. The forest mod and `shared/`
      are annotated (JSDoc) and held to `noImplicitAny` by `tsconfig.strict.json`; the rest is
      checked loosely (26 real errors fixed, 654 missing parameter types remain)
- [x] Annotated session-panel and herdr-sessions (2026-12-21): both strict. Left: `additions/`,
      which imports upstream-only files and needs the upstream mods vendored first
- [x] Moved the JS gate into repo-tasks (2026-12-21, v0.11.0): `quality.js-check`/`js-apply`,
      `javascript.install`, the shipped `biome-base.json`. `_extend_quality_gate` is gone from
      `tasks/__init__.py`. [UNVERIFIED: the Node steps in `quality.yml` on a Linux runner]
- [x] The Herdr tab bar repeated the sidebar's tab list: the strip is gone and the bar keeps the +,
      the panel buttons and the window controls (`better-tabs-no-strip.patch`, `tabs: false`)
- [ ] Skills lifecycle: `plans/2026-12-20-replace-npx-skills-with-apm.md`
- [ ] PR traffic sandbox (its own plan), parked: a throwaway repo driven with `gh`; GitHub does not
      let an author approve their own PR, so review states need a second account or a bot

## Open questions

- [DECISION: **repo-tasks evolves before the herdr-tsukimori repo is created** (the user,
  2026-12-21: "we should solve the repo tasks evolutions before building this new repo"). The new
  repo would be its second consumer for JavaScript and would need a per-repo override of the shipped
  configs and a settled mode (pinned dependency or global tool), none of which is decided. The work
  is repo-tasks' own `plans/2026-12-13-ux-pass-on-repo-tasks-the-backbone-of-the-python-repos.md`,
  steps 3 (modes), 4 (overrides, including the unbuilt `.repo-tasks/` base directory) and 8 (prior
  art). The JavaScript gate (v0.11.0, v0.11.1) is the part of it that already landed. Until then the
  repo creation, the filter-repo, the personal-details scan and the upstream-mod vendoring wait; the
  name check on GitHub and the herdr.dev gallery can be done any time.]
- [DECISION: the working name of the product and repo is **herdr-tsukimori** (the user, 2026-12-20,
  from "tsuki no mori", moon forest: "i would have loved moon glade, it's exactly the theme and mood
  i had in mind"). `herdr-forest` was set aside as generic (and "The Forest" is a horror game),
  `herdr-glade` because `Moonglade` is already a Herdr project, `grove` and `copse` because several
  Herdr tools use them. Checked against the awesome-herdr catalog only, not against GitHub or the
  herdr.dev gallery: do that before the repo is created. The user would like more spirits among the
  animals, which the forest has none of; no plan item for it yet.]
- [DECISION: everything that said "mononoke" is now **tsukimori** (the user, 2026-12-20: "we can
  rename everything to tsukimori now"), done the same day: the mod `tsukimori-forest` (its command
  `tsukimori-forest.shake`), the font "Tsukimori Spirits" and its file, the themes `tsukimori` and
  `tsukimori-mist`, and the shared key `tsukimori.spirit-salt`. Before that the user had decided the
  film's name was fine to keep ("isn't mononoke enough of a cultural icon that a non-commercial
  product should worry about it?"; the word is also an ordinary Japanese one for a spirit), and the
  limits stand under the new name: no film imagery, characters or logo in the art, the site or the
  preview. What did not move: the user's own words quoted above, and the mononoke theme plan's name
  (retired 2026-12-21, so only history has it). A machine that had the old names installed keeps
  them until they are deleted by hand; the salt key restarts, so each agent gets one new forest.]

## How others name their repos (surveyed 2026-12-20)

From the awesome-herdr catalog in the research library (about 1,800 repos over its six lists) and
Herdr's own sharing instructions in the app's `defaults/AGENTS.md`:

- **Herdr's own convention is a topic, not a name.** A public repo with the topic `herdr-layout` (a
  layout) or `herdr-mod` (a mod) is listed at herdr.dev/layouts or herdr.dev/mods within the hour.
  It also asks for a `RECIPE.md` (a brief another agent can rebuild the work from) and a
  `preview.png`. Plugins use the topic `herdr-plugin` and a `herdr-plugin.toml`. This product is a
  layout plus mods plus a font plus a theme, so it carries both topics.
- **The repo name starts with `herdr-`** in about four of five cases (1,080 of 1,244 mod repos, 345
  of 456 layout repos). Most of the rest still contain "herdr" (`marherdr`, `kanyerdr`,
  `shepherdr`).
- **Generic names are the commonest single name and say nothing.** `herdr-mods` is the name of 80 of
  the 1,244 mod repos, and `herdr-layouts` of a dozen layout repos; they are personal collections
  named after the folder, which is also why they are hard to tell apart in the gallery.
- **Branded bundles pick one word after the prefix**: `herdr-ranch`, `herdr-corgi`, `herdr-arc`,
  `herdr-kanso`, `herdr-over9k`, `herdr-metro`, `herdr-cockpit`, `herdr-factory`, `herdr-kit`,
  `herdr-toolkit`. A layout is usually named for its look and not for its parts.
- **Themes are rarely their own repo**: about thirty of 456 layout-list repos are colour themes,
  nearly all shipped inside a layout repo beside it.

Shape this points at: `herdr-<one-word-brand>`, the topics above, a `RECIPE.md` and `preview.png`,
the layout keeping its current name (`estro`). The product name must not imply Herdr's makers
published it, which `herdr-<brand>` does in the same way hundreds of others do, so it is the
convention rather than a risk beyond the open item under Unknown.

## Unknown

- Whether Herdr's maintainers mind a redistributed set of mods under the Herdr name; the gallery
  invites sharing, the product name should not imply it is theirs.
- macOS: nothing here has ever run there.

## The tab bar and the sidebar, asked 2026-12-20

The user: "do we need tabs if we have the left hand side outline? they seem redundant." Read from a
screenshot of the running window: the sidebar lists every space's tabs under it, with name, creature
and age, and the tab bar above the terminal repeats the active space's tabs. The bar's row also
carries the panel buttons (Files, Changes, PRs, Issues, Session), because Better Tabs draws both.

- Tabs are redundant while the sidebar is open. They are not when it is collapsed to the rail (`min`
  44 px), where the bar is the only list.
- Dropping them means keeping the row for the buttons, or the panel loses its switcher.
- [DECISION: drop the tabs, keep the buttons. The user, 2026-12-20, picked it from the options.]
- Better Tabs had no such setting, so a patch adds a 	abs: false prop and the layout sets it. Seen
  in the running window. Lost with the strip: drag to reorder, the tab's close button and
  right-click menu.

## Moving the JavaScript gate into repo-tasks, asked 2026-12-21

The user: "what would involve moving the quality gates to repo tasks?" Read from the repo-tasks
checkout (v0.10.0, `src/repo_tasks/quality.py`, `AGENTS.md`, `repo-tasks.toml`); nothing was changed
there, and a change there needs the user's approval.

**What repo-tasks has to gain**

1. A module, `javascript.py` (one module per facility), with `js_check` and `js_apply` tasks in the
   `quality` namespace, added to `quality._CHECKS` and to `fix`'s `pre`, so `check`, `fix` and
   `precommit` carry them for every consumer. Like `shell_check`, they must **no-op cleanly** with
   no JavaScript, so no consumer opts out and none needs Node.
2. A way to find the JavaScript. Declared, not derived: a
   `[javascript] roots = ["config/herdr-app"]` in the consumer's `repo-tasks.toml`.
   `contributing/consumer-sweep.md` there records three derived lists that each assumed a path shape
   some consumer lacked.
3. An install task (`npm ci --ignore-scripts` in each root) and a clear `require_tool`-style message
   when `node_modules` is missing. `inv dev-env.setup` there should call it when roots exist.
4. Shared config, if any: the formatter settings could ship as a canonical `biome-base.json`
   (`configs.pull` already ships ruff, dprint and pytest ones), but `include` globs and the strict
   type list are per repo, so those stay in the consumer.
5. Tests with a fake JS project, a `contributing/` note on why Biome and `tsc` were picked and what
   was rejected, `README.md`, then a release (v0.11.0).

**What this repo then does**: bumps the pin (`pyproject.toml` tag plus
`inv deps.lock --package repo-tasks`), adds `[javascript]` to `repo-tasks.toml`, deletes
`_extend_quality_gate` from `tasks/__init__.py` and the generic tasks from `tasks/js.py`, keeping
only `js.pull-types`, which is Herdr-specific. `quality.yml` still needs its `setup-node` step; a
shared workflow in repo-tasks would need that step made conditional.

**Cost and timing**: about one module of 150 lines, its tests, docs and a release, then one bump per
consumer. The gain is one more repo for free: the planned `herdr-tsukimori` repo has Python and
JavaScript, so it is the second consumer. [DECISION: do the move when that repo is created rather
than before; with one consumer it is a rename. Needs the user's approval to touch repo-tasks.]

**Done 2026-12-21**, sooner than that decision said: the user, "you may work on the repo tasks repo
from here, add the js quality stuff as proposed, including 4." repo-tasks `f792bc5` (module, tests,
shipped config), `f706f38` (`contributing/javascript.md`), released as `v0.11.0` (`00d8cb8`), then
`d7b92d9` as `v0.11.1` (`931bad0`); branch and tags pushed, no GitHub Release made. Here: the pin
and lock are bumped, `[javascript] roots` is declared, `config/herdr-app/biome.json` extends the
pulled `biome-base.json`, `tasks/js.py` keeps only `js.pull-types`, `javascript` is borrowed so
`inv javascript.install` exists, and `quality.yml` calls it. Checked end to end before releasing:
the new step run through the repo-tasks checkout against this repo's real JavaScript (exit 0), and
against a deliberately bad file (exit 1).

- [PITFALL: v0.11.0 wrote `biome-base.json` into **every** consumer's root, JavaScript or not, and
  `configs.diff` called a repo without it behind. The user objected ("other repos shouldn't have the
  js stuff committed if they don't need it"), so v0.11.1 pulls it only where `[javascript] roots` is
  declared; v0.11.0 stays as tagged. This repo is on v0.11.1. Other consumers need nothing on a
  bump.]
- [DEFERRED: the unbuilt design of `.repo-tasks/` holding the shipped base files, with each repo's
  config extending them (repo-tasks `plans/2026-12-13-ux-pass-…`, item 4 "Overrides"). It would move
  `biome-base.json` there and change the path in `config/herdr-app/biome.json`; nothing else.]
- [DEFERRED: `npm audit` beside `deps.audit`, and a JS test runner: neither is in the gate.]

## Own everything, decided 2026-12-21

The user, 2026-12-21: "do the rewrite, let's own everything. we can invest a lot more effort into
polish." This replaces the plan's recommended direction 2 ("copy the upstream mods in at the pin")
with "write them ourselves", in the new repo.

What it replaces, measured 2026-12-21 on the installed copies (non-blank lines, our patches
included): better-files 4,233, Branch PR 4,285 (Go helper 588), better-changes 3,534, better-sidebar
3,185, better-config 1,304, better-tabs 1,288, herdr-issues 919, better-icons 127: about 18,900
lines. The upstream is a month old and AI-built: `munza/herdr-mods` has 138 commits over 26 days,
108 carrying a Claude `Co-Authored-By`, with about 11,000 lines of tests; `herdr-issues` has 10
commits over 5 days. Notes are local (a session scratchpad); the figures above are the evidence.

- [DECISION: **the upstream mods are a specification, not a dependency.** We read their behaviour
  and their tests, write our own, and ship none of their code, so the pins, `_ADDED_PATCHES`, the
  seven `.patch` files and the vendor branch all go. Where a rewrite reproduces something specific
  (their test cases, the highlighter's token rules) the file says so and carries their notice.]
- [DECISION: **per mod, a keep / cut / add list first**, as the upstream's own `AGENTS.md` does
  ("list them as keep / cut / add with a recommendation, and let the maintainer decide before
  building"). The user decides each list; Herdr is "an agent environment, not an IDE" is the filter
  they applied.]
- [DECISION: **order: the two we already patch, then the rest.** better-sidebar and better-tabs
  first (seven patches against them, and they are the product's identity), then Changes, Files, PRs,
  Issues, config and icons. Each rewrite lands only when it passes our tests for the behaviour it
  replaces, with the upstream mod still loadable beside it until then, so no step leaves a machine
  without a panel.]
- [DECISION: **typed from the first line.** Every new file is JSDoc-annotated and listed in
  `tsconfig.strict.json` when it is created, never later. No Go: Branch PR's helper only wraps `gh`,
  and a mod can `exec` it directly.]
- [DECISION, 2026-12-21: **the helpers are ported to JavaScript if the probes allow it, and no
  compiled helper is built unless one of them fails.** The user: "let's try to see if we can do
  everything in javascript, and test whatever you need first." Also: the timeline does not need a
  one-second refresh ("realistically users wouldn't feel the need to watch it like an action
  movie"), so polling can be slow and the probes are judged at that rate. `git`, `gh` and Herdr stay
  as dependencies "for sure"; `glab` may be added as an option later, so nothing may assume GitHub
  only.]
- [DECISION, 2026-12-21: **JavaScript gets conventions of its own**, derived from what the
  high-quality JavaScript community practises and mirroring the Python conventions skills
  (encapsulation, DRY, modularity, testability), written as skills in the `agent-skills` repo (the
  user approved working there) and installed through the usual path, so the rewrite is written to
  them.]

### The Python helpers, and whether Rust makes them go away

Not because Herdr is Rust: a mod runs in Herdr's own JavaScript shell, and nothing in it can call
Rust. Python is here only because we wrote the helpers in it (`session_data.py` 1,205 lines,
`shell_layout.py` 606, `herdr_sessions.py` 540, `namer.py` 221, `sources.py` 96), run through
`uv run` by `exec`. What a helper needs that the mod API's `fs/promises` (`readFile`, `writeFile`,
`readdir` with a name and `isDirectory` only, `exists`, `mkdir`, `unlink`, `rmdir`) does not give:

- **`stat`**: modification time and size (`session_data.py` sorts transcripts by mtime; `namer.py`
  and `sources.py` read mtime and size).
- **Reading from an offset**: the timeline caches a byte offset into a transcript and reads on from
  there; `readFile` returns the whole file, and transcripts are large.
- **The process tree** (`ps`, `sysctl kern.boottime`), which `herdr_sessions.py` uses to find what
  is still running.

So a helper stays, in some language, unless a probe shows `exec` can supply those three portably.
Python needs a Python and uv on a friend's machine; a Rust or Go program is one binary per OS and
nothing to install, at the price of a release pipeline per platform (Windows x64, Linux x64 and
arm64, macOS later) and Windows SmartScreen on an unsigned download. Go is the cheaper of the two to
cross-build; Rust the stricter. Not decided; the user has said they do not mind Rust.

**To settle before choosing:** (1) can a mod read a transcript's tail and its mtime through `exec`
on all three OSes, cheaply enough to do every second? (2) does the shell run a mod's `exec` result
off the UI thread? (3) is a binary's first run acceptable on Windows without signing?

## Migrated to

The plans of TheodoreAD/herdr-tsukimori, kept in the plans store, on 2026-12-22, because the mods
live there now: `product-shape-and-maintenance`, without the section on moving the JavaScript gate
into repo-tasks, which is done and described in that repository's `contributing/javascript.md`.
