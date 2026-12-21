// Worktrees under their main space, and Herdr's own order made to agree. The list shows a linked
// worktree beneath the open main checkout of the same repository; Herdr's order is moved the same way
// (planMoves), so the number keys pick the space the row shows.

/** @import { CheckoutInfo } from "./checkouts.js" */

/**
 * @template S
 * @typedef {object} Row one line of the spaces list
 * @property {S} space
 * @property {number} index the space's place in Herdr's own order, from 0
 * @property {CheckoutInfo | null} git
 * @property {"├─" | "└─" | null} tree set on a worktree nested under its main space
 * @property {number} kids how many worktrees are nested under it
 */

/**
 * Orders spaces so that each linked worktree follows the first main checkout of its repository, in
 * Herdr's order among themselves. A worktree whose repository has no open main space stays where it is.
 * @template S
 * @param {readonly { space: S, git: CheckoutInfo | null }[]} items the spaces in Herdr's order
 * @returns {Row<S>[]}
 */
export function nestRows(items) {
  const list = items.map((item, index) => ({ ...item, index }));
  const mains = new Set(list.filter((row) => row.git !== null && !row.git.linked).map((row) => row.git?.repo));
  const isNested = (/** @type {{ git: CheckoutInfo | null }} */ row) =>
    row.git?.linked === true && mains.has(row.git.repo);
  /** @type {Row<S>[]} */
  const out = [];
  const placed = new Set();
  for (const row of list) {
    if (isNested(row)) continue;
    const first = row.git !== null && !row.git.linked && !placed.has(row.git.repo);
    const kids = first ? list.filter((other) => isNested(other) && other.git?.repo === row.git?.repo) : [];
    out.push({ ...row, tree: null, kids: kids.length });
    if (!first) continue;
    placed.add(row.git?.repo);
    kids.forEach((kid, n) => {
      out.push({ ...kid, tree: n === kids.length - 1 ? "└─" : "├─", kids: 0 });
    });
  }
  return out;
}

/**
 * The `space.move` commands that turn Herdr's order into the list's. The batch is simulated, so each
 * index counts the moves made before it.
 * @param {readonly string[]} order the space ids in Herdr's order
 * @param {readonly string[]} target the ids in the order the list shows
 * @returns {{ id: string, index: number }[]} moves to run in turn; index counts from 1, as `space.move` does
 */
export function planMoves(order, target) {
  const current = [...order];
  /** @type {{ id: string, index: number }[]} */
  const moves = [];
  target.forEach((id, i) => {
    const from = current.indexOf(id);
    if (from === i || from === -1) return;
    moves.push({ id, index: i + 1 });
    current.splice(i, 0, ...current.splice(from, 1));
  });
  return moves;
}

/**
 * @param {string} repo a checkout's `repo` key, `JSON.stringify([machine, common dir])`
 * @returns {string} the repository's folder name
 */
function repoFolderName(repo) {
  const [, dir] = /** @type {[string | null, string]} */ (JSON.parse(repo));
  return (
    dir
      .replace(/\/\.git\/?$/u, "")
      .split("/")
      .pop() ?? ""
  );
}

/**
 * Which main space each space belongs to, for the agents list's "grouped by main space": the open main
 * checkout of the repository, else the repository's folder name.
 * @param {readonly { id: string, name: string, git: CheckoutInfo | null }[]} spaces
 * @returns {Record<string, { key: string, label: string }>}
 */
export function spaceParents(spaces) {
  const known = spaces.filter((space) => space.git !== null);
  /** @type {Record<string, { key: string, label: string }>} */
  const parents = {};
  for (const space of known) {
    const git = space.git;
    if (git === null) continue;
    const main = known.find((other) => other.git?.repo === git.repo && other.git?.linked === false);
    parents[space.id] = { key: git.repo, label: main?.name || repoFolderName(git.repo) };
  }
  return parents;
}

/**
 * @param {unknown} value shared state holding what `spaceParents` published
 * @returns {Record<string, { key: string, label: string }>} the entries that are well formed
 */
export function readParents(value) {
  /** @type {Record<string, { key: string, label: string }>} */
  const found = {};
  if (typeof value !== "object" || value === null || Array.isArray(value)) return found;
  for (const [id, parent] of Object.entries(value)) {
    if (typeof parent !== "object" || parent === null) continue;
    const { key, label } = /** @type {{ key?: unknown, label?: unknown }} */ (parent);
    if (typeof key === "string" && typeof label === "string") found[id] = { key, label };
  }
  return found;
}

/**
 * Where the spaces stand after a drag: the dragged main space and its worktrees move together to the place
 * of the group they were dropped on (before it when going up, after it when going down, as a list does).
 * A worktree cannot be dragged, and a drop on a worktree is a drop on its main space.
 * @param {readonly { space: { id: string }, tree: string | null }[]} rows in the order they are drawn
 * @param {string} dragged a space id
 * @param {string} onto a space id
 * @returns {string[]} every id in the new order; the same order when nothing can move
 */
export function groupOrder(rows, dragged, onto) {
  /** @type {string[][]} */
  const groups = [];
  for (const row of rows) {
    if (row.tree === null || groups.length === 0) groups.push([]);
    groups.at(-1)?.push(row.space.id);
  }
  const from = groups.findIndex((group) => group[0] === dragged);
  const to = groups.findIndex((group) => group.includes(onto));
  if (from === -1 || to === -1 || from === to) return groups.flat();
  const [moving] = groups.splice(from, 1);
  groups.splice(to, 0, moving ?? []);
  return groups.flat();
}
