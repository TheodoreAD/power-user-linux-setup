// Save: record every space, tab and split, and the Claude Code session running in each pane.

import { buildSnapshot, summary } from "../core/snapshot.js";
import { runningClaudeSessions } from "../shared/claude-files.js";
import { formatIso } from "../shared/iso-time.js";
import { readLayoutAndTerminals } from "./herdr-core.js";
import { snapshotsFolder, writeSnapshot } from "./snapshots.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */

/**
 * @typedef {object} SaveResult
 * @property {"saved" | "unchanged" | "empty"} status
 * @property {string} message one line for the status bar and a toast
 */

/**
 * @param {Host} host
 * @param {Pick<Settings, "stateDir">} settings
 * @returns {Promise<SaveResult>}
 */
export async function saveSnapshot(host, settings) {
  const { doc, terminals } = await readLayoutAndTerminals(host);
  const { sessions, parents } = await runningClaudeSessions(host);
  const now = host.now();
  const snap = buildSnapshot(doc, terminals, sessions, parents, formatIso(now, host.utcOffsetMinutes(now)));
  const target = await writeSnapshot(host, snapshotsFolder(host, settings), snap);
  if (target !== undefined) return { status: "saved", message: `saved ${target}: ${summary(snap)}` };
  if (snap.spaces.length === 0) return { status: "empty", message: "no spaces, nothing saved" };
  return { status: "unchanged", message: `unchanged: ${summary(snap)}` };
}
