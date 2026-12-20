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
- We build our own thing. Nothing is offered upstream.
- The PRs tab stays and grows.
- The munza pin is at `35425e6` (done: `59eed66`).
- The move out of win-configs was already done on 2026-11-28 (`cea15ca` there).
- The status line scripts save their input for the panel (done, both OSes), as an interim.

## How large the base is

| **Layer**                       | **Size and language**                                | **Who changes it**               | **Verdict**                                |
| ------------------------------- | ---------------------------------------------------- | -------------------------------- | ------------------------------------------ |
| **Herdr app, core, server**     | Rust, about 8 MB in `herdrdev/herdr-app` and `-core` | vendor, a release every few days | never replace, never fork                  |
| **Mod API**                     | `herdr.d.ts` and `gpui-kit.d.ts`, JavaScript only    | vendor                           | our only contract with them                |
| **Shipped mods, `main`**        | about 9,000 lines of JavaScript                      | vendor, rewritten on start       | use as they are, or clone one to change it |
| **munza mods we use, + Issues** | about 20,000 lines of JavaScript, 1,500 of Go        | two people, quiet since 11-26    | small enough to own                        |
| **Ours**                        | about 3,000 JavaScript, 3,400 Python, 2,100 tests    | us                               | n/a                                        |
| **Themes and layout**           | about 400 lines of JSON                              | us                               | trivial                                    |

Apache-2.0 and MIT both allow copying the upstream mods into our repo with their notices.

A mod's interface can only be JavaScript: the app runs mods in its own JavaScript shell, with no
Node, DOM or WebView. Rust is possible only for helper programs (which `exec` runs) or by forking
the app, which the table rules out. A Rust helper would remove the need for Python and uv on a
friend's machine, at the price of building and publishing binaries per OS.

## Languages and quality tools today

- **Python**: the two helpers (stdlib only, run by `uv run`), invoke tasks, all tests. ruff,
  pyrefly, pytest, C901.
- **JavaScript**: the interface. **No formatter, linter or type check at all.** Behaviour is tested
  by running the mods under node with stand-ins (`tasks/herdr_preview.py`), skipped without node.
- **TypeScript**: none written. The app drops type declarations and a strict `jsconfig.json` into
  every mod folder, so `tsc --checkJs` works with nothing added. Measured 2026-12-20: session-panel
  388 errors, 342 of them missing parameter types; 17 with that rule off; Branch PR 185.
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

- [ ] Answer the open questions
- [ ] Session auto-naming (asked 2026-12-20, default on; research running)
- [ ] Create the repo and move the history
- [ ] Vendor the upstream mods and drop the patches
- [ ] Installer and collector, tried on a clean Windows user and in WSL
- [ ] JavaScript gate
- [ ] PR traffic sandbox (its own plan): a throwaway repo driven with `gh`; GitHub does not let an
      author approve their own PR, so review states need a second account or a bot

## Open questions

- [NEEDS CLARIFICATION: name of the product and repo?]
- [NEEDS CLARIFICATION: public from the start, or private until friends have tried it?]
- [NEEDS CLARIFICATION: what do the friends run: Windows, Linux, macOS? Claude Code only, or Codex
  and others too? Subscription or API?]
- [NEEDS CLARIFICATION: may the product assume your skills (plan-conveyor for the Plans tab), or
  must every tab work without them?]
- [NEEDS CLARIFICATION: how much of the forest theme is the product's identity, and may friends turn
  it off?]
- [NEEDS CLARIFICATION: how often are you prepared to take an app update breaking it?]

## Unknown

- Whether Herdr's maintainers mind a redistributed set of mods under the Herdr name; the gallery
  invites sharing, the product name should not imply it is theirs.
- macOS: nothing here has ever run there.
