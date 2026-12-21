---
status: in-progress
updated: 2026-12-20
---

# Herdr group spaces into projects

A way to group Herdr spaces by project, so that a long list of spaces stops being one mixed pile.

## Context

**The requirement, in the user's words, 2026-12-19:** "we should also have a way of grouping spaces
by projects, currently things are a bit mixed up. one space with all of its agents should belong to
a project. there could be a main/default project if the user doesn't create any, and in that case
the layout could stay two-tiered with spaces and agents combined, and if the user chooses the
projects tab then it shows controls to add or remove projects. removing a project doesn't delete
anything, just puts it back in the main/default project, which is not modifiable in terms of name or
existence."

**What that means as rules**

- **Hierarchy.** A project holds spaces, and a space holds its tabs and agents. A space belongs to
  exactly one project.
- **The default project** always exists, cannot be renamed or removed, and holds every space that
  has no other project.
- **No projects, no change.** While only the default project exists, the sidebar stays as it is:
  spaces with their agents, two tiers.
- **A Projects tab** shows the controls to add and remove projects.
- **Grouped headers** (chosen 2026-12-20): with a second project, the Spaces list has a foldable
  header per project, named only, and a space moves by dragging its row onto a header.
- **Removing a project deletes nothing.** Its spaces go back to the default project.

**How Herdr models this today.** A space has an `id`, a `name` and a `folder`, and the layout
document holds spaces, tabs and splits (`doc.get`, see
`config/herdr-app/mods/herdr-sessions/herdr_sessions.py`). The mod API (`api/herdr.d.ts` in the
`herdr-app` clone, 2026-12-19) offers `space.new`, `space.close`, `space.rename` and `space.move`,
and no project or group field. `herdr-core` stores the layout as a JSON document and checks only its
version and size (`src/api/doc.rs`). The sidebar is a mod (Better Sidebar, from munza/herdr-mods),
so any grouping is something a mod draws, and the assignment has to be stored by the mod.

[PITFALL: space ids are not stable. After a Windows reboot Restore recreates lost spaces with new
ids (2026-12-13 and 2026-12-14). An assignment keyed by space id alone would be lost every reboot,
so it carries the folder too. Two spaces in one folder but different projects cannot be told apart
after a reboot.]

[PITFALL: `inv herdr.install-mods` patches only a copy it has just installed, so trying a changed
Better Sidebar patch means removing the installed `better-sidebar` folder first.]

[UNVERIFIED: that no existing gallery mod already groups spaces. Two entries by name and one-line
description only, not read: "Agent folders" (kiote), named, coloured, collapsible groups of agents,
and "Agent Columns" (elied-dev), user-made agent folders in the left sidebar. Both group agents, not
spaces, as far as their descriptions say.]

## Open questions

[DECISION: In Herdr's shared values (`setShared`, kept in `shared.json`), which every mod can read,
so panel memory can use the same store. Each assignment keeps the space's id and folder: matched by
id, else by folder, because Restore recreates a space under a new id. Not the layout document:
herdr-app does write back fields it does not know (`rest` in `src/model.rs`), but a mod has no call
that sets one, and a space lost at a reboot takes its fields with it. Found in the code, 2026-12-19,
not asked. (decided 2026-12-19)]

The question as it stood: where is the assignment stored? Options: a JSON file in the mod's state
folder (`$XDG_STATE_HOME`), keyed by folder; or in Herdr itself if `doc.set` can hold a field on a
space that survives a restart. Check what Herdr keeps in the layout document, and that restore does
not drop an unknown field.

[DECISION: Patch it, as `better-tabs-launch-names.patch` does for Better Tabs. One mod cannot wrap
another's drawing, and the rows come from `grouped()` in Better Sidebar's `views/spaces.js`, which
already draws foldable headers per machine; the tab bar is in `views/lists.js`. A full copy would
mean carrying all of upstream. Found in the code, 2026-12-19, not asked. (decided 2026-12-19)]

The question as it stood: does this replace Better Sidebar, wrap it, or patch it? The repo already
carries a patch for Better Tabs (`better-tabs-launch-names.patch`), and the layout is Estro's. A new
sidebar mod has to carry everything Better Sidebar draws today (agents, status, git branch).

[DECISION: No change there for the assignment: it lives outside the layout, and the folder fallback
finds a recreated space. `restore_tab` recreates a space from its first terminal's folder, which is
the folder Better Sidebar's `spaceFolder()` reads, so both sides match. Found in the code,
2026-12-19, not asked. (decided 2026-12-19)]

The question as it stood: does `herdr-sessions` save and restore the project of each space? It
should, since it rebuilds the spaces. If the mod keys by folder it needs nothing, but a project that
holds only a recreated space has to survive too.

[DECISION: Grouped headers: every project is a foldable header in the Spaces list with its spaces
and agents under it, and the Projects tab only adds and removes projects. (decided 2026-12-20)]

The question as it stood: once a second project exists, what does the list of spaces look like: all
spaces grouped under project headers, or one project's spaces at a time?

[DECISION: Name only, with a header that folds and remembers whether it is folded. With grouped
headers there is no focused project to follow the focused space. (decided 2026-12-20)]

The question as it stood: is a project's name all it has, or also a colour and a collapsed state?
And does the focused project follow the focused space?

[DECISION: Drag a space row onto a project header. No right-click entry. (decided 2026-12-20)]

The question as it stood: how does a space get a project: drag and drop, a menu on the space, or a
command in the palette? The user described the Projects tab only for adding and removing.

## Built, 2026-12-20

All of the direction below except the reboot, installed on the Windows PC and documented in
`docs/herdr.md`, "Projects in the sidebar".

- No gallery mod had anything to borrow: `elied-dev/herdr-agent-columns` has no folders or grouping,
  and no "Agent folders" mod turned up on GitHub.
- The rules are tested under node (`tests/unit/test_herdr_projects.py`). Both new views were
  rendered by `herdr-app check` on a copy with a project, and broken copies failed it.
- **Not tried:** folding in the running app, a reboot with projects, a remote machine. With other
  machines, project headers sit inside each machine's header; that nesting is untried and not a
  settled choice.
- **Tried by the user, 2026-12-20:** adding a project, dragging a space onto it, moving it back out
  and removing the project all work in the running app, and with no project left the Spaces tab
  shows no Main header.
- **After using it, 2026-12-20,** the user asked for headers that stand out, larger, and for
  renaming; renaming works. A grey fill read as "selected", which is what grey means in that list,
  so headers are tinted with the theme's `done` blue.
- **Next:** the reboot check, after the next restart of the PC: spaces recreated by Restore come
  back in their projects and with their open panel. Retire this plan once that holds.

## Recommended direction

1. Look at the two gallery mods above, and any other grouping, for code or interaction to borrow.
2. The assignment logic first, as its own JavaScript module with no Herdr imports, tested: projects,
   space-to-project by id then folder, the default project built in, remove-moves-to-default. How
   this repo tests JavaScript is to be settled here.
3. The Better Sidebar patch: the Projects tab in `views/lists.js`; project headers in `grouped()`
   and dropping a space on one in `views/spaces.js`. A worktree follows its main space. Unfold a
   project when the shown space is inside it.
4. Panel memory: patch Better Tabs to read the same folder fallback.
5. Verify with `herdr-app check` (it leaves `shared.json` untouched), a screenshot, and a real
   reboot: spaces recreated by Restore come back in their projects.

[DEFERRED: how project headers and machine headers nest. No other machine is added on this PC, so it
matters first on the Linux controller.]

## Related

- The session panel (`contributing/session-panel.md`): another panel mod; the right-hand panel and
  this left-hand grouping share the layout work.
- `plans/2026-11-28-herdr-moves-here-from-win-configs.md`, "Restore and spaces that survive a
  reboot": why space ids change.
- Better Tabs' per-space panel memory was keyed by space id too, so it was lost the same way. It is
  now found by folder as well (`config/herdr-app/patches/better-tabs-panel-memory.patch`), which the
  reboot check above covers.

[DECISION: the user chose, 2026-12-19, to fix the panel memory together with this plan, with one
folder-keyed store, rather than patching Better Tabs on its own now. Until then the open panel is
forgotten at each reboot. Steps 3 and 4 of the direction above should cover panel memory too.]

## Migrated to

Retired 2026-12-21; built 2026-12-20 and then rewritten into `tsukimori-sidebar`.

- **Usage and rationale:** `docs/herdr.md`, "Projects in the sidebar" (grouped headers, drag onto a
  header, kept by space id and folder because Restore recreates a lost space under a new id, the
  default project that cannot be renamed or removed). The store is Herdr's shared state,
  `tsukimori-sidebar.projects`.
- **Open** (the reboot check, folding in the running app, how project and machine headers nest)
  moved to `plans/2026-12-21-herdr-deploy-and-look.md`, "Checks owed from plans retired 2026-12-21".
- **Not migrated:** the decision to patch Better Sidebar and the pitfall about patch context, both
  gone with the patches (`contributing/herdr-keep-cut-add.md`); the gallery-mod survey (nothing to
  borrow, found 2026-12-20).
