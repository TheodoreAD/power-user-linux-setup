// Which project each space belongs to, and how the list is cut into projects. Every function takes the
// stored state and returns it unchanged (the same object) or a new one; nothing here reads Herdr.
//
// The state, kept in Herdr's shared values:
//   projects: [{ id, name }]                         the ones somebody made, in that order
//   assigned: [{ space, machine, folder, project }]  a space outside the default project
//   folded:   [project id]
//
// A space is found by its id, else by its machine and folder: Restore recreates a space lost at a reboot
// under a new id. An entry stays when its space closes, so a new space in that folder joins the same
// project. Main is every space that has no project of its own, and cannot be renamed or removed.

import { isRecord } from "./json.js";

/** @typedef {{ id: string, name: string }} Project */
/** @typedef {{ space: string, machine: string | null, folder: string, project: string }} Assignment */
/** @typedef {Readonly<{ projects: readonly Project[], assigned: readonly Assignment[], folded: readonly string[] }>} ProjectState */
/** @typedef {{ id: string, machine: string | null, folder: string }} SpaceIdentity what is known of a space to follow it */

export const DEFAULT_PROJECT = Object.freeze({ id: "main", name: "Main" });

/**
 * @param {unknown} value
 * @returns {unknown[]}
 */
const listOf = (value) => (Array.isArray(value) ? value : []);

/**
 * @param {Assignment} entry
 * @param {SpaceIdentity} space
 * @returns {boolean} whether the entry was made for a space of that machine and folder
 */
const sameFolder = (entry, space) =>
  space.folder !== "" && entry.folder === space.folder && entry.machine === space.machine;

/**
 * @param {unknown} value what shared state holds, whatever it is
 * @returns {ProjectState} the part of it that is well formed
 */
export function readProjects(value) {
  const given = isRecord(value) ? value : {};
  /** @type {Project[]} */
  const projects = [];
  for (const item of listOf(given.projects)) {
    if (!isRecord(item) || typeof item.id !== "string" || typeof item.name !== "string") continue;
    if (item.id === "" || item.name === "" || item.id === DEFAULT_PROJECT.id) continue;
    projects.push({ id: item.id, name: item.name });
  }
  const ids = new Set(projects.map((project) => project.id));
  /** @type {Assignment[]} */
  const assigned = [];
  for (const item of listOf(given.assigned)) {
    if (!isRecord(item) || typeof item.space !== "string" || typeof item.project !== "string") continue;
    if (item.space === "" || !ids.has(item.project)) continue;
    assigned.push({
      space: item.space,
      machine: typeof item.machine === "string" ? item.machine : null,
      folder: typeof item.folder === "string" ? item.folder : "",
      project: item.project,
    });
  }
  const folded = listOf(given.folded).filter(
    (id) => typeof id === "string" && (id === DEFAULT_PROJECT.id || ids.has(id)),
  );
  return { projects, assigned, folded: /** @type {string[]} */ (folded) };
}

/**
 * @param {ProjectState} state
 * @returns {Project[]} every project, the default first
 */
export const listProjects = (state) => [DEFAULT_PROJECT, ...state.projects];

/**
 * @param {ProjectState} state
 * @param {string} name
 * @param {string | null} [self] the project being renamed, whose own name is free to it
 * @returns {string} why the name cannot be used, or "" when it can
 */
export function nameProblem(state, name, self = null) {
  const wanted = name.trim().toLowerCase();
  if (wanted === "") return "Type a name.";
  return listProjects(state).some((project) => project.id !== self && project.name.toLowerCase() === wanted)
    ? "That project exists."
    : "";
}

/**
 * @param {ProjectState} state
 * @param {string} id
 * @param {string} name
 * @returns {ProjectState}
 */
export function renameProject(state, id, name) {
  if (!state.projects.some((project) => project.id === id) || nameProblem(state, name, id) !== "") return state;
  return {
    ...state,
    projects: state.projects.map((project) => (project.id === id ? { id, name: name.trim() } : project)),
  };
}

/**
 * @param {ProjectState} state
 * @param {string} name
 * @param {string} id a new id, chosen by the caller (from the clock)
 * @returns {ProjectState}
 */
export function addProject(state, name, id) {
  if (
    nameProblem(state, name) !== "" ||
    id === DEFAULT_PROJECT.id ||
    state.projects.some((project) => project.id === id)
  )
    return state;
  return { ...state, projects: [...state.projects, { id, name: name.trim() }] };
}

/**
 * Its spaces fall back to Main; nothing else is touched.
 * @param {ProjectState} state
 * @param {string} id
 * @returns {ProjectState}
 */
export function removeProject(state, id) {
  if (!state.projects.some((project) => project.id === id)) return state;
  return {
    projects: state.projects.filter((project) => project.id !== id),
    assigned: state.assigned.filter((entry) => entry.project !== id),
    folded: state.folded.filter((folded) => folded !== id),
  };
}

/**
 * @param {ProjectState} state
 * @param {string} spaceId
 * @returns {string} the id of the project the space is in
 */
export const projectOf = (state, spaceId) =>
  state.assigned.find((entry) => entry.space === spaceId)?.project ?? DEFAULT_PROJECT.id;

/**
 * @param {ProjectState} state
 * @param {string} id
 * @returns {ProjectState} with the project open
 */
export function unfoldProject(state, id) {
  return state.folded.includes(id) ? { ...state, folded: state.folded.filter((folded) => folded !== id) } : state;
}

/**
 * @param {ProjectState} state
 * @param {string} id
 * @returns {ProjectState} with the project folded if it was open, open if it was folded
 */
export function toggleProject(state, id) {
  return state.folded.includes(id) ? unfoldProject(state, id) : { ...state, folded: [...state.folded, id] };
}

/**
 * Moves a space into a project.
 * @param {ProjectState} state
 * @param {SpaceIdentity} space
 * @param {string} project
 * @param {readonly string[]} open the ids of every open space: an entry left by a closed space in the same
 *   folder would otherwise pull the next one there
 * @returns {ProjectState}
 */
export function assignSpace(state, space, project, open) {
  if (!listProjects(state).some((one) => one.id === project)) return state;
  const live = new Set(open);
  const assigned = state.assigned.filter(
    (entry) => entry.space !== space.id && (live.has(entry.space) || !sameFolder(entry, space)),
  );
  if (project !== DEFAULT_PROJECT.id)
    assigned.push({ space: space.id, machine: space.machine, folder: space.folder, project });
  return { ...state, assigned };
}

/**
 * Brings the entries up to date with the open spaces: the folder of a space that moved, and the new id of
 * a space that came back in the same folder.
 * @param {ProjectState} state
 * @param {readonly SpaceIdentity[]} spaces
 * @returns {ProjectState}
 */
export function reconcileProjects(state, spaces) {
  const open = new Map(spaces.map((space) => [space.id, space]));
  const claimed = new Set(state.assigned.filter((entry) => open.has(entry.space)).map((entry) => entry.space));
  let changed = false;
  const assigned = state.assigned.map((entry) => {
    const own = open.get(entry.space);
    if (own !== undefined) {
      if (own.folder === "" || entry.folder === own.folder) return entry;
      changed = true;
      return { ...entry, folder: own.folder };
    }
    const found = spaces.find((space) => !claimed.has(space.id) && sameFolder(entry, space));
    if (found === undefined) return entry;
    claimed.add(found.id);
    changed = true;
    return { ...entry, space: found.id };
  });
  return changed ? { ...state, assigned } : state;
}

/**
 * @template {{ space: { id: string }, tree: string | null }} R
 * @typedef {object} ProjectGroup
 * @property {Project} project
 * @property {boolean} folded
 * @property {R[]} rows
 */

/**
 * Cuts the rows into one group per project, in the projects' order, once there is a project besides Main.
 * A worktree row follows the main space above it, so it is in that space's project.
 * @template {{ space: { id: string }, tree: string | null }} R
 * @param {readonly R[]} rows
 * @param {ProjectState} state
 * @returns {{ groups: ProjectGroup<R>[], projectOfRow: Record<string, string>, headOfRow: Record<string, string> } | null}
 *   null when there is only Main: the list then has no headers. `headOfRow` is the main space a row is
 *   drawn under, which is the space a drag moves.
 */
export function groupByProject(rows, state) {
  if (state.projects.length === 0) return null;
  const groups = new Map(listProjects(state).map((project) => [project.id, /** @type {R[]} */ ([])]));
  /** @type {Record<string, string>} */
  const projectOfRow = {};
  /** @type {Record<string, string>} */
  const headOfRow = {};
  /** @type {string} */
  let at = DEFAULT_PROJECT.id;
  let head = "";
  for (const row of rows) {
    if (row.tree === null) {
      head = row.space.id;
      at = projectOf(state, head);
    }
    projectOfRow[row.space.id] = at;
    headOfRow[row.space.id] = head === "" ? row.space.id : head;
    groups.get(at)?.push(row);
  }
  return {
    groups: listProjects(state).map((project) => ({
      project,
      folded: state.folded.includes(project.id),
      rows: groups.get(project.id) ?? [],
    })),
    projectOfRow,
    headOfRow,
  };
}
