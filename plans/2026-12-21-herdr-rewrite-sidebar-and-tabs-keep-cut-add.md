---
status: idea
updated: 2026-12-21
---

# Rewriting better-sidebar and better-tabs: what to keep, cut and add

## Context

The user, 2026-12-21: "do the rewrite, let's own everything. we can invest a lot more effort into
polish." The decision and the order are in `plans/2026-12-20-herdr-setup-shape-and-maintenance.md`
("Own everything"). The upstream's own `AGENTS.md` asks for a keep / cut / add list before building
a mod, with the filter "Herdr is an agent environment, not an IDE": keep what helps a person see
what needs attention, hand it to an agent, check the result, or merge.

This is the list for the two mods we already patch, built from the upstream READMEs (read 2026-12-21
at the pinned commit) and our seven patches. **Every verdict is a recommendation made while the user
was away, not a decision.** Nothing in a "Cut" or "Ask" row is built until the user has seen it.
Items marked **Keep** are what the installed setup does today, so keeping them changes nothing
visible.

How the rewrite is organised, whatever the verdicts: one mod per concern, a pure core (parsing,
grouping, sorting, PR state) apart from the view, every host call (`exec`, `fs`, shared state)
injected so the core is tested on Node, JSDoc-typed and listed in `tsconfig.strict.json` from the
first line, written to the JavaScript conventions skills now being authored in `agent-skills`.

## better-sidebar

| **Feature**                                                                                             | **Verdict**      | **Why**                                                                                                                                          |
| ------------------------------------------------------------------------------------------------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Spaces list: branch beside the name**                                                                 | Keep             | The thing the sidebar is for. Hidden for `main`, `master` and a branch that repeats the name.                                                    |
| **PR badge: icon, number, state colour, Cmd/Ctrl-click opens it, tooltip**                              | Keep             | Needs-attention at a glance. Behind a **forge seam** (one interface, GitHub through `gh` first) so `glab` can slot in later as the user expects. |
| **PR states: Open, Draft, Merged, Closed, Conflicts, Checks failed, Changes requested, Ready**          | Keep             | The colours carry the information. Same eight states, one table.                                                                                 |
| **Several PRs on a branch: newest plus `+N`**                                                           | Keep             | Cheap once PR state is a table.                                                                                                                  |
| **Worktrees nested under their main space**                                                             | Keep             | The user works in worktrees; the number keys must keep Herdr's order.                                                                            |
| **Ahead/behind for the selected space**                                                                 | Keep             | One `git` call, only for the selected row.                                                                                                       |
| **Remote machines: groups with fold, "rebuilt · Connect", `hc machine login` with Copy, the ⚠ warning** | Keep             | The `herdr-remote` skill enrolls Windows and WSL machines; this is how they show.                                                                |
| **Drag to reorder, the plus, right-click menus (Herdr's `menu` mod), colored avatars**                  | Keep             | Already ours or Herdr's; expected behaviour.                                                                                                     |
| **Scroll the selected space into view on keyboard switch**                                              | Keep             | Small, and wrong without it.                                                                                                                     |
| **Sort: Manual, Recent**                                                                                | Keep             | Recent answers "where did something just change".                                                                                                |
| **Sort: Name (A to Z)**                                                                                 | Ask              | Third mode for little use; the user has not asked for it. Recommend cut.                                                                         |
| **Compact rail under 160px**                                                                            | Cut              | The user, 2026-12-21: "let's not worry about the collapsed sidebar, it's not likely anyone would use the theme that way."                        |
| **`branch.<branch>.herdr-pr` git-config override**                                                      | Cut              | Nobody here sets it; re-add on a GitHub issue.                                                                                                   |
| **PR discovery across forks and remotes, 100-PR cap, last-good result kept stale on error**             | Keep, simplified | Keep the fork-safe match and the stale-on-error rule; the cap becomes a constant. Refresh once a minute per checkout, as upstream.               |
| **Agents list: priority and by space**                                                                  | Keep             | Herdr's own, adapted. With pins, sub-agents under their parent, fold.                                                                            |
| **Agents grouped by main space**                                                                        | Keep             | Worktree agents belong with their repo.                                                                                                          |
| **Agents grouped by name prefix (`PR-12`, `INS-4`)**                                                    | Cut              | A ticket-naming convention the user does not use; our own **grouped by project** (patch `better-sidebar-projects`) replaces it.                  |
| **`lists` view: Spaces and Agents under two tabs, tabs of each space as a tree beneath it**             | Keep             | This is what replaced the tab strip.                                                                                                             |
| **`combined` setting (stack instead of tabs)**                                                          | Ask              | One more layout to test. Recommend cut: one shape.                                                                                               |
| **Footer: Settings and Add machine as icons, update dot**                                               | Keep             | Plus the Mod settings icon only if we keep a settings mod (see below).                                                                           |
| **Panel toggle button and Cmd+Shift+B**                                                                 | Keep             | Belongs to the layout.                                                                                                                           |
| **Space names on a faint wash of the space colour** (our `better-sidebar-names`)                        | Keep             | Ours.                                                                                                                                            |
| **Forest spirits as the status mark** (our `better-sidebar-creatures`)                                  | Keep             | Ours; the rewrite takes the spirit module as a dependency rather than patching a view.                                                           |
| **Projects as headers in the list** (our `better-sidebar-projects`)                                     | Keep             | Ours.                                                                                                                                            |
| **Add: a PR badge that works without `gh`** (branch only, "PR unavailable" with the fix)                | Add              | Today an unauthenticated `gh` fails quietly for a friend. One explicit line with the command to run.                                             |
| **Add: forge detection by remote host** (github.com, a GitLab host)                                     | Add              | The seam above made real, so `glab` is a new adapter and not a rewrite.                                                                          |

## better-tabs

The tab strip is already gone (patch `better-tabs-no-strip`, `tabs: false`), because the sidebar's
tree lists every tab. What the mod still draws is the **+**, the panel toolbar and the window
buttons. So the rewrite is a **toolbar** mod, not a tab bar, and is far smaller than the upstream's
1,288 lines.

| **Feature**                                                                                          | **Verdict** | **Why**                                                                                                                                                                                         |
| ---------------------------------------------------------------------------------------------------- | ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **The tab strip: drag to reorder, wrap onto lines, scroll to switch, rename, close, icons, spinner** | Cut         | Removed on 2026-12-21: "do we need tabs if we have the left hand side outline? they seem redundant." The sidebar tree owns tab listing; drag-reorder of tabs moves there if wanted (Ask below). |
| **The +**                                                                                            | Keep        | New tab, where it already sits.                                                                                                                                                                 |
| **Panel buttons (Files, Changes, PRs, Issues, Plans), drag to reorder**                              | Keep        | The right panel's switcher.                                                                                                                                                                     |
| **The ⋮ menu: drop a button on it to hide, pin to bring it back, overflow**                          | Keep        | Needed once Plans is its own panel and the row grows.                                                                                                                                           |
| **Window controls where the system needs them**                                                      | Keep        | Windows has no title bar for a themed window.                                                                                                                                                   |
| **Each space remembers its open panel, by folder as well as id** (our `better-tabs-panel-memory`)    | Keep        | Ours: a space lost at a reboot returns under a new id.                                                                                                                                          |
| **Auto-naming of tabs from the agent's live title, the shell's folder, the program**                 | Cut         | `herdr-sessions` already names tabs from what the session is doing, with a rule against churn. Two namers fight; keep ours.                                                                     |
| **Button definitions by `props.buttons`** (id, action `panel` or `command`, `when`, `group`)         | Keep        | It is how Plans joins the toolbar without touching the mod.                                                                                                                                     |
| **Upgrade notes for 2.x, hooks, mod-tab/overlay/sequence actions**                                   | Cut         | Upstream's history; there is no installed base to upgrade.                                                                                                                                      |
| **Spirit of the agent on the tab** (our `better-tabs-creatures`)                                     | Cut         | It drew on the strip, which is gone.                                                                                                                                                            |
| **Add: drag a tab in the sidebar tree to reorder it**                                                | Ask         | The strip had it. Worth it only if the user misses it; Herdr may already offer reorder.                                                                                                         |
| **Add: a keyboard way to reach every panel button**                                                  | Add         | The toolbar is mouse-only today.                                                                                                                                                                |

### Built: `tsukimori-toolbar` (branch `port-toolbar`, not yet deployed or seen running)

Every Keep row and the one Add row of the table above is built, in
`config/herdr-app/mods/tsukimori-toolbar/` (`docs/herdr.md`, "Tsukimori toolbar", has what it does
and its settings). The layout's `tabs` block loads it, and upstream Better Tabs and its three
patches are removed. The arrangement is saved in Herdr's shared state under
`tsukimori-toolbar.arrangement` as `{ "<layout>": { "order": [ids], "hidden": [ids] } }`.

Not built, and why:

- **Dragging a button back out of the ⋮ menu.** Upstream keeps the drag in shared state with a 15 s
  timeout so one popup can hand it to the bar; the pin on a row does the same job in one click.
- **Per-button palette entries.** A palette entry in `mod.json` is static, so a button defined in
  `props.buttons` cannot add one; every button has the command `tsukimori-toolbar.button:<id>`
  instead, and three generic entries (⋮, next panel, previous panel) are in the palette. No key is
  bound: the user's `keys.json` is not edited.
- **Carrying over the old remembered panels.** Better Tabs kept them in its own local storage; the
  new memory starts empty.
- **The macOS traffic-light inset** is coded (`core/window-controls.js`) but untestable here.
- **Hover-gap retargeting and `fitHeight`** of the upstream: the drop slot comes from the hovered
  button's own bounds and the pointer, so a gap between buttons needs no rule of its own.
- **"Add: drag a tab in the sidebar tree"** is an Ask row and was not built.

Unverified until the app shows it: how a drag feels, the width the bar estimates per button (7 px a
character plus padding, a guess), the theme, and `herdr-app do tsukimori-toolbar.button:files`.

### Built: `tsukimori-sidebar` (branch `port-sidebar-core`, not yet deployed or seen running)

Every Keep, Keep-simplified and Add row of the better-sidebar table is built in
`config/herdr-app/mods/tsukimori-sidebar/` (`docs/herdr.md`, "Tsukimori sidebar", has what it does
and its settings), except the ones listed below. The layout's three sidebar blocks load it; upstream
Better Sidebar, its three patches, `additions/` and `_SIDEBAR_PATCH` are removed, and
`_CREATURE_MODS` is `("better-changes", "tsukimori-sidebar")`, so the deploy copies
`shared/creature.js` into the new mod's `views/`. The forge seam is `core/forge.js` (detection by
remote host) with `flows/forge.js` (the GitHub adapter); a GitLab remote is recognised and has no
adapter yet, so it shows no badge and no noise. Shared state: `tsukimori-sidebar.projects` (the old
`better-sidebar.projects` is read as a fallback and never written), `tsukimori-sidebar.spaces-sort`,
`tsukimori-sidebar.agents-sort`, `tsukimori-sidebar.space-parents`, and `space.colors` for Herdr's
own menus.

Not built, and why:

- **Sort by name and the `combined` setting.** Ask rows, and recommended cut; the `spaces` and
  `agents` views serve a stacked layout if one is ever wanted.
- **Cut rows** (the compact rail, the `herdr-pr` override, name-prefix grouping) are out, as
  decided.
- **The Mod settings icon in the footer.** There is no settings mod yet (see below).
- **The upstream's pins in local storage.** The agents' pins are Herdr's own now (`terminal.pin`);
  nothing is carried over from the old mod's storage, which starts fresh, as the toolbar's did.
- **Right-click menus.** The row has none of its own: the plan took them to be Herdr's `menu` mod's.
  Whether Herdr opens that menu over this mod's rows is not known until the app shows it.
- **Ahead/behind only for the selected space.** It is drawn for every row instead: the reads are
  already made for every checkout, so limiting the badge saved nothing.
- **Upstream's tuning whose reason is not visible**, kept as named constants with the upstream
  values and not explained: the 250 ms tick that looks for new work (`TICK_MS`, `views/lists.js`),
  six git reads at once (`AT_ONCE`), the 15 s fallback re-read, the one-second window after a press
  in which a change of the shown space does not scroll (`CLICK_WINDOW_MS`) and the 10 s git timeout.
  They are measured by nothing here; change them when the running app says so. The `Rail` geometry
  and the one-second retry of `nest()` were not carried over (the rows have fixed heights, and the
  nesting is recomputed on every draw). Added without a row: **grouped by project** for the agents
  list, a **"Unavailable"** placeholder for a machine whose layout cannot be read (upstream would
  offer "New space there", which fails), and a **Projects tab** with add, rename and remove.

Unverified until the app shows it: how any row looks and lines up, the tree lines, the drag onto a
row or a header, the spirit's size beside the text, whether `cx.write_to_clipboard` and
`cx.open_url` act as the declarations say, and `herdr-app do tsukimori-sidebar.toggle-panel`.

## Not decided here, because it decides the shape

- **A settings mod** (upstream's better-config, 1,304 lines, a UI to edit each mod's `settings`
  block). If the rewrite keeps a settings surface, one mod owns it; if not, the footer's Mod
  settings icon goes. Recommend deciding after the first two mods exist, when the settings they
  actually have are known (today: PR status on or off, which agent name to show, git retry, button
  definitions).
- **Where the rewritten mods live**: the new repo, `herdr-tsukimori`, which waits on repo-tasks'
  layering (released as v0.12.0). Until the repo exists they are written in this one under
  `config/herdr-app/mods/`, so the work is not blocked.

## Order of work

1. The port of the Python helpers to JavaScript, if the probes allow it
   (`plans/2026-12-20-herdr-setup-shape-and-maintenance.md`); the sidebar's data layer (git, PR
   state, remote machines) is built on the same host-call seam.
2. The toolbar mod (smallest; settles the conventions on real code). Built, see above.
3. The sidebar: data layer and core first, with tests, then the three views (spaces, agents, lists).
   Built, see above.
4. Remove the upstream copies, the seven patches, `_ADDED_PATCHES` and the pins.

## Migrated to

Retired 2026-12-21; both mods are built and deployed (`tsukimori-toolbar`, `tsukimori-sidebar`).

- **The verdicts and the rows that were cut or not built, with their reasons:**
  `contributing/herdr-keep-cut-add.md` (new, with the undecided settings-mod question). What the
  mods do: `docs/herdr.md`, "Tsukimori toolbar" and "Tsukimori sidebar".
- **Open** (how a drag feels, the bar's width estimate, whether Herdr's `menu` mod opens over this
  mod's rows, the clipboard and `open_url` calls) is the 23-step sheet in
  `plans/2026-12-21-herdr-deploy-and-look.md`.
- **Not migrated:** the build notes of the two branches (`port-toolbar`, `port-sidebar-core`),
  merged long ago, and the order of work (done).
