// A snapshot is a copy of Herdr's layout kept outside Herdr: every space, tab and split, and the
// Claude Code session running in each pane. This builds one from herdr-core's replies, decides
// whether it is worth writing, and says in a line what it holds.

import { getOr, isRecord, sameJson } from "../shared/json.js";
import { descendsFrom } from "../shared/process-tree.js";

/** @import { ClaudeSession } from "../shared/process-tree.js" */

export const KEEP_SNAPSHOTS = 500;

/**
 * @typedef {object} Terminal one of herdr-core's `terminal.list` entries, with the fields this mod reads
 * @property {string} address
 * @property {string} [state] "live" for a running terminal
 * @property {number | string | null} [pid]
 * @property {string[] | null} [argv]
 * @property {string | null} [cwd]
 * @property {string | null} [title]
 * @property {{ cwd?: string | null } | null} [foreground]
 * @property {{ app?: string | null, state?: string | null } | null} [status]
 * @property {number | null} [status_ms]
 * @property {number | string | null} [turn]
 */

/**
 * @typedef {object} PaneEntry
 * @property {string | null} id
 * @property {string} direction the split that made it: "right" or "down"
 * @property {Record<string, unknown>} content
 */

/**
 * @typedef {Record<string, unknown>} SnapshotPane a pane as saved: direction, then a terminal or a mod
 * @typedef {{ id: unknown, name: unknown, panes: SnapshotPane[] }} SnapshotTab
 * @typedef {{ id: unknown, name: unknown, folder: unknown, tabs: SnapshotTab[] }} SnapshotSpace
 * @typedef {{ taken: string, doc_version: unknown, spaces: SnapshotSpace[] }} Snapshot
 */

/**
 * Flattens a tab's split tree into panes in order, each with the split that made it.
 * @param {Record<string, unknown>} node
 * @returns {PaneEntry[]}
 */
export function paneEntries(node) {
  /** @type {PaneEntry[]} */
  const panes = [];
  /**
   * @param {Record<string, unknown>} n
   * @param {string} direction
   */
  const walk = (n, direction) => {
    if (n.type === "block") {
      panes.push({
        id: typeof n.id === "string" ? n.id : null,
        direction,
        content: isRecord(n.content) ? n.content : {},
      });
      return;
    }
    const childDirection = n.type === "column" ? "down" : "right";
    const children = Array.isArray(n.children) ? n.children : [];
    children.forEach((child, i) => {
      if (isRecord(child)) walk(child, i === 0 ? direction : childDirection);
    });
  };
  walk(node, "right");
  return panes;
}

/**
 * The snapshot for one layout document, its terminals, and the running Claude sessions.
 * @param {{ version?: unknown, value?: { spaces?: unknown } | null }} doc herdr-core's `doc.get` reply
 * @param {readonly Terminal[]} terminals
 * @param {readonly ClaudeSession[]} claude
 * @param {ReadonlyMap<number, number>} parents the process table
 * @param {string} taken when, as `formatIso` writes it
 * @returns {Snapshot}
 */
export function buildSnapshot(doc, terminals, claude, parents, taken) {
  const live = new Map(terminals.filter((t) => t.state === "live").map((t) => [t.address, t]));

  /**
   * @param {Record<string, unknown>} content
   * @returns {SnapshotPane}
   */
  const describe = (content) => {
    if (!Object.hasOwn(content, "terminal")) return { mod: content };
    const address = content.terminal;
    const t = typeof address === "string" ? live.get(address) : undefined;
    if (t === undefined) return { terminal: address, live: false };
    /** @type {SnapshotPane} */
    const pane = {
      terminal: t.address,
      live: true,
      argv: t.argv ?? null,
      cwd: (t.foreground?.cwd || t.cwd) ?? null,
      title: t.title ?? null,
    };
    const mine = claude.filter((s) => t.pid && descendsFrom(Number(s.pid), Number(t.pid), parents));
    const latest = mine.reduce((best, s) => ((s.updatedAt ?? 0) > (best.updatedAt ?? 0) ? s : best), mine[0]);
    if (latest) pane.claude = { session: latest.sessionId, cwd: latest.cwd ?? null, name: latest.name ?? null };
    return pane;
  };

  const rawSpaces = isRecord(doc.value) && Array.isArray(doc.value.spaces) ? doc.value.spaces : [];
  /** @type {SnapshotSpace[]} */
  const spaces = [];
  for (const sp of rawSpaces) {
    if (!isRecord(sp)) continue;
    /** @type {SnapshotTab[]} */
    const tabs = [];
    for (const tab of Array.isArray(sp.tabs) ? sp.tabs : []) {
      if (!isRecord(tab)) continue;
      tabs.push({
        id: tab.id ?? null,
        name: getOr(tab, "name", ""),
        panes: paneEntries(isRecord(tab.root) ? tab.root : {}).map((p) => ({
          direction: p.direction,
          ...describe(p.content),
        })),
      });
    }
    spaces.push({ id: sp.id ?? null, name: getOr(sp, "name", ""), folder: sp.folder ?? null, tabs });
  }
  return { taken, doc_version: doc.version ?? null, spaces };
}

/**
 * What has to differ for a snapshot to be worth writing. Terminal titles are left out: Claude Code
 * retitles its terminal as it works, which would write a snapshot every tick.
 * @param {{ spaces: readonly Record<string, unknown>[] }} snap
 * @returns {Record<string, unknown>[]}
 */
export function comparable(snap) {
  return snap.spaces.map((space) => ({
    ...space,
    tabs: /** @type {Record<string, unknown>[]} */ (Array.isArray(space.tabs) ? space.tabs : []).map((tab) => ({
      ...tab,
      panes: /** @type {Record<string, unknown>[]} */ (Array.isArray(tab.panes) ? tab.panes : []).map((pane) => {
        const { title: _title, ...rest } = pane;
        return rest;
      }),
    })),
  }));
}

/**
 * Whether a snapshot is worth writing: it has spaces, and it differs from the newest one saved.
 * @param {Snapshot} snap
 * @param {{ spaces: readonly Record<string, unknown>[] } | undefined} newest the latest snapshot on disk, if any
 * @returns {boolean}
 */
export function worthWriting(snap, newest) {
  if (snap.spaces.length === 0) return false;
  return newest === undefined || !sameJson(comparable(newest), comparable(snap));
}

/**
 * The file a snapshot is written to.
 * @param {string} stamp the local time as `formatStamp` writes it
 * @returns {string}
 */
export function snapshotFileName(stamp) {
  return `${stamp}.json`;
}

/**
 * What to remove once a new snapshot is written: the oldest, past the limit.
 * @param {readonly string[]} names every snapshot file, oldest first
 * @param {number} keep
 * @returns {string[]}
 */
export function snapshotsToPrune(names, keep) {
  return names.slice(0, Math.max(0, names.length - keep));
}

/**
 * A snapshot as written to disk.
 * @param {Snapshot} snap
 * @returns {string}
 */
export function snapshotText(snap) {
  return JSON.stringify(snap, null, 2);
}

/**
 * @param {{ spaces: readonly { tabs?: readonly { panes?: readonly Record<string, unknown>[] }[] }[] }} snap
 * @returns {string} for example `2 spaces, 3 tabs, 1 Claude sessions`
 */
export function summary(snap) {
  const tabs = snap.spaces.flatMap((space) => space.tabs ?? []);
  const sessions = tabs.flatMap((tab) => tab.panes ?? []).filter((pane) => pane.claude);
  return `${snap.spaces.length} spaces, ${tabs.length} tabs, ${sessions.length} Claude sessions`;
}

/**
 * Every Claude session a snapshot holds a pane for.
 * @param {{ spaces: readonly { tabs?: readonly { panes?: readonly Record<string, unknown>[] }[] }[] }} snap
 * @returns {string[]}
 */
export function savedSessionIds(snap) {
  return snap.spaces
    .flatMap((space) => space.tabs ?? [])
    .flatMap((tab) => tab.panes ?? [])
    .flatMap((pane) => (isRecord(pane.claude) && typeof pane.claude.session === "string" ? [pane.claude.session] : []));
}
