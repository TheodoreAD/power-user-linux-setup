// The snapshot files: which there are, what one holds, and writing a new one.

import { KEEP_SNAPSHOTS, snapshotFileName, snapshotsToPrune, snapshotText, worthWriting } from "../core/snapshot.js";
import { DataError } from "../shared/errors.js";
import { formatStamp, parseIsoInstant } from "../shared/iso-time.js";
import { isRecord } from "../shared/json.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */
/** @import { Snapshot } from "../core/snapshot.js" */

/**
 * @param {Host} host
 * @param {Pick<Settings, "stateDir">} settings
 * @returns {string} the folder this mod keeps its own files in
 */
export function stateFolder(host, settings) {
  return settings.stateDir ?? `${host.home}/.local/state/herdr-sessions`;
}

/**
 * @param {Host} host
 * @param {Pick<Settings, "stateDir">} settings
 * @returns {string}
 */
export function snapshotsFolder(host, settings) {
  return `${stateFolder(host, settings)}/snapshots`;
}

/**
 * The snapshot files, oldest first (their names are the local time they were taken).
 * @param {Host} host
 * @param {string} folder
 * @returns {Promise<string[]>}
 */
export async function snapshotNames(host, folder) {
  return (await host.listDir(folder)).filter((name) => name.endsWith(".json")).sort();
}

/**
 * @param {Host} host
 * @param {string} path
 * @returns {Promise<Snapshot>}
 * @throws {DataError} when the file is missing or is not a snapshot
 */
export async function readSnapshot(host, path) {
  const text = await host.readText(path);
  if (text === null) throw new DataError(`${path} is missing`);
  /** @type {unknown} */
  let found;
  try {
    found = JSON.parse(text);
  } catch (error) {
    throw new DataError(`${path} is not JSON`, { cause: error });
  }
  if (!isRecord(found) || typeof found.taken !== "string" || !Array.isArray(found.spaces)) {
    throw new DataError(`${path} is not a snapshot`);
  }
  return /** @type {Snapshot} */ (found);
}

/**
 * When a snapshot was taken, epoch milliseconds.
 * @param {Snapshot} snap
 * @returns {number}
 * @throws {DataError}
 */
export function takenAt(snap) {
  try {
    return parseIsoInstant(snap.taken);
  } catch (error) {
    throw new DataError(`a snapshot says it was taken at ${JSON.stringify(snap.taken)}`, { cause: error });
  }
}

/**
 * The newest snapshot taken before a boot: the last by name whose time is earlier. Newer ones are
 * read first and only as far as needed.
 * @param {readonly string[]} names every snapshot file name, oldest first
 * @param {(name: string) => Promise<number>} takenOf when that file's snapshot was taken, milliseconds
 * @param {number} bootMs
 * @returns {Promise<string | undefined>} undefined when none was taken before
 */
export async function newestBefore(names, takenOf, bootMs) {
  for (const name of [...names].reverse()) {
    if ((await takenOf(name)) < bootMs) return name;
  }
  return undefined;
}

/**
 * Writes a snapshot unless it has no spaces or matches the newest one, and removes the oldest past the
 * limit.
 * @param {Host} host
 * @param {string} folder
 * @param {Snapshot} snap
 * @param {{ keep?: number }} [options]
 * @returns {Promise<string | undefined>} the file written, or undefined when nothing was
 * @throws {DataError} when the newest snapshot on disk cannot be read: saving stops until it is fixed
 */
export async function writeSnapshot(host, folder, snap, { keep = KEEP_SNAPSHOTS } = {}) {
  const names = await snapshotNames(host, folder);
  const newestName = names.at(-1);
  const newest = newestName === undefined ? undefined : await readSnapshot(host, `${folder}/${newestName}`);
  if (!worthWriting(snap, newest)) return undefined;
  if (!(await host.exists(folder))) await host.makeDir(folder);
  const now = host.now();
  // Local time in the name, for a person reading the folder; `taken` inside carries the offset.
  const target = `${folder}/${snapshotFileName(formatStamp(now, host.utcOffsetMinutes(now)))}`;
  await host.writeText(target, snapshotText(snap), await host.readText(target));
  const after = await snapshotNames(host, folder);
  await host.removeFiles(snapshotsToPrune(after, keep).map((name) => `${folder}/${name}`));
  return target;
}
