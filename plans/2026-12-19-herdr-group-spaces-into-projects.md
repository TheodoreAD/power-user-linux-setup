---
status: idea
updated: 2026-12-19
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
- **A Projects tab** shows the controls to add and remove projects, and to move a space between
  them.
- **Removing a project deletes nothing.** Its spaces go back to the default project.

**How Herdr models this today.** A space has an `id`, a `name` and a `folder`, and the layout
document holds spaces, tabs and splits (`doc.get`, see
`config/herdr-app/mods/herdr-sessions/herdr_sessions.py`). The mod API (`api/herdr.d.ts` in the
`herdr-app` clone, 2026-12-19) offers `space.new`, `space.close`, `space.rename` and `space.move`,
and no project or group field. `herdr-core` was not searched. The sidebar is a mod (Better Sidebar,
from munza/herdr-mods), so any grouping is something a mod draws, and the assignment has to be
stored by the mod.

[PITFALL: space ids are not stable. After a Windows reboot Restore recreates lost spaces with new
ids (2026-12-13 and 2026-12-14). A project assignment keyed by space id would be lost every reboot.
Key it by the space's folder, the way `herdr-sessions` snapshots do, and settle what happens when
two spaces share a folder.]

[UNVERIFIED: that no existing gallery mod already groups spaces. Two entries by name and one-line
description only, not read: "Agent folders" (kiote), named, coloured, collapsible groups of agents,
and "Agent Columns" (elied-dev), user-made agent folders in the left sidebar. Both group agents, not
spaces, as far as their descriptions say.]

## Open questions

[NEEDS CLARIFICATION: where is the assignment stored? Options: a JSON file in the mod's state folder
(`$XDG_STATE_HOME`), keyed by folder; or in Herdr itself if `doc.set` can hold a field on a space
that survives a restart. Check what Herdr keeps in the layout document, and that restore does not
drop an unknown field.]

[NEEDS CLARIFICATION: does this replace Better Sidebar, wrap it, or patch it? The repo already
carries a patch for Better Tabs (`better-tabs-launch-names.patch`), and the layout is Estro's. A new
sidebar mod has to carry everything Better Sidebar draws today (agents, status, git branch).]

[NEEDS CLARIFICATION: does `herdr-sessions` save and restore the project of each space? It should,
since it rebuilds the spaces. If the mod keys by folder it needs nothing, but a project that holds
only a recreated space has to survive too.]

[NEEDS CLARIFICATION: is a project's name all it has, or also a colour and a collapsed state? And
does the focused project follow the focused space?]

[NEEDS CLARIFICATION: how does a space get a project: drag and drop, a menu on the space, or a
command in the palette? The user described the Projects tab only for adding and removing.]

## Recommended direction

1. Read how Better Sidebar draws spaces and agents, and what `doc.get` and `doc.set` allow, before
   choosing between a wrapper and a patch.
2. Look at the two gallery mods above, and any other grouping, for the interaction to copy.
3. Build the assignment store first, a small helper with tests like `session_data.py`: projects and
   `folder -> project`, the default project built in, remove-moves-to-default, stable across
   restores. Cross-platform, standard library only.
4. Then the sidebar change, and the Projects tab with its add and remove controls.
5. Verify with a real reboot: spaces recreated by Restore come back in their projects.

## Related

- `plans/2026-11-25-herdr-session-panel.md`: another panel mod; the right-hand panel and this
  left-hand grouping share the layout work.
- `plans/2026-11-28-herdr-moves-here-from-win-configs.md`, "Restore and spaces that survive a
  reboot": why space ids change.
- Better Tabs' per-space panel memory is keyed by space id too, so it is lost the same way (see the
  open question at the end of `plans/2026-11-25-herdr-session-panel.md`). One folder-keyed store
  could serve both.

[DECISION: the user chose, 2026-12-19, to fix the panel memory together with this plan, with one
folder-keyed store, rather than patching Better Tabs on its own now. Until then the open panel is
forgotten at each reboot. Steps 3 and 4 of the direction above should cover panel memory too.]
