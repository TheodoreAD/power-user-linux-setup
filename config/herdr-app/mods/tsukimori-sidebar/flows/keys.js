// The names this mod keeps things under: Herdr's shared values (which other mods can read) and this
// machine's local storage (which nothing else reads). Gathered here so a rename is one edit, and so the
// one place that still reads the upstream mod's projects is easy to find and to delete.

/** The projects the list is cut into, shared so the agents list can group by them. */
export const PROJECTS_KEY = "tsukimori-sidebar.projects";
/** What the upstream mod kept its projects under: read once, never written, so existing projects carry over. */
export const UPSTREAM_PROJECTS_KEY = "better-sidebar.projects";
/** The spaces list's chosen order: "manual" or "recent". */
export const SPACES_SORT_KEY = "tsukimori-sidebar.spaces-sort";
/** The agents list's chosen grouping. */
export const AGENTS_SORT_KEY = "tsukimori-sidebar.agents-sort";
/** The main space of each space, for grouping the agents list. */
export const PARENTS_KEY = "tsukimori-sidebar.space-parents";
/** The colour of each space. Herdr's own menus read this key, so it keeps Herdr's name. */
export const COLOURS_KEY = "space.colors";
/** What panes of mods published as their head icon (read here, written by the mods). */
export const PANE_HEADS_KEY = "pane-heads";
/** The icon each mod published (read here, written by the mods). */
export const MOD_ICONS_KEY = "mod-icons";

/** Local storage: when each tab last changed state. */
export const CHANGES_KEY = "changes";
/** Local storage: when each agent last changed state. */
export const AGENT_CHANGES_KEY = "agent-changes";
/** Local storage: the machines whose group is folded. */
export const FOLDED_MACHINES_KEY = "machines-folded";
/** Local storage: which tab of the `lists` view was last open. */
export const LISTS_TAB_KEY = "lists-tab";
