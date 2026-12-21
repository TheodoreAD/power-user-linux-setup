// What Python's `str` and `re` do that JavaScript's strings and regular expressions do not, for the
// modules ported from `shell_layout.py`. A golden file written by the Python is the contract, so these
// are the places a plain translation would differ on some input.
//
// - Length and slicing count code points, not UTF-16 units: an emoji is one character in Python.
// - `isspace`, `strip` and the regular expression `\s` use Python's whitespace set, which has the
//   information separators U+001C to U+001F and U+0085 but not the byte order mark U+FEFF.
// - `\w` and `\d` in a `str` pattern are Unicode-aware; JavaScript's are ASCII unless spelled out.
// - `$` also matches before a final newline, and `.` excludes only `\n`.
//
// No lookbehind and no named groups anywhere in these ports: the mods run in QuickJS.

/** Python whitespace as the inside of a regular expression character class (needs no flags). */
export const SPACE = "\\x09-\\x0d\\x1c-\\x20\\x85\\xa0\\u1680\\u2000-\\u200a\\u2028\\u2029\\u202f\\u205f\\u3000";

/** What `\w` matches in a Python `str` pattern, for a class used with the `u` flag. */
export const WORD = "\\p{L}\\p{N}_";

const SPACE_CHARS = new RegExp(`^[${SPACE}]$`);

/**
 * Whether one character is whitespace by Python's rules.
 * @param {string} char
 */
export function isSpace(char) {
  return SPACE_CHARS.test(char);
}

/**
 * The number of code points, as Python's `len`.
 * @param {string} text
 */
export function length(text) {
  let count = 0;
  for (const _ of text) count += 1;
  return count;
}

/**
 * `text[start:end]` in code points, negative indexes counting from the end as in Python.
 * @param {string} text
 * @param {number} start
 * @param {number} [end]
 */
export function slice(text, start, end) {
  return Array.from(text).slice(start, end).join("");
}

/**
 * The last code point of a non-empty string, as Python's `text[-1]`.
 * @param {string} text
 */
export function last(text) {
  return slice(text, -1);
}

/**
 * `text.strip()`: leading and trailing Python whitespace removed.
 * @param {string} text
 */
export function strip(text) {
  let from = 0;
  let to = text.length;
  while (from < to && isSpace(text[from])) from += 1;
  while (to > from && isSpace(text[to - 1])) to -= 1;
  return text.slice(from, to);
}

/**
 * `text.strip("\n")`, or with `ends` set to `"end"` `text.rstrip("\n")`: only newlines are removed.
 * @param {string} text
 * @param {"both" | "end"} [ends]
 */
export function stripNewlines(text, ends = "both") {
  let from = 0;
  let to = text.length;
  if (ends === "both") while (from < to && text[from] === "\n") from += 1;
  while (to > from && text[to - 1] === "\n") to -= 1;
  return text.slice(from, to);
}

/**
 * The text of the match of a sticky pattern that starts exactly at `at`, as Python's `pattern.match`.
 * @param {RegExp} pattern Built with the `y` flag.
 * @param {string} text
 * @param {number} at
 * @returns {RegExpExecArray | null}
 */
export function matchAt(pattern, text, at) {
  pattern.lastIndex = at;
  return pattern.exec(text);
}
