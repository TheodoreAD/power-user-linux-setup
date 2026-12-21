// The agents list: which agents show, in what order, under which headings, and what each row is called.
// An agent is ranked by how much it needs the person (needs you, done, working, idle) and by the most
// urgent of its sub-agents; pinned agents come first; the rest are listed by priority or gathered by
// space, by main space (a worktree's agents with its main checkout's) or by project.

import { listProjects, projectOf } from "./projects.js";
import { subAgents } from "./terminals.js";

/** @import { ProgramFacts, TerminalFacts, SubAgent } from "./terminals.js" */
/** @import { ProjectState } from "./projects.js" */
/** @import { AgentsSort } from "./settings.js" */

/** @typedef {"blocked" | "done" | "working" | "idle"} Status */

/**
 * @typedef {object} AgentFacts what the list reads of one agent
 * @property {string} address `t7`, or `machine/t7` on another machine
 * @property {string} pane
 * @property {string} space
 * @property {string} space_name
 * @property {string} tab
 * @property {string} tab_name
 * @property {Status} status
 * @property {string} title the terminal's live title
 * @property {number} seq higher is more recent
 * @property {boolean} pinned
 * @property {boolean} focused
 * @property {ProgramFacts} program
 */

/**
 * @typedef {object} TabFacts
 * @property {string} id
 * @property {string} name
 * @property {boolean} named someone named it
 * @property {boolean} settled put away on this screen
 */

/** @typedef {{ id: string, name: string, tabs: readonly TabFacts[] }} SpaceFacts */
/** @typedef {{ pane: string, tab: string, terminal: string | null, focused: boolean, title: string, program: ProgramFacts | null, mod?: string }} PaneFacts */

/** @type {Readonly<Record<string, number>>} */
export const RANK = Object.freeze({ blocked: 4, done: 3, working: 2, idle: 1 });
const SECTION = /** @type {Readonly<Record<number, string>>} */ ({
  4: "Needs you",
  3: "Done",
  2: "Working",
  1: "Idle",
});
const SECTION_STATUS = /** @type {Readonly<Record<number, Status>>} */ ({ 4: "blocked", 3: "done", 2: "working" });

export const AGENT_SORTS = /** @type {const} */ ([
  { id: "priority", label: "Priority", icon: "clock" },
  { id: "space", label: "Grouped by space", icon: "layers" },
  { id: "main-space", label: "Grouped by main space", icon: "git-branch" },
  { id: "project", label: "Grouped by project", icon: "folder" },
]);

/**
 * @param {unknown} id what was chosen, from shared state
 * @param {AgentsSort} fallback
 * @returns {(typeof AGENT_SORTS)[number]}
 */
export function agentSortOf(id, fallback) {
  return (
    AGENT_SORTS.find((sort) => sort.id === id) ?? AGENT_SORTS.find((sort) => sort.id === fallback) ?? AGENT_SORTS[0]
  );
}

/**
 * Drops what an agent puts before its title: a status glyph or spinner and the separator after it
 * ("✦  Working", "⠋ - Thinking"), and Codex's blinking "[ ! ] " mark. Stops at an opening bracket or
 * quote, so a title that starts with one ("[web] login") keeps it.
 * @param {string | null | undefined} text
 * @returns {string}
 */
export function cleanTitle(text) {
  return (text ?? "")
    .replace(/^[^\p{L}\p{N}\p{Ps}\p{Pi}]+/u, "")
    .replace(/^\[ [!.] \] /u, "")
    .trim();
}

/**
 * @param {number} ms how long ago
 * @returns {string} "<1m", "5m", "3h" or "2d"
 */
export function formatAge(ms) {
  const minutes = Math.floor(ms / 60_000);
  if (minutes < 1) return "<1m";
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.floor(minutes / 60);
  return hours < 24 ? `${hours}h` : `${Math.floor(hours / 24)}d`;
}

/**
 * @param {string} status
 * @returns {Status | string} a sub-agent's raw word, an error counting as blocked, and "done" as idle: it
 *   reports to its parent, and the parent's done is the news
 */
function kidWord(status) {
  return status === "error" ? "blocked" : status === "done" ? "idle" : status;
}

/**
 * @param {TerminalFacts} kid
 * @param {ReadonlyMap<string, string>} listed the statuses of the agents `agents()` lists, by address
 * @returns {string}
 */
export function kidStatus(kid, listed) {
  return kidWord(listed.get(kid.address) ?? kid.status ?? "idle");
}

/**
 * The pane that stands for a tab: its agent's, else the focused one, else the first terminal.
 * @param {string} tabId
 * @param {readonly PaneFacts[]} panes
 * @returns {PaneFacts | undefined}
 */
export function leadPane(tabId, panes) {
  const mine = panes.filter((pane) => pane.tab === tabId && pane.terminal !== null);
  return mine.find((pane) => pane.program?.agent === true) ?? mine.find((pane) => pane.focused) ?? mine[0];
}

/**
 * What a tab is called for a row: its own name, unless nobody named it and its terminal has a
 * telling title of its own, which Herdr's tab bar shows as well.
 * @param {{ name: string, named: boolean }} tab
 * @param {{ title: string, terminal: string | null, address?: string, program: ProgramFacts | null } | undefined} lead
 * @returns {string}
 */
export function tabTitle(tab, lead) {
  const program = lead?.program?.name ?? null;
  const live = cleanTitle(lead?.title);
  // cleanTitle would strip a path's leading ~ or /: test the title with only its status glyph gone.
  const path = /^[~/]|^[A-Za-z]:\\/u.test((lead?.title ?? "").replace(/^[^\p{L}\p{N}~/]+/u, ""));
  const telling =
    live !== "" &&
    live !== (lead?.terminal ?? lead?.address) &&
    live !== program &&
    !path &&
    !live.includes("@") &&
    live.toLowerCase() !== lead?.program?.key;
  return (tab.name === program || !tab.named) && telling ? live : tab.name;
}

/**
 * @typedef {object} Group
 * @property {string} id
 * @property {string} label
 * @property {Status | null} status the colour of a priority section's heading
 * @property {AgentFacts[]} members
 */

/**
 * @typedef {object} AgentsView everything one draw of the agents list needs
 * @property {readonly AgentFacts[]} model the agents that get a row of their own
 * @property {readonly AgentFacts[]} list those, pinned first, in the order next-agent follows
 * @property {Group[]} groups the list cut into its headings
 * @property {boolean} byPriority
 * @property {number} count
 * @property {Map<string, TerminalFacts[]>} children live sub-agents by parent address
 * @property {ReadonlyMap<string, string>} listed status by address of the agents `agents()` lists
 * @property {(agent: AgentFacts) => string} label what a row calls an agent
 * @property {Map<string, PaneFacts[]>} panesByTab
 * @property {Map<string, TabFacts>} tabById
 */

/**
 * @typedef {object} AgentsInput
 * @property {readonly AgentFacts[]} agents in Herdr's order
 * @property {ReadonlyMap<string, TerminalFacts[]>} children
 * @property {readonly SpaceFacts[]} spaces
 * @property {readonly PaneFacts[]} panes
 * @property {string} sort an AgentsSort id
 * @property {Readonly<Record<string, { s: string | null, at: number }>>} changes when each agent's state last changed
 * @property {Readonly<Record<string, { key: string, label: string }>>} parents main space of each space
 * @property {ProjectState} projects
 */

/**
 * @param {ReadonlyMap<string, TerminalFacts[]>} children
 * @param {readonly AgentFacts[]} agents
 * @returns {Set<string>} the addresses a sub-agent tree already shows, which get no row of their own
 */
function nestedAddresses(children, agents) {
  return new Set(agents.flatMap((agent) => subAgents(children, agent.address).map((sub) => sub.t.address)));
}

/**
 * @param {AgentsInput} input
 * @returns {AgentsView}
 */
export function buildAgentsView({ agents, children, spaces, panes, sort, changes, parents, projects }) {
  const listed = new Map(agents.map((agent) => [agent.address, agent.status]));
  const nested = nestedAddresses(children, agents);
  // A kept sub-agent (one with a pane) is in agents() too: where a tree shows it, it gets no row, unless pinned.
  const shown = agents.filter((agent) => agent.pinned || !nested.has(agent.address));
  const byPriority = sort === "priority";
  const urgency = new Map(
    shown.map((agent) => [
      agent.address,
      Math.max(
        RANK[agent.status] ?? 0,
        ...subAgents(children, agent.address).map((sub) => RANK[kidStatus(sub.t, listed)] ?? 0),
      ),
    ]),
  );
  const since = (/** @type {AgentFacts} */ agent) => changes[agent.address]?.at ?? 0;
  const ordered = byPriority
    ? shown
        .map((agent, n) => ({ agent, n }))
        .sort(
          (a, b) =>
            (urgency.get(b.agent.address) ?? 0) - (urgency.get(a.agent.address) ?? 0) ||
            since(b.agent) - since(a.agent) ||
            b.agent.seq - a.agent.seq ||
            a.n - b.n,
        )
        .map(({ agent }) => agent)
    : [...shown];
  const pinned = ordered.filter((agent) => agent.pinned);
  const unpinned = ordered.filter((agent) => !agent.pinned);

  /** @type {Map<string, TabFacts>} */
  const tabById = new Map();
  for (const space of spaces) for (const tab of space.tabs) tabById.set(tab.id, tab);
  /** @type {Map<string, PaneFacts[]>} */
  const panesByTab = new Map();
  for (const pane of panes) panesByTab.set(pane.tab, [...(panesByTab.get(pane.tab) ?? []), pane]);
  /** @type {Map<string, number>} */
  const tabCounts = new Map();
  for (const agent of shown) tabCounts.set(agent.tab, (tabCounts.get(agent.tab) ?? 0) + 1);
  const label = (/** @type {AgentFacts} */ agent) => {
    const tab = tabById.get(agent.tab);
    if (tab === undefined) return agent.title || agent.program.name || "";
    const many = (tabCounts.get(tab.id) ?? 0) > 1;
    return tabTitle(
      many ? { ...tab, named: false } : tab,
      many ? { ...agent, terminal: null } : leadPane(tab.id, panesByTab.get(tab.id) ?? []),
    );
  };

  const groupOf = grouping(sort, parents, projects);
  const rest =
    groupOf === null
      ? unpinned
      : gather(
          unpinned,
          groupOf,
          sort === "project" ? listProjects(projects).map((project) => `project-${project.id}`) : [],
        );
  return {
    model: shown,
    list: [...pinned, ...rest],
    groups: makeGroups(pinned, rest, groupOf, byPriority, urgency),
    byPriority,
    count: shown.length,
    children: /** @type {Map<string, TerminalFacts[]>} */ (children),
    listed,
    label,
    panesByTab,
    tabById,
  };
}

/**
 * @param {string} sort
 * @param {Readonly<Record<string, { key: string, label: string }>>} parents
 * @param {ProjectState} projects
 * @returns {((agent: AgentFacts) => { id: string, label: string }) | null} how a sort gathers agents into
 *   groups; null keeps priority's sections
 */
function grouping(sort, parents, projects) {
  if (sort === "space") return (agent) => ({ id: `sp-${agent.space}`, label: agent.space_name || "" });
  if (sort === "main-space") {
    return (agent) => {
      const parent = parents[agent.space];
      return parent === undefined
        ? { id: `sp-${agent.space}`, label: agent.space_name || "" }
        : { id: `repo-${parent.key}`, label: parent.label };
    };
  }
  if (sort === "project") {
    return (agent) => {
      const id = projectOf(projects, agent.space);
      return {
        id: `project-${id}`,
        label: listProjects(projects).find((project) => project.id === id)?.name ?? "Main",
      };
    };
  }
  return null;
}

/**
 * Same group next to each other, so the list reads, and next-agent keys move, in order.
 * @param {readonly AgentFacts[]} list
 * @param {(agent: AgentFacts) => { id: string }} groupOf
 * @param {readonly string[]} firstIds group ids that go first, in this order, when present
 * @returns {AgentFacts[]}
 */
function gather(list, groupOf, firstIds) {
  /** @type {Map<string, AgentFacts[]>} */
  const gathered = new Map();
  for (const agent of list) {
    const { id } = groupOf(agent);
    gathered.set(id, [...(gathered.get(id) ?? []), agent]);
  }
  const rank = (/** @type {string} */ id) => (firstIds.includes(id) ? firstIds.indexOf(id) : firstIds.length);
  const ids = [...gathered.keys()].map((id, n) => ({ id, n })).sort((a, b) => rank(a.id) - rank(b.id) || a.n - b.n);
  return ids.flatMap(({ id }) => gathered.get(id) ?? []);
}

/**
 * Groups in list order: the pinned ones, then spaces (or projects) or priority sections. Agents of one
 * group are next to each other in the list, so neighbours make a group.
 * @param {readonly AgentFacts[]} pinned
 * @param {readonly AgentFacts[]} rest
 * @param {((agent: AgentFacts) => { id: string, label: string }) | null} groupOf
 * @param {boolean} byPriority
 * @param {ReadonlyMap<string, number>} urgency
 * @returns {Group[]}
 */
function makeGroups(pinned, rest, groupOf, byPriority, urgency) {
  /** @type {Group[]} */
  const groups = pinned.length > 0 ? [{ id: "pinned", label: "Pinned", status: null, members: [...pinned] }] : [];
  for (const agent of rest) {
    const rank = urgency.get(agent.address) || RANK.idle || 1;
    const group = groupOf === null ? { id: `sec-${rank}`, label: SECTION[rank] ?? "" } : groupOf(agent);
    const last = groups.at(-1);
    if (last !== undefined && last.id === group.id) last.members.push(agent);
    else groups.push({ ...group, status: byPriority ? (SECTION_STATUS[rank] ?? null) : null, members: [agent] });
  }
  return groups;
}

/**
 * Stamps agents whose state changed. Done and idle count as one: looking at a finished agent turns done
 * into idle, and looking is not the agent doing anything.
 * @param {Readonly<Record<string, { s: string | null, at: number }>>} changes
 * @param {readonly AgentFacts[]} agents
 * @param {number} now epoch ms
 * @returns {{ changes: Readonly<Record<string, { s: string | null, at: number }>>, dirty: boolean }}
 */
export function stampAgentChanges(changes, agents, now) {
  /** @type {Record<string, { s: string | null, at: number }>} */
  const next = { ...changes };
  let dirty = false;
  for (const agent of agents) {
    const state = agent.status === "done" ? "idle" : agent.status;
    if (next[agent.address]?.s === state) continue;
    next[agent.address] = { s: state, at: now };
    dirty = true;
  }
  if (!dirty) return { changes, dirty: false };
  const listed = new Set(agents.map((agent) => agent.address));
  for (const [address, stamp] of Object.entries(next))
    if (!listed.has(address) && now - stamp.at > 30 * 86_400_000) delete next[address];
  return { changes: next, dirty: true };
}

/**
 * What a row is called: its tab's title as Herdr's tab bar shows it, or with `agentName: "title"` the
 * terminal's live title, what the agent says it is doing. Either falls back to the other.
 * @param {AgentFacts} agent
 * @param {string} label the tab's title for the agent
 * @param {"tab" | "title"} nameBy
 * @returns {string}
 */
export function rowName(agent, label, nameBy) {
  const tab = agent.tab_name || label;
  return nameBy === "title" ? cleanTitle(agent.title) || tab : tab;
}

/**
 * @param {readonly SubAgent[]} subs
 * @param {ReadonlyMap<string, string>} listed
 * @returns {string | null} the most urgent state among the sub-agents
 */
export function topSubStatus(subs, listed) {
  /** @type {string | null} */
  let most = null;
  for (const sub of subs) {
    const status = kidStatus(sub.t, listed);
    if ((RANK[status] ?? 0) > (RANK[most ?? ""] ?? 0)) most = status;
  }
  return most;
}

/**
 * @param {readonly { status: string }[]} members
 * @returns {string | null} the most urgent state among a group's agents, shown on a folded header
 */
export function topMemberStatus(members) {
  /** @type {string | null} */
  let most = null;
  for (const agent of members) if ((RANK[agent.status] ?? 0) > (RANK[most ?? ""] ?? 0)) most = agent.status;
  return most;
}
