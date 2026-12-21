// Reading the settings: the `settings` block of the installed mod.json. A file that is missing, cannot be
// read or holds a bad value is reported in the app's log and the defaults are used, so a typo never takes
// the sidebar away.

import { ConfigurationError, SidebarError } from "../core/errors.js";
import { isRecord } from "../core/json.js";
import { DEFAULT_SETTINGS, loadSettings } from "../core/settings.js";

/** @import { Settings } from "../core/settings.js" */
/** @import { Host } from "./host-type.js" */

/** The mod's folder name under `mods/` in the app's folder. */
export const MOD_NAME = "tsukimori-sidebar";

/**
 * @param {Host} host
 * @returns {Promise<Settings>}
 */
export async function readSettings(host) {
  const path = `${host.appHome().replaceAll("\\", "/")}/mods/${MOD_NAME}/mod.json`;
  /** @type {unknown} */
  let raw;
  try {
    const text = await host.readText(path);
    const manifest = text === null ? undefined : JSON.parse(text);
    raw = isRecord(manifest) ? manifest.settings : undefined;
  } catch (error) {
    if (!(error instanceof SyntaxError) && !(error instanceof SidebarError)) throw error;
    host.warn(`settings: ${path} could not be read (${error.message}), so the defaults are used`);
    return DEFAULT_SETTINGS;
  }
  try {
    return loadSettings(raw);
  } catch (error) {
    if (!(error instanceof ConfigurationError)) throw error;
    host.warn(`${error.message}\nthe defaults are used`);
    return DEFAULT_SETTINGS;
  }
}
