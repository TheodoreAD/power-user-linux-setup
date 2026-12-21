// The commands the mod offers, bound to one host and one set of settings. This is the whole surface
// main.js uses: it schedules these and shows what they return, and knows nothing else about saving,
// restoring or naming.

import { ConfigurationError } from "../core/errors.js";
import { loadSettings, SETTINGS_FILE } from "../core/settings.js";
import { listSnapshots } from "./list.js";
import { nameSessions } from "./name-tabs.js";
import { pendingRestore } from "./pending.js";
import { restoreSessions } from "./restore.js";
import { saveSnapshot } from "./save.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */
/** @import { ReadState } from "./transcript-reader.js" */

/**
 * Reads herdr-sessions.json from the app's folder. A missing file means the defaults.
 * @param {Host} host
 * @param {string} appFolder
 * @returns {Promise<Settings>}
 * @throws {ConfigurationError} when the file is not JSON or holds a setting that cannot be used
 */
export async function readSettings(host, appFolder) {
  const text = await host.readText(`${appFolder}/${SETTINGS_FILE}`);
  if (text === null) return loadSettings(undefined, host.platform);
  /** @type {unknown} */
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch (error) {
    throw new ConfigurationError([`${SETTINGS_FILE} is not JSON: ${error instanceof Error ? error.message : error}`], {
      cause: error,
    });
  }
  return loadSettings(parsed, host.platform);
}

/**
 * @param {Host} host
 * @param {Settings} settings
 */
export function createCommands(host, settings) {
  /**
   * What is known of each transcript (how far it was read, whether it was renamed, its newest lines), kept
   * between runs so a long transcript is read once.
   * @type {Map<string, ReadState>}
   */
  const reads = new Map();
  return {
    /** @returns {ReturnType<typeof saveSnapshot>} */
    save: () => saveSnapshot(host, settings),
    /** @param {boolean} force name every session now, not only those due
     * @returns {Promise<string[]>} one line per tab */
    name: (force) => nameSessions(host, settings, reads, { force, dryRun: false }),
    /** @returns {Promise<string[]>} what a restore would do */
    preview: () => restoreSessions(host, settings, { dryRun: true }),
    /** @returns {Promise<string[]>} what the restore did */
    restore: () => restoreSessions(host, settings, { dryRun: false }),
    /** @returns {Promise<number>} what is waiting to be restored, once per boot */
    pending: () => pendingRestore(host, settings, { once: true }),
    /** @returns {Promise<string[]>} */
    list: () => listSnapshots(host, settings),
  };
}
