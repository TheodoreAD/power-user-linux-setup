// The mod's settings: the `settings` block of the installed mod.json, parsed once into one frozen object
// that is handed down. Every problem is collected and reported together; the caller falls back to the
// defaults and says so, because a typo in a setting must not take the toolbar away.
//
//   { "settings": { "drag": { "delay": "400ms" }, "menu": { "width": 240 } } }
//
// `drag.delay` is how long a press must last before it can drag a button (a number of ms, or "450ms",
// "1s"); `menu.width` is the ⋮ menu's width in px, at least 120. The repo's own mod.json is where they
// are set: `inv herdr.install-mods` copies it over the installed one.

import { ConfigurationError } from "./errors.js";
import { isRecord } from "./json.js";

/** @typedef {Readonly<{ dragDelayMs: number, menuWidth: number }>} Settings */

/** @type {Settings} */
export const DEFAULT_SETTINGS = Object.freeze({ dragDelayMs: 400, menuWidth: 240 });

/** The narrowest the ⋮ menu may be, in px. */
export const MIN_MENU_WIDTH = 120;

const UNITS_MS = { ms: 1, s: 1000, m: 60_000 };

/**
 * @param {unknown} value a number of ms, or text such as "450ms", "1.5s", "2m"
 * @returns {number | undefined} milliseconds, when it is a positive duration; zero would never wait
 */
export function parseDuration(value) {
  if (typeof value === "number") return Number.isFinite(value) && value > 0 ? value : undefined;
  if (typeof value !== "string") return undefined;
  const match = /^\s*(\d+(?:\.\d+)?)\s*(ms|s|m)\s*$/u.exec(value);
  if (match === null) return undefined;
  const unit = UNITS_MS[/** @type {"ms" | "s" | "m"} */ (match[2])];
  const ms = Math.round(Number(match[1]) * unit);
  return ms > 0 ? ms : undefined;
}

/**
 * @param {Record<string, unknown>} given
 * @param {string} group
 * @param {string[]} issues
 * @returns {Record<string, unknown>} the group's object, or none; a group that is not one is an issue
 */
function groupOf(given, group, issues) {
  const value = given[group];
  if (value === undefined) return {};
  if (isRecord(value)) return value;
  issues.push(`"${group}" must be an object`);
  return {};
}

/**
 * @param {unknown} raw the `settings` block of mod.json; undefined or null when there is none
 * @returns {Settings}
 * @throws {ConfigurationError} listing every setting that cannot be used, and every one not known
 */
export function loadSettings(raw) {
  /** @type {string[]} */
  const issues = [];
  const given = raw == null ? {} : raw;
  if (!isRecord(given)) throw new ConfigurationError(['"settings" must be an object']);
  for (const key of Object.keys(given)) {
    if (key !== "drag" && key !== "menu") issues.push(`"${key}" is not a setting`);
  }
  const drag = groupOf(given, "drag", issues);
  const menu = groupOf(given, "menu", issues);
  for (const key of Object.keys(drag)) if (key !== "delay") issues.push(`"drag.${key}" is not a setting`);
  for (const key of Object.keys(menu)) if (key !== "width") issues.push(`"menu.${key}" is not a setting`);

  let dragDelayMs = DEFAULT_SETTINGS.dragDelayMs;
  if (drag.delay !== undefined) {
    const parsed = parseDuration(drag.delay);
    if (parsed === undefined) issues.push('"drag.delay" must be a duration such as 400, "400ms" or "1s"');
    else dragDelayMs = parsed;
  }

  let menuWidth = DEFAULT_SETTINGS.menuWidth;
  if (menu.width !== undefined) {
    if (typeof menu.width === "number" && Number.isInteger(menu.width) && menu.width >= MIN_MENU_WIDTH) {
      menuWidth = menu.width;
    } else issues.push(`"menu.width" must be a whole number of px, at least ${MIN_MENU_WIDTH}`);
  }

  if (issues.length > 0) throw new ConfigurationError(issues);
  return Object.freeze({ dragDelayMs, menuWidth });
}
