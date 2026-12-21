// What the status line shows of a session: its model, how full its context is, what it cost, the limits
// of the account, the git branch of its folder and the versions of the toolchains the folder uses.
// Everything here is a function of text that something else read (git's answer, a saved status line
// input, a project file), so it is tested as one.

import { isRecord } from "../shared/json.js";
import { SPACE_CLASS, splitTextLines, splitWords } from "../shared/text.js";
import { modelName, tokenCounts } from "./present.js";
import { asRecord, isNumber, numeric, or, pyRound, pyStr, truthy } from "./python.js";

/** @import { Json, SessionState } from "./types.js" */

/**
 * A toolchain shown in the header: the files that say a folder uses it, and what prints its version.
 * @type {readonly { name: string, markers: readonly string[], command: readonly string[] }[]}
 */
export const TOOLCHAINS = [
  { name: "node", markers: ["package.json", ".nvmrc", ".node-version"], command: ["node", "--version"] },
  { name: "rust", markers: ["Cargo.toml"], command: ["rustc", "--version"] },
  { name: "go", markers: ["go.mod"], command: ["go", "version"] },
];

const SPACE = `[${SPACE_CLASS}]`;
// `^` is the start of a line only after a `\n`, as in Python, not after a lone `\r` or U+2028.
const VENV_VERSION = new RegExp(`(?<![^\\n])${SPACE}*version(?:_info)?${SPACE}*=${SPACE}*(\\p{Nd}+\\.\\p{Nd}+)`, "u");
const VERSION = /\p{Nd}+\.\p{Nd}+(?:\.\p{Nd}+)?/u;

/**
 * @param {string} text a number as `git status` writes it, with a sign
 * @returns {number} its size
 */
function magnitude(text) {
  return /^[+-]?\d+$/u.test(text) ? Math.abs(Number(text)) : 0;
}

/**
 * The branch, how far ahead and behind and how much is changed, from `git status --porcelain=v2
 * --branch` and, when something is changed, `git diff --shortstat HEAD`.
 * @param {string} status
 * @param {string} stat
 * @returns {Json}
 */
export function gitFacts(status, stat) {
  if (status === "") return {};
  const lines = splitTextLines(status);
  const headLine = lines.find((line) => line.startsWith("# branch.head "));
  const head = headLine === undefined ? "" : headLine.split(" ").slice(2).join(" ");
  let ahead = 0;
  let behind = 0;
  const ab = lines.find((line) => line.startsWith("# branch.ab ")) ?? "";
  if (ab !== "") [ahead, behind] = splitWords(ab).slice(2, 4).map(magnitude);
  const dirty = lines.filter((line) => !line.startsWith("#")).length;
  const shortstat = dirty > 0 ? stat : "";
  const count = (/** @type {string} */ word) => Number(new RegExp(`(\\p{Nd}+) ${word}`, "u").exec(shortstat)?.[1] ?? 0);
  return { branch: head, ahead, behind, dirty, added: count("insertion"), removed: count("deletion") };
}

/**
 * The versions a folder's own files call for: its virtual environment's Python, and each toolchain it
 * has a project file for.
 * @param {string | null} pyvenv the text of `.venv/pyvenv.cfg`, null when there is none
 * @param {Record<string, string | null>} outputs for each toolchain whose project file is there, what
 *   its version command printed, null where it could not run
 * @returns {Json}
 */
export function runtimeVersions(pyvenv, outputs) {
  /** @type {Json} */
  const found = {};
  const version = pyvenv === null ? null : VENV_VERSION.exec(pyvenv);
  if (version) found.python = version[1];
  for (const { name } of TOOLCHAINS) {
    const printed = Object.hasOwn(outputs, name) ? outputs[name] : null;
    const number = printed === null || printed === undefined ? null : VERSION.exec(printed);
    if (number) found[name] = number[0];
  }
  return found;
}

/**
 * What a status line script saved: an object, or nothing.
 * @param {string} text
 * @returns {Json}
 */
export function parseSnapshot(text) {
  try {
    const found = JSON.parse(text.startsWith("\ufeff") ? text.slice(1) : text);
    return isRecord(found) ? found : {};
  } catch (error) {
    if (error instanceof SyntaxError) return {};
    throw error;
  }
}

/**
 * Which of several saved status line inputs is the newest, without their file times, which the mod cannot
 * ask for: the one whose five hour window ends last, and within a window the one that had used the most,
 * since use only grows until the window resets. A saved input with no limits in it is not a candidate.
 * @param {readonly Json[]} snapshots
 * @returns {Json | null}
 */
export function newestWithLimits(snapshots) {
  /** @param {Json} snapshot @param {string} name @param {string} key */
  const field = (snapshot, name, key) => {
    const value = asRecord(asRecord(asRecord(snapshot).rate_limits)[name])[key];
    return typeof value === "number" ? value : 0;
  };
  /** @type {Json | null} */
  let best = null;
  for (const snapshot of snapshots) {
    if (!truthy(asRecord(snapshot).rate_limits)) continue;
    if (best === null) {
      best = snapshot;
      continue;
    }
    const mine = [
      field(snapshot, "five_hour", "resets_at"),
      field(snapshot, "five_hour", "used_percentage"),
      field(snapshot, "seven_day", "used_percentage"),
    ];
    const held = [
      field(best, "five_hour", "resets_at"),
      field(best, "five_hour", "used_percentage"),
      field(best, "seven_day", "used_percentage"),
    ];
    for (let i = 0; i < mine.length; i++) {
      if (mine[i] === held[i]) continue;
      if ((mine[i] ?? 0) > (held[i] ?? 0)) best = snapshot;
      break;
    }
  }
  return best;
}

/**
 * The 5 hour and weekly limits. They are the account's, so where this session has saved none, the
 * newest any session saved serves. A window that has since reset says nothing.
 * @param {Json} mine this session's saved status line input
 * @param {Json | null} newest the newest saved input of any session
 * @param {number} now seconds since 1970
 * @returns {Json}
 */
export function limitsOf(mine, newest, now) {
  let found = mine.rate_limits;
  if (!truthy(found)) found = newest === null ? null : newest.rate_limits;
  /** @type {Json} */
  const windows = {};
  for (const name of ["five_hour", "seven_day"]) {
    const window = asRecord(or(asRecord(found)[name], {}));
    const used = window.used_percentage;
    const resets = window.resets_at;
    if (isNumber(used) && isNumber(resets) && numeric(resets) > now) {
      windows[name] = { used: pyRound(numeric(used)), resets };
    }
  }
  return windows;
}

/**
 * What the status line shows of a session, less its folder, which the sidebar names. What a saved
 * status line input holds wins over what the transcript suggests.
 * @param {SessionState} state
 * @param {Json} said the saved status line input
 * @param {Json} windows the limits, from `limitsOf`
 * @param {Json} vcs `gitFacts` of the session's folder
 * @param {Json} runtimes `runtimeVersions` of it
 * @returns {Json}
 */
export function buildFacts(state, said, windows, vcs, runtimes) {
  const last = state.last;
  const spent = asRecord(or(said.cost, {}));
  const window = asRecord(or(said.context_window, {}));
  const starts = state.turns.map((turn) => turn.start).filter((start) => start !== null);
  const ends = state.turns.map((turn) => turn.end).filter((end) => end !== null);
  const cost = spent.total_cost_usd;
  const effort = asRecord(or(said.effort, {})).level;
  const apiMs = spent.total_api_duration_ms;
  const first = starts[0];
  const finish = ends[ends.length - 1];
  /** @type {Json} */
  const found = {
    model: modelName(pyStr(or(last?.model, ""))),
    effort: or(effort, or(last?.effort, "")),
    context: or(window.total_input_tokens, or(last?.context, 0)),
    context_used: window.used_percentage ?? null,
    cache_seconds: last?.cache_seconds ?? null,
    cache_expires: last && truthy(last.at) ? Number(last.at) + last.cache_seconds : null,
    usd: cost !== undefined && cost !== null ? cost : pyRound(tokenCounts(state)[1].usd, 2),
    usd_estimated: cost === undefined || cost === null,
    seconds: first !== undefined && finish !== undefined ? finish - first : null,
    api_seconds: truthy(apiMs) ? numeric(apiMs) / 1000 : null,
    fast: truthy(said.fast_mode),
    limits: windows,
  };
  if (truthy(spent.total_duration_ms)) found.seconds = numeric(spent.total_duration_ms) / 1000;
  if (truthy(state.cwd)) Object.assign(found, vcs, runtimes);
  return found;
}
