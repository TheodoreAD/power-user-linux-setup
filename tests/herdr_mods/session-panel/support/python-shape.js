// The session panel's goldens are what the Python helper returned. The port keeps that parse and adds
// fields of its own that belong to reading, not to parsing: a line cursor beside the byte offset, where
// each call and a subagent's report sit, whether herdr-core refused the file as too large, how long a subagent has been quiet, and a cache version bumped
// for them. These two functions show a parse and a stamp the way the Python had them, so a golden still
// says what the parse is; flows/transcripts.js has its own tests for the cursor (flows.test.js).

import { CACHE_VERSION } from "../../../../config/herdr-app/mods/session-panel/core/turns.js";

/** The cache version the Python wrote, which the goldens carry. */
export const PYTHON_CACHE_VERSION = 13;

/**
 * @template {{ version?: number, lines?: number, big?: boolean, quiet?: number, call_at?: unknown, report?: unknown, agents?: Record<string, unknown> }} T
 * @param {T} parsed a session state, or a subagent's
 * @returns {Omit<T, "lines" | "big" | "quiet" | "call_at" | "report">}
 */
export function asPython(parsed) {
  const { lines: _lines, big: _big, quiet: _quiet, call_at: _callAt, report: _report, ...rest } = parsed;
  if (rest.version !== undefined) rest.version = PYTHON_CACHE_VERSION;
  if (rest.agents) {
    rest.agents = Object.fromEntries(Object.entries(rest.agents).map(([name, agent]) => [name, asPython(/** @type {object} */ (agent))]));
  }
  return rest;
}

/**
 * @param {string} stamp what `stampOf` made, which starts with the cache version
 * @returns {string} the same, with the Python's version
 */
export function pythonStamp(stamp) {
  return stamp.replace(/^\d+:/u, `${PYTHON_CACHE_VERSION}:`);
}

/**
 * @param {string} stamp a stamp a golden sends in, which starts with the Python's version
 * @returns {string} the same, with the version the port stamps
 */
export function portStamp(stamp) {
  return stamp.replace(/^\d+:/u, `${CACHE_VERSION}:`);
}
