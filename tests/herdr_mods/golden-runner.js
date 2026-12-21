// Runs golden cases: a list of `{ name, fn, args, expect }` against a table of functions, and reports
// which ones answered something else. A golden file is what the Python helper answered for the same
// arguments, written once by a generator that ran that helper and was removed with it (the commit that
// switched the mod to JavaScript holds both), so a pass means the port agrees with what the Python did.
// The files are fixtures now: a case is edited by hand, and a new one is written from what is expected.
//
// This file imports nothing and uses nothing that only Node has, on purpose: the same file is loaded
// by the QuickJS runner (tests/herdr_mods/quickjs/), because Herdr's mod engine is QuickJS and a green
// run on Node's V8 proves the logic and not the engine.

/**
 * @typedef {object} GoldenCase
 * @property {string} name
 * @property {string} fn the key of the function in the table
 * @property {unknown[]} args
 * @property {unknown} expect what the function must return, as JSON
 */

/**
 * @typedef {object} Outcome
 * @property {string} name
 * @property {boolean} ok
 * @property {unknown} [actual] what the function returned, as JSON, when it did not agree
 * @property {unknown} [expected]
 * @property {string} [error] why the function could not be called
 */

/** @typedef {Record<string, (...args: never[]) => unknown>} FunctionTable */

/**
 * @param {unknown} value
 * @returns {unknown} the value as JSON would carry it: `undefined` is `null`, and only data is left
 */
function asJson(value) {
  return value === undefined ? null : JSON.parse(JSON.stringify(value));
}

/**
 * Structural equality of two JSON values; the order of an object's keys does not matter.
 * @param {unknown} a
 * @param {unknown} b
 * @returns {boolean}
 */
function same(a, b) {
  if (a === b) return true;
  if (Array.isArray(a)) return Array.isArray(b) && a.length === b.length && a.every((item, i) => same(item, b[i]));
  if (typeof a !== "object" || a === null || typeof b !== "object" || b === null || Array.isArray(b)) return false;
  const left = /** @type {Record<string, unknown>} */ (a);
  const right = /** @type {Record<string, unknown>} */ (b);
  const keys = Object.keys(left);
  return keys.length === Object.keys(right).length && keys.every((key) => key in right && same(left[key], right[key]));
}

/**
 * @param {GoldenCase} golden
 * @param {unknown} returned
 * @returns {Outcome}
 */
function judge(golden, returned) {
  const actual = asJson(returned);
  return same(actual, golden.expect)
    ? { name: golden.name, ok: true }
    : { name: golden.name, ok: false, actual, expected: golden.expect };
}

/**
 * @param {GoldenCase} golden
 * @param {FunctionTable} functions
 * @returns {(...args: unknown[]) => unknown}
 */
function lookup(golden, functions) {
  const fn = functions[golden.fn];
  if (typeof fn !== "function") throw new Error(`no function "${golden.fn}" for "${golden.name}"`);
  return /** @type {(...args: unknown[]) => unknown} */ (fn);
}

/**
 * Runs every case whose function answers at once. A function that returns a promise is a mistake here.
 * @param {{ cases: readonly GoldenCase[], functions: FunctionTable }} input
 * @returns {Outcome[]}
 */
export function runGoldenSync({ cases, functions }) {
  return cases.map((golden) => {
    try {
      const returned = lookup(golden, functions)(...golden.args);
      if (returned instanceof Promise) return { name: golden.name, ok: false, error: "returned a promise" };
      return judge(golden, returned);
    } catch (error) {
      return { name: golden.name, ok: false, error: String(error) };
    }
  });
}

/**
 * Runs every case, waiting for the ones that answer later.
 * @param {{ cases: readonly GoldenCase[], functions: FunctionTable }} input
 * @returns {Promise<Outcome[]>}
 */
export async function runGolden({ cases, functions }) {
  /** @type {Outcome[]} */
  const outcomes = [];
  for (const golden of cases) {
    // Sequential on purpose: a flow's fakes are its own, but a failure reads in the order of the file.
    try {
      outcomes.push(judge(golden, await lookup(golden, functions)(...golden.args)));
    } catch (error) {
      outcomes.push({ name: golden.name, ok: false, error: String(error) });
    }
  }
  return outcomes;
}

/**
 * The failures, as text for an assertion message.
 * @param {readonly Outcome[]} outcomes
 * @returns {string}
 */
export function describeFailures(outcomes) {
  return outcomes
    .filter((outcome) => !outcome.ok)
    .map((outcome) =>
      outcome.error === undefined
        ? `${outcome.name}\n  expected ${JSON.stringify(outcome.expected)}\n  actual   ${JSON.stringify(outcome.actual)}`
        : `${outcome.name}\n  ${outcome.error}`,
    )
    .join("\n");
}
