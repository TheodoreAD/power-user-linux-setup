// The pure functions of the sidebar's core, under the names the case tables call them by. A case's
// arguments are plain JSON, so a function that takes or returns a Map, a Set, a class or a long record
// gets a small adapter here that returns what is worth comparing (the ids of the rows, not the rows).
//
// Nothing in this file imports from Node: the QuickJS runner loads it too.

import { AGENT_SORTS, buildAgentsView, cleanTitle, formatAge, kidStatus, rowName, stampAgentChanges, tabTitle, topMemberStatus, topSubStatus } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/agents.js";
import { branchLabel, checkoutKey, liveBranch, parseCheckout, placeKey, spaceFolder, splitPlaceKey } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/checkouts.js";
import { dealColours, fillOf, readColours, washOf } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/colours.js";
import { ConfigurationError, ForgeError } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/errors.js";
import { detectForge, parseRemoteUrl } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/forge.js";
import { ghFailure, ghStartFailure, listArgs, normaliseGithubPr, parseGhList } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/github.js";
import { findPanel, pixelSize } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/layout-tree.js";
import { agentOrder, isQuiet, planSpacesTab, tabIconOf, treeLines } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/lists.js";
import { isLoading, isRebuilt, loginCommand, machineGroups, parseMachines, readRepairs, reconnectCommands } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/machines.js";
import { describeBadge, describeFailure, describeNotice, entryFailed, entryFound } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/pr-entry.js";
import { selectPullRequests } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/pr-select.js";
import { PR_STATES, prState } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/pr-status.js";
import { addProject, assignSpace, groupByProject, nameProblem, projectOf, readProjects, reconcileProjects, removeProject, renameProject, toggleProject } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/projects.js";
import { stepReveal } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/reveal.js";
import { loadSettings, parseDuration } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/settings.js";
import { readChanges, sinceOf, sortRows, spaceSortOf, stampChanges } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/sorting.js";
import { parseTerminals, liveChildren, subAgents } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/terminals.js";
import { groupOrder, nestRows, planMoves, spaceParents } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/worktrees.js";

/** @import { FunctionTable } from "../golden-runner.js" */

/**
 * @template T
 * @param {() => T} run
 * @returns {T | { error: string }} the answer, or the message of the mod's own error that was thrown
 */
function orError(run) {
  try {
    return run();
  } catch (error) {
    if (error instanceof ForgeError) return /** @type {never} */ ({ error: `${error.kind}: ${error.message}` });
    throw error;
  }
}

/**
 * @param {unknown} raw
 * @returns {{ pullRequests: boolean, agentName: string, gitRetryMs: number, spacesSort: string, agentsSort: string } | { issues: readonly string[] }}
 */
function settingsOrIssues(raw) {
  try {
    const { pullRequests, agentName, gitRetryMs, spacesSort, agentsSort } = loadSettings(raw);
    return { pullRequests, agentName, gitRetryMs, spacesSort, agentsSort };
  } catch (error) {
    if (error instanceof ConfigurationError) return { issues: error.issues };
    throw error;
  }
}

/**
 * A PR with the plain defaults, overridden by what a case says.
 * @param {object} [given]
 * @returns {import("../../../config/herdr-app/mods/tsukimori-sidebar/core/pr-status.js").PullRequest}
 */
const prOf = (given = {}) =>
  /** @type {never} */ ({
  id: "x",
  number: 1,
  title: "t",
  url: "u",
  repository: "o/r",
  state: "open",
  draft: false,
  updatedAt: "",
  headBranch: "b",
  headRepository: "o/r",
  checksFailed: false,
  review: "none",
  merge: "other",
  ...given,
  });

/**
 * @param {readonly { space: { id: string }, tree: string | null }[]} rows
 * @returns {string[]} each row as its space's id, with the tree mark of a nested one
 */
const rowIds = (rows) => rows.map((row) => (row.tree === null ? row.space.id : `${row.tree}${row.space.id}`));

/**
 * @param {readonly { id: string, git: object | null }[]} items spaces in Herdr's order, each with its checkout
 * @param {string[]} [fixed]
 */
function nestIds(items, fixed = []) {
  return rowIds(nestRows(items.map((item) => ({ space: { id: item.id }, git: /** @type {never} */ (item.git) })))).concat(fixed);
}

/**
 * @param {readonly { id: string, git: object | null }[]} items
 * @returns {{ id: string, tree: string | null, kids: number }[]}
 */
function nestDetail(items) {
  return nestRows(items.map((item) => ({ space: { id: item.id }, git: /** @type {never} */ (item.git) }))).map((row) => ({ id: row.space.id, tree: row.tree, kids: row.kids }));
}

/**
 * @param {readonly { id: string, tabs: { id: string }[] }[]} spaces
 * @param {Parameters<typeof sortRows>[1]["changes"]} changes
 * @param {{ mode: "manual" | "recent", pressed?: boolean, frozen?: string[] | null }} how
 * @param {readonly { id: string, tree: "├─" | "└─" | null }[]} order the nested order
 */
function sortedIds(spaces, changes, how, order) {
  const byId = new Map(spaces.map((space) => [space.id, space]));
  const rows = order.map((item, index) => ({ space: /** @type {{ id: string, tabs: { id: string }[] }} */ (byId.get(item.id)), index, git: null, tree: item.tree, kids: 0 }));
  const out = sortRows(rows, { mode: how.mode, changes, pressed: how.pressed ?? false, frozen: how.frozen ?? null });
  return { ids: out.rows.map((row) => row.space.id), frozen: out.frozen };
}

/** @param {readonly unknown[]} raw */
function terminalSummary(raw) {
  return parseTerminals(raw).map((t) => ({ address: t.address, parent: t.parent, live: t.live, program: t.program?.name ?? null, status: t.status }));
}

/**
 * @param {readonly unknown[]} raw terminals
 * @param {string} address
 * @returns {string[]} the live sub-agents of the address, each as its lines then its address
 */
function subAgentLines(raw, address) {
  return subAgents(liveChildren(parseTerminals(raw)), address).map((sub) => `${sub.lines.join("")} ${sub.t.address}`);
}

/**
 * What a case wants to read out of an agents view, as plain data.
 * @param {Parameters<typeof buildAgentsView>[0] & { terminals?: readonly unknown[] }} input
 */
function agentsSummary(input) {
  const { terminals = [], ...rest } = input;
  const view = buildAgentsView({ ...rest, children: liveChildren(parseTerminals(terminals)) });
  return {
    count: view.count,
    list: view.list.map((agent) => agent.address),
    groups: view.groups.map((group) => ({ id: group.id, label: group.label, status: group.status, members: group.members.map((agent) => agent.address) })),
    labels: Object.fromEntries(view.model.map((agent) => [agent.address, view.label(agent)])),
  };
}

/** A blank column is drawn as `·` so a case can tell "indented" from "nothing". @param {string} column */
const shown = (column) => column || "·";

/**
 * @param {Parameters<typeof planSpacesTab>[0]} view
 * @param {Parameters<typeof treeLines>[0]} space
 * @param {{ tree: "├─" | "└─" | null, kids: number }} row
 */
function treeSummary(view, space, row) {
  const plan = planSpacesTab(view);
  return treeLines(space, row, plan).map((line) => ({ what: line.agent?.address ?? `tab ${line.tab?.id}`, lines: line.lines.map(shown).join(""), subLines: line.subLines.map(shown).join("") }));
}

/**
 * @param {Parameters<typeof planSpacesTab>[0]} view
 * @param {readonly { space: Parameters<typeof treeLines>[0] }[]} drawn
 */
function orderOf(view, drawn) {
  return agentOrder(drawn, planSpacesTab(view));
}

/**
 * @param {Parameters<typeof planSpacesTab>[0]} view
 * @param {Parameters<typeof treeLines>[0]} space
 * @param {string | null} shownTab
 */
function quiet(view, space, shownTab) {
  return isQuiet(space, planSpacesTab(view), shownTab);
}

/**
 * @param {Parameters<typeof machineGroups>[0] extends infer I ? Omit<I, "folded" | "shown" | "rows" | "repairs"> & { rows: { space: { id: string, machine: string | null } }[], folded: string[], shown: string[], repairs?: Record<string, never> } : never} input
 */
function groupsSummary(input) {
  const groups = machineGroups({ ...input, repairs: input.repairs ?? {}, folded: new Set(input.folded), shown: new Set(input.shown) });
  return groups.map((group) => ({
    machine: group.machine,
    title: group.header?.title ?? null,
    stateWord: group.header?.stateWord ?? null,
    rebuilt: group.header?.rebuilt ?? false,
    login: group.header?.loginCommand ?? null,
    stopsAtLogout: group.header?.stopsAtLogout ?? false,
    rows: group.rows.map((row) => row.space.id),
    placeholder: group.placeholder,
  }));
}

/**
 * @param {Parameters<typeof groupByProject>[0]} rows
 * @param {unknown} state
 */
function projectGroups(rows, state) {
  const out = groupByProject(rows, readProjects(state));
  if (out === null) return null;
  return { groups: out.groups.map((group) => ({ id: group.project.id, folded: group.folded, rows: group.rows.map((row) => row.space.id) })), projectOfRow: out.projectOfRow, headOfRow: out.headOfRow };
}

/** @type {FunctionTable} */
export const coreFunctions = {
  // settings.js
  parseDuration,
  loadSettings: settingsOrIssues,

  // pr-status.js, github.js, pr-select.js, pr-entry.js
  prStateId: (/** @type {object} */ given) => prState(prOf(given)).id,
  prStateTable: () => Object.values(PR_STATES).map((state) => `${state.id}|${state.label}|${state.icon}|${state.tone}|${state.ready}`),
  normaliseGithubPr,
  parseGhList: (/** @type {string} */ stdout, /** @type {string} */ repo) => orError(() => parseGhList(stdout, repo)),
  ghFailure: (/** @type {{ code: number, stderr: string }} */ result) => `${ghFailure(result).kind}: ${ghFailure(result).message}`,
  ghStartFailure: (/** @type {string} */ message) => `${ghStartFailure(message).kind}: ${ghStartFailure(message).message}`,
  listArgs,
  selectedNumbers: (/** @type {object[]} */ candidates, /** @type {{ branch: string, repositories: string[] }} */ where) =>
    selectPullRequests(candidates.map((one) => prOf(one)), where).map((pr) => pr.number),
  describeBadge: (/** @type {object[]} */ prs, /** @type {string} */ shortcut) => {
    const badge = describeBadge(prs.map((one) => prOf(one)), shortcut);
    return badge === null
      ? null
      : { state: badge.first.state.id, number: badge.first.number, tooltip: badge.first.tooltip, linkTooltip: badge.first.linkTooltip, more: badge.more };
  },
  entryFailed: (/** @type {object | null} */ previous, /** @type {string | null} */ branch, /** @type {{ kind: "failed", message: string }} */ error) =>
    entryFailed(/** @type {never} */ (previous ?? undefined), branch, error),
  entryFound,
  describeFailure: (/** @type {never} */ entry) => describeFailure(entry),
  describeNotice: (/** @type {never} */ entries) => describeNotice(entries),

  // forge.js
  parseRemoteUrl,
  detectForge,

  // checkouts.js
  spaceFolder,
  placeKey,
  splitPlaceKey,
  checkoutKey,
  liveBranch,
  parseCheckout,
  branchLabel,

  // worktrees.js
  nestIds,
  nestDetail,
  planMoves,
  spaceParents,
  groupOrder: (/** @type {readonly { id: string, tree: string | null }[]} */ rows, /** @type {string} */ dragged, /** @type {string} */ onto) =>
    groupOrder(
      rows.map((row) => ({ space: { id: row.id }, tree: row.tree })),
      dragged,
      onto,
    ),

  // sorting.js
  spaceSortOf: (/** @type {unknown} */ id, /** @type {"manual" | "recent"} */ fallback) => spaceSortOf(id, fallback).id,
  stampChanges,
  readChanges,
  sinceOf,
  sortedIds,

  // projects.js
  readProjects,
  nameProblem: (/** @type {unknown} */ state, /** @type {string} */ name, /** @type {string | null} */ self) => nameProblem(readProjects(state), name, self),
  renameProject: (/** @type {unknown} */ state, /** @type {string} */ id, /** @type {string} */ name) => renameProject(readProjects(state), id, name),
  addProject: (/** @type {unknown} */ state, /** @type {string} */ name, /** @type {string} */ id) => addProject(readProjects(state), name, id),
  removeProject: (/** @type {unknown} */ state, /** @type {string} */ id) => removeProject(readProjects(state), id),
  projectOf: (/** @type {unknown} */ state, /** @type {string} */ id) => projectOf(readProjects(state), id),
  toggleProject: (/** @type {unknown} */ state, /** @type {string} */ id) => toggleProject(readProjects(state), id),
  assignSpace: (/** @type {unknown} */ state, /** @type {{ id: string, machine: string | null, folder: string }} */ space, /** @type {string} */ project, /** @type {string[]} */ open) =>
    assignSpace(readProjects(state), space, project, open),
  reconcileProjects: (/** @type {unknown} */ state, /** @type {{ id: string, machine: string | null, folder: string }[]} */ spaces) => reconcileProjects(readProjects(state), spaces),
  projectGroups,

  // machines.js
  parseMachines,
  isRebuilt: (/** @type {never} */ machine) => isRebuilt(machine),
  loginCommand: (/** @type {never} */ machine) => loginCommand(machine),
  reconnectCommands,
  readRepairs,
  isLoading: (/** @type {string | null} */ name, /** @type {never} */ layouts, /** @type {never} */ profiles, /** @type {never} */ spaces, /** @type {string[]} */ shown) => isLoading(name, layouts, profiles, spaces, new Set(shown)),
  groupsSummary,

  // terminals.js and agents.js
  parseTerminals: terminalSummary,
  subAgentLines,
  cleanTitle,
  formatAge,
  tabTitle,
  rowName,
  kidStatus: (/** @type {never} */ kid, /** @type {[string, string][]} */ listed) => kidStatus(kid, new Map(listed)),
  topSubStatus: (/** @type {string[]} */ words) => topSubStatus(words.map((status) => ({ t: /** @type {never} */ ({ address: status, status }), lines: [] })), new Map()),
  topMemberStatus: (/** @type {string[]} */ words) => topMemberStatus(words.map((status) => /** @type {never} */ ({ status }))),
  agentSorts: () => AGENT_SORTS.map((sort) => sort.id),
  agentsSummary,
  stampAgentChanges,

  // lists.js
  treeSummary,
  orderOf,
  quiet,
  tabIconOf,

  // reveal.js
  stepReveal,

  // colours.js
  readColours,
  dealColours,
  fillOf,
  washOf,

  // layout-tree.js
  findPanel,
  pixelSize,
};
