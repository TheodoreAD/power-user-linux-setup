// List: the saved snapshots, each with what it holds and whether it is from before this boot.

import { summary } from "../core/snapshot.js";
import { readSnapshot, snapshotNames, snapshotsFolder, takenAt } from "./snapshots.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */

/**
 * @param {Host} host
 * @param {Pick<Settings, "stateDir">} settings
 * @returns {Promise<string[]>} the lines to show
 */
export async function listSnapshots(host, settings) {
  const folder = snapshotsFolder(host, settings);
  const names = await snapshotNames(host, folder);
  if (names.length === 0) return [`no snapshots in ${folder}`];
  const { bootMs } = await host.processTable();
  /** @type {string[]} */
  const lines = [];
  for (const name of names) {
    const snap = await readSnapshot(host, `${folder}/${name}`);
    const marker = takenAt(snap) < bootMs ? "  (before this boot)" : "";
    lines.push(`${name}  ${summary(snap)}${marker}`);
  }
  return lines;
}
