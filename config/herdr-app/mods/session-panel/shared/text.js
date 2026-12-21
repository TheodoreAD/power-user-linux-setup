// Copy of shared/text.js: edit the source, then run `inv herdr.sync-shared`

// Text the way the Python helper measured it. Three differences between the two languages would
// otherwise change an answer: Python's `str.split()` and `strip()` take a set of white space that is
// not JavaScript's `\s` (it has U+001C to U+001F and U+0085 and lacks U+FEFF), Python counts and cuts
// text in code points where JavaScript counts UTF-16 units, and Python's `\w` is Unicode where
// JavaScript's is ASCII. Nothing here uses `Intl` or `TextDecoder`, which Herdr's mod engine lacks.

/** The characters of Python's `\s` and `str.split()`, as the inside of a regular expression's class. */
export const SPACE_CLASS =
  "\\t\\n\\v\\f\\r\\x1c-\\x1f \\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";
// The class is a string for the same reason as SPACE_CLASS: a literal with these control characters is refused.
const LINE_CLASS = "\\n\\r\\v\\f\\x1c-\\x1e\\x85\\u2028\\u2029";
const LINE_BREAK = new RegExp(`\\r\\n|[${LINE_CLASS}]`, "u");
const LINE_BREAK_KEPT = new RegExp(`\\r\\n|[${LINE_CLASS}]`, "gu");
const SPACE_RUN = new RegExp(`[${SPACE_CLASS}]+`, "u");
const SPACE_ENDS = new RegExp(`^[${SPACE_CLASS}]+|[${SPACE_CLASS}]+$`, "gu");
const SPACE_END = new RegExp(`[${SPACE_CLASS}]+$`, "u");

/**
 * Python's `text.split()`: the words, with no empty ones.
 * @param {string} text
 * @returns {string[]}
 */
export function splitWords(text) {
  return text.split(SPACE_RUN).filter((word) => word !== "");
}

/**
 * Python's `text.splitlines()` on text: it breaks at more than `\n` (also `\r`, `\v`, `\f`, `\x1c` to
 * `\x1e`, NEL and the two Unicode separators), and a final break ends the last line, not another.
 * @param {string} text
 * @returns {string[]}
 */
export function splitTextLines(text) {
  const lines = text.split(LINE_BREAK);
  if (lines[lines.length - 1] === "") lines.pop();
  return lines;
}

/**
 * Python's `text.splitlines(keepends=True)`: each line with its break.
 * @param {string} text
 * @returns {string[]}
 */
export function splitTextLinesKeepEnds(text) {
  /** @type {string[]} */
  const lines = [];
  let from = 0;
  for (const found of text.matchAll(LINE_BREAK_KEPT)) {
    const end = found.index + found[0].length;
    lines.push(text.slice(from, end));
    from = end;
  }
  if (from < text.length) lines.push(text.slice(from));
  return lines;
}

/**
 * Python's `text.rstrip()`.
 * @param {string} text
 * @returns {string}
 */
export function stripEnd(text) {
  return text.replace(SPACE_END, "");
}

/**
 * Python's `" ".join(text.split())`: white space squeezed to single spaces, the ends trimmed.
 * @param {string} text
 * @returns {string}
 */
export function squeeze(text) {
  return splitWords(text).join(" ");
}

/**
 * Python's `text.strip()`.
 * @param {string} text
 * @returns {string}
 */
export function stripSpace(text) {
  return text.replace(SPACE_ENDS, "");
}

/**
 * Python's `text.strip(chars)`: any of `chars` removed from both ends.
 * @param {string} text
 * @param {string} chars
 * @returns {string}
 */
export function stripChars(text, chars) {
  const drop = new Set(chars);
  const points = Array.from(text);
  let start = 0;
  let end = points.length;
  while (start < end && drop.has(points[start] ?? "")) start += 1;
  while (end > start && drop.has(points[end - 1] ?? "")) end -= 1;
  return points.slice(start, end).join("");
}

/**
 * Python's `len(text)`: code points, so an emoji is one.
 * @param {string} text
 * @returns {number}
 */
export function lengthOf(text) {
  let count = 0;
  for (const _point of text) count += 1;
  return count;
}

/**
 * How many bytes the text takes as UTF-8, which is what a file offset counts. A lone surrogate counts
 * as three, as an encoder writes its replacement character.
 *
 * Walking the text one code point at a time (`for (const point of text)`) makes a string per
 * character, and in Herdr's engine a few million of them is past the half second after which a
 * running script is stopped without a word (the `herdr-mods-taudelta` skill, "engine-and-limits").
 * So the engine counts it: Herdr's has a global `Buffer` written in Rust (2 ms for two megabytes,
 * measured in the running app, where a character-by-character count of the same text is over a
 * second), as Node does. Where there is none, as in the QuickJS the tests run, the portable count
 * below does the same.
 * @param {string} text
 * @returns {number}
 */
export function utf8Length(text) {
  const native = /** @type {{ Buffer?: { byteLength?: (text: string, encoding: "utf8") => number } }} */ (globalThis)
    .Buffer;
  return typeof native?.byteLength === "function" ? native.byteLength(text, "utf8") : utf8LengthPortable(text);
}

/**
 * `utf8Length` for an engine with no `Buffer`: the engine's own `replace`, a pass for each width,
 * does all its work natively, and how many characters a pass removes is how many it matched. It
 * takes about 40 ms a megabyte in QuickJS, so it is the fallback and not the way.
 * @param {string} text
 * @returns {number}
 */
export function utf8LengthPortable(text) {
  if (!NON_ASCII.test(text)) return text.length;
  const unpaired = text.replace(SURROGATE_PAIR, "");
  const pairChars = text.length - unpaired.length; // two characters, four bytes: two more than counted
  const lone = unpaired.length - unpaired.replace(SURROGATE, "").length; // three bytes: two more
  const wide = text.length - text.replace(TWO_BYTES, "").length; // one more
  const three = text.length - text.replace(THREE_BYTES, "").length; // two more
  return text.length + wide + 2 * three + pairChars + 2 * lone;
}

const NON_ASCII = /[\u0080-\uffff]/;
const TWO_BYTES = /[\u0080-\u07ff]/g;
const THREE_BYTES = /[\u0800-\ud7ff\ue000-\uffff]/g;
const SURROGATE_PAIR = /[\ud800-\udbff][\udc00-\udfff]/g;
const SURROGATE = /[\ud800-\udfff]/g;

/**
 * Python's `text[:limit]`: the first `limit` code points, never half of a surrogate pair.
 * @param {string} text
 * @param {number} limit
 * @returns {string}
 */
export function cut(text, limit) {
  if (text.length <= limit) return text;
  return Array.from(text).slice(0, limit).join("");
}

/**
 * Python's `str(value or "")` for the values a transcript holds: text and numbers. Anything else
 * (a list, an object, true) has no text here, where Python would print its repr.
 * @param {unknown} value
 * @returns {string}
 */
export function textOf(value) {
  if (typeof value === "string") return value;
  if (typeof value === "number" && value !== 0) return String(value);
  return "";
}

/**
 * The last part of a path, whichever separator it uses: Python's `Path(text).name`.
 * @param {string} path
 * @returns {string}
 */
export function baseName(path) {
  const trimmed = path.replace(/[\\/]+$/u, "");
  const cutAt = Math.max(trimmed.lastIndexOf("/"), trimmed.lastIndexOf("\\"));
  return trimmed.slice(cutAt + 1);
}
