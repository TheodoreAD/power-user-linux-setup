// The Spaces tab of the `lists` view: each space with its tabs beneath it as a tree. A tab that has an
// agent shows as that agent (with its sub-agents), any other tab as itself, a tab put away shows
// nothing. A main space's worktrees come after its own tabs, so its line carries on to them. Pinned
// agents sit in a group above every space. The order the rows are drawn in is the order next-agent follows.

import { isRecord, textOrNull } from "./json.js";

/** @import { AgentFacts, AgentsView, Group, SpaceFacts, PaneFacts, TabFacts } from "./agents.js" */
/** @import { ProgramFacts } from "./terminals.js" */

/**
 * @typedef {object} TabsPlan
 * @property {Group | undefined} pinned the Pinned group, drawn above every space
 * @property {string[]} pinList the pinned agents' addresses, which come first in the order
 * @property {ReadonlyMap<string, AgentFacts[]>} agentsByTab the unpinned agents of each tab, in list order
 * @property {ReadonlySet<string>} hasAgentTab tabs that have an agent, pinned or not
 * @property {ReadonlySet<string>} focusedSpaces spaces holding the focused agent
 */

/**
 * @param {Pick<AgentsView, "groups" | "model">} view
 * @returns {TabsPlan}
 */
export function planSpacesTab(view) {
  const pinned = view.groups.find((group) => group.id === "pinned");
  const pinList = pinned?.members.map((agent) => agent.address) ?? [];
  const pins = new Set(pinList);
  /** @type {Map<string, AgentFacts[]>} */
  const agentsByTab = new Map();
  /** @type {Set<string>} */
  const focusedSpaces = new Set();
  for (const agent of view.model) {
    if (agent.focused) focusedSpaces.add(agent.space);
    if (pins.has(agent.address)) continue;
    agentsByTab.set(agent.tab, [...(agentsByTab.get(agent.tab) ?? []), agent]);
  }
  return { pinned, pinList, agentsByTab, hasAgentTab: new Set(view.model.map((agent) => agent.tab)), focusedSpaces };
}

/**
 * @typedef {object} TreeLine one row beneath a space
 * @property {AgentFacts | null} agent set for a tab that has an agent: the row is the agent's
 * @property {TabFacts | null} tab set for any other tab
 * @property {("├" | "└" | "│" | "")[]} lines the columns in front of it, outermost first: the line that joins a
 * worktree to the next one while that goes on, then a blank column to indent it under its space
 * @property {("├" | "└" | "│" | "")[]} subLines the columns in front of this agent's sub-agent rows, the same
 */

/**
 * @param {SpaceFacts} space
 * @param {{ tree: "├─" | "└─" | null, kids: number }} row
 * @param {TabsPlan} plan
 * @returns {TreeLine[]} the rows beneath a space, in tab order, so rows do not move as their state changes.
 * A session carries no connector of its own: the space's colour wash and one indent say whose it is, and each
 * connector spent 14 px of a 268 px column. The one line that stays is the worktree's, so a session under a
 * worktree that is not the last still draws it passing by.
 */
export function treeLines(space, row, plan) {
  /** @type {{ agent: AgentFacts | null, tab: TabFacts | null }[]} */
  const items = [];
  for (const tab of space.tabs) {
    if (plan.hasAgentTab.has(tab.id))
      for (const agent of plan.agentsByTab.get(tab.id) ?? []) items.push({ agent, tab: null });
    else if (!tab.settled) items.push({ agent: null, tab });
  }
  /** @type {("├" | "└" | "│" | "")[]} */
  const before = row.tree === null ? [] : [row.tree.startsWith("└") ? "" : "│"];
  return items.map((item) => ({ ...item, lines: [...before, ""], subLines: [...before, ""] }));
}

/**
 * @param {readonly { space: SpaceFacts }[]} drawn the rows in the order they are drawn
 * @param {TabsPlan} plan
 * @returns {string[]} the addresses in the order next-agent follows: pinned first, then each space's
 */
export function agentOrder(drawn, plan) {
  return [
    ...plan.pinList,
    ...drawn.flatMap((row) =>
      row.space.tabs.flatMap((tab) =>
        plan.hasAgentTab.has(tab.id) ? (plan.agentsByTab.get(tab.id) ?? []).map((agent) => agent.address) : [],
      ),
    ),
  ];
}

/**
 * One row is lit: a space whose focused agent or tab shows beneath it leaves it to that row.
 * @param {SpaceFacts} space
 * @param {TabsPlan} plan
 * @param {string | null | undefined} shownTab the tab the focused terminal is in
 * @returns {boolean} whether the space's own row stays unlit
 */
export function isQuiet(space, plan, shownTab) {
  return (
    plan.focusedSpaces.has(space.id) || space.tabs.some((tab) => tab.id === shownTab && !plan.hasAgentTab.has(tab.id))
  );
}

/** @typedef {{ icon: string, tint: boolean }} TabIcon */

/**
 * The picture of a tab with no agent: its program's icon, else what a mod pane in it published (its own
 * head, in colour when it says so, or the mod's icon), else none.
 * @param {ProgramFacts | null | undefined} program the lead pane's program
 * @param {readonly PaneFacts[]} tabPanes
 * @param {unknown} heads shared `pane-heads`: `{ [pane]: { icon, color } }`
 * @param {unknown} modIcons shared `mod-icons`: `{ [mod]: icon }`
 * @returns {TabIcon | null}
 */
export function tabIconOf(program, tabPanes, heads, modIcons) {
  if (program?.icon) return { icon: program.icon, tint: program.tint };
  const mods = tabPanes.filter((pane) => pane.mod !== undefined);
  const headsByPane = isRecord(heads) ? heads : {};
  const withHead = mods.find(
    (pane) =>
      isRecord(headsByPane[pane.pane]) &&
      textOrNull(/** @type {Record<string, unknown>} */ (headsByPane[pane.pane]).icon) !== null,
  );
  const head = withHead === undefined ? undefined : headsByPane[withHead.pane];
  if (isRecord(head)) {
    const icon = textOrNull(head.icon);
    return icon === null ? null : { icon, tint: !head.color };
  }
  const first = mods[0]?.mod;
  const published = first !== undefined && isRecord(modIcons) ? textOrNull(modIcons[first]) : null;
  return published === null ? null : { icon: published, tint: true };
}
