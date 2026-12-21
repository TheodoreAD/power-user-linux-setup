// The order of the spaces list. Manual is Herdr's own order, the one dragging changes. Recent puts first
// the space where something last changed state. A main space and its worktrees always move together,
// the worktrees still beneath it; for Recent the group goes by the latest change in any of its spaces.
// Ties keep Herdr's order.

/** @import { Row } from "./worktrees.js" */

export const SPACE_SORTS = /** @type {const} */ ([
  { id: "manual", label: "Manual", icon: "grip-vertical" },
  { id: "recent", label: "Recent", icon: "clock" },
]);

/** What counts as 30 days, in ms: how long a vanished tab's stamp is kept. */
const KEEP_MS = 30 * 86_400_000;

/**
 * @param {unknown} id what was chosen, from shared state
 * @param {"manual" | "recent"} fallback
 * @returns {(typeof SPACE_SORTS)[number]} the sort named, else the fallback's
 */
export function spaceSortOf(id, fallback) {
  return (
    SPACE_SORTS.find((sort) => sort.id === id) ?? SPACE_SORTS.find((sort) => sort.id === fallback) ?? SPACE_SORTS[0]
  );
}

/** @typedef {Readonly<Record<string, { s: string | null, at: number }>>} Changes each tab's last state and when it changed, ms */

/**
 * @typedef {object} TabFacts
 * @property {string} id
 * @property {string | null} status
 * @property {number | null} changed_at Herdr's own stamp: null when nothing has changed since it started
 * @property {number | null} working_since
 */

/**
 * Stamps the tabs whose state changed. "Done" and "idle" count as one state: looking at a space whose
 * agent finished turns done into idle, and looking is not something happening in it. A tab seen for the
 * first time starts at Herdr's own stamp (0 when nothing has changed since it started), not at now.
 * @param {Changes} changes
 * @param {readonly { tabs: readonly TabFacts[] }[]} spaces
 * @param {number} now epoch ms
 * @returns {{ changes: Changes, dirty: boolean }} the same object when nothing changed
 */
export function stampChanges(changes, spaces, now) {
  /** @type {Record<string, { s: string | null, at: number }>} */
  const next = { ...changes };
  const listed = new Set();
  let dirty = false;
  for (const space of spaces) {
    for (const tab of space.tabs) {
      listed.add(tab.id);
      const state = tab.status === "done" ? "idle" : (tab.status ?? null);
      const was = next[tab.id];
      if (was !== undefined && was.s === state) continue;
      next[tab.id] = {
        s: state,
        at: was === undefined ? Math.max(0, tab.changed_at ?? 0, tab.working_since ?? 0) : now,
      };
      dirty = true;
    }
  }
  if (!dirty) return { changes, dirty: false };
  // Gone and old: the list alone is empty right after a start, so a missing tab is dropped only when stale.
  for (const [id, stamp] of Object.entries(next)) if (!listed.has(id) && now - stamp.at > KEEP_MS) delete next[id];
  return { changes: next, dirty: true };
}

/**
 * @param {unknown} value saved state
 * @returns {Changes} the stamps in it that are well formed
 */
export function readChanges(value) {
  if (typeof value !== "object" || value === null || Array.isArray(value)) return {};
  /** @type {Record<string, { s: string | null, at: number }>} */
  const kept = {};
  for (const [id, stamp] of Object.entries(value)) {
    if (typeof stamp !== "object" || stamp === null) continue;
    const { s, at } = /** @type {{ s?: unknown, at?: unknown }} */ (stamp);
    const state = typeof s === "string" ? s : s === null ? null : undefined;
    if (state !== undefined && typeof at === "number" && Number.isFinite(at)) kept[id] = { s: state, at };
  }
  return kept;
}

/**
 * @param {{ tabs: readonly { id: string }[] }} space
 * @param {Changes} changes
 * @returns {number} when something in the space last changed state; 0 when nothing is known
 */
export function sinceOf(space, changes) {
  return Math.max(0, ...space.tabs.map((tab) => changes[tab.id]?.at ?? 0));
}

/**
 * @typedef {object} SortHow
 * @property {"manual" | "recent"} mode
 * @property {Changes} changes
 * @property {boolean} pressed whether a row is held down: the order then holds still, so the row under the
 *   pointer stays the one pressed
 * @property {readonly string[] | null} frozen the order the groups had when the press began
 */

/**
 * @template {{ id: string, tabs: readonly { id: string }[] }} S
 * @param {readonly Row<S>[]} rows in nested order
 * @param {SortHow} how
 * @returns {{ rows: Row<S>[], frozen: string[] | null }} the rows in order, and the order to hold while pressed
 */
export function sortRows(rows, { mode, changes, pressed, frozen }) {
  if (mode === "manual") return { rows: [...rows], frozen: null };
  /** @type {Row<S>[][]} */
  const groups = [];
  for (const row of rows) {
    if (row.tree === null) groups.push([]);
    groups.at(-1)?.push(row);
  }
  const head = (/** @type {Row<S>[]} */ group) => group[0]?.space.id ?? "";
  const position = new Map(groups.map((group, n) => [head(group), n]));
  let keyed;
  if (pressed && frozen !== null) {
    const at = new Map(frozen.map((id, n) => [id, n]));
    keyed = groups.map((group) => ({ group, key: at.get(head(group)) ?? at.size, n: position.get(head(group)) ?? 0 }));
    keyed.sort((a, b) => a.key - b.key || a.n - b.n);
  } else {
    keyed = groups.map((group) => ({
      group,
      key: Math.max(...group.map((row) => sinceOf(row.space, changes))),
      n: position.get(head(group)) ?? 0,
    }));
    keyed.sort((a, b) => b.key - a.key || a.n - b.n);
  }
  return { rows: keyed.flatMap(({ group }) => group), frozen: keyed.map(({ group }) => head(group)) };
}
