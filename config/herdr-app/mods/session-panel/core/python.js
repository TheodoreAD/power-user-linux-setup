// What the Python helper did without saying so, for the values a transcript holds. Its dicts held
// whatever JSON held, and `x or y`, `str(x)`, `round(x, n)` and `json.dumps` each have a meaning that
// JavaScript's `||`, `String`, `toFixed` and `JSON.stringify` only mostly share. The places where they
// differ are the reason this file exists; the rest of the core reads like the Python it replaces.
//
// One thing no code here can recover: JSON has `2` and `2.0`, Python kept them apart (an int and a
// float) and JavaScript does not. Nothing the panel shows depends on it.

import { isRecord } from "../shared/json.js";

/** @typedef {Record<string, unknown>} Json */

/**
 * Python's truth of a JSON value: `null`, `false`, `0`, `""`, `[]` and `{}` are false.
 * @param {unknown} value
 * @returns {boolean}
 */
export function truthy(value) {
  if (value === null || value === undefined || value === false || value === 0 || value === "") return false;
  if (Array.isArray(value)) return value.length > 0;
  if (isRecord(value)) return Object.keys(value).length > 0;
  return true;
}

/**
 * `a or b`: the first when it is true, else the second.
 * @template A, B
 * @param {A} first
 * @param {B} second
 * @returns {A | B}
 */
export function or(first, second) {
  return truthy(first) ? first : second;
}

/**
 * The object a JSON value is when it is one, else an empty one: `(x or {}).get(...)` where the value
 * is known to be an object or nothing. Python raised where a number or a list stood in its place.
 * @param {unknown} value
 * @returns {Json}
 */
export function asRecord(value) {
  return isRecord(value) ? value : {};
}

/**
 * The array a JSON value is when it is one, else an empty one: `x if isinstance(x, list) else []`.
 * @param {unknown} value
 * @returns {unknown[]}
 */
export function asList(value) {
  return Array.isArray(value) ? value : [];
}

/**
 * A number as arithmetic sees it: a number, a boolean (Python's `True` is 1), and nothing else.
 * @param {unknown} value
 * @returns {number}
 */
export function numeric(value) {
  if (typeof value === "number") return value;
  return value === true ? 1 : 0;
}

/**
 * Python's `isinstance(value, int | float)`, where `bool` counts.
 * @param {unknown} value
 * @returns {value is number | boolean}
 */
export function isNumber(value) {
  return typeof value === "number" || typeof value === "boolean";
}

/**
 * Python's `isinstance(value, int)`, where `bool` counts and `2.0` does not (JSON cannot say which it was).
 * @param {unknown} value
 * @returns {value is number | boolean}
 */
export function isInteger(value) {
  return typeof value === "boolean" || (typeof value === "number" && Number.isInteger(value));
}

/**
 * @param {string} text
 * @returns {string} Python's `repr` of a string
 */
function reprString(text) {
  const quote = text.includes("'") && !text.includes('"') ? '"' : "'";
  let out = "";
  for (const char of text) {
    const code = char.codePointAt(0) ?? 0;
    if (char === quote || char === "\\") out += `\\${char}`;
    else if (char === "\n") out += "\\n";
    else if (char === "\r") out += "\\r";
    else if (char === "\t") out += "\\t";
    else if (code < 0x20 || code === 0x7f) out += `\\x${code.toString(16).padStart(2, "0")}`;
    else out += char;
  }
  return `${quote}${out}${quote}`;
}

/**
 * @param {unknown} value
 * @returns {string} Python's `repr` of a JSON value
 */
function repr(value) {
  if (typeof value === "string") return reprString(value);
  if (Array.isArray(value)) return `[${value.map(repr).join(", ")}]`;
  if (isRecord(value)) {
    return `{${Object.entries(value)
      .map(([key, item]) => `${reprString(key)}: ${repr(item)}`)
      .join(", ")}}`;
  }
  return pyStr(value);
}

/**
 * Python's `str(value)` for a JSON value, so a missing field printed through `str(x.get(...))` reads
 * `None` as it did.
 * @param {unknown} value
 * @returns {string}
 */
export function pyStr(value) {
  if (typeof value === "string") return value;
  if (value === null || value === undefined) return "None";
  if (value === true) return "True";
  if (value === false) return "False";
  if (typeof value === "number") return String(value);
  return repr(value);
}

/**
 * Python's `round(x, digits)`: half to even, on the exact value of the double. `toFixed` rounds half
 * up, which differs only where `x` is exactly half way, such as `round(2.5)` and `round(0.125, 2)`.
 * @param {number} value
 * @param {number} [digits]
 * @returns {number}
 */
export function pyRound(value, digits = 0) {
  if (!Number.isFinite(value) || Math.abs(value) >= 1e21) return value;
  const negative = value < 0;
  // The exact expansion of a double that is half way between two results ends in a 5 and then
  // nothing, so thirty places past the ones kept tell a tie from a number that only looks like one.
  const wide = Math.abs(value).toFixed(digits + 30);
  const point = wide.indexOf(".");
  const kept = wide.slice(0, point) + wide.slice(point + 1, point + 1 + digits);
  const rest = wide.slice(point + 1 + digits);
  const first = rest.slice(0, 1);
  const tie = first === "5" && /^0*$/u.test(rest.slice(1));
  let scaled = BigInt(kept);
  const roundUp = first > "5" || (first === "5" && (!tie || scaled % 2n === 1n));
  if (roundUp) scaled += 1n;
  const text = scaled.toString().padStart(digits + 1, "0");
  const result = Number(digits === 0 ? text : `${text.slice(0, -digits)}.${text.slice(-digits)}`);
  return negative ? -result : result;
}

/**
 * Python's `json.dumps(value, ensure_ascii=False)`: items separated by `, ` and keys by `: `.
 * @param {unknown} value
 * @returns {string}
 */
export function jsonDumps(value) {
  if (Array.isArray(value)) return `[${value.map(jsonDumps).join(", ")}]`;
  if (isRecord(value)) {
    return `{${Object.entries(value)
      .map(([key, item]) => `${JSON.stringify(key)}: ${jsonDumps(item)}`)
      .join(", ")}}`;
  }
  return JSON.stringify(value) ?? "null";
}
