// The regular expressions and globs of a command, as coloured pieces: ported from `shell_layout.py`'s
// "patterns" section. A pattern is read as its parts (escapes, classes, groups, counts, anchors) and
// the words of a step that are patterns are found by the command that takes them.

import { last, length, slice, WORD } from "./python-str.js";

/**
 * A coloured piece of a command or pattern: its role (`cmd`, `flag`, `str`, `rx`, ...) and its text.
 * @typedef {[role: string, text: string]} Piece
 */

/** The longest string shown whole. */
export const STRING_CHARS = 220;

// A regular expression's parts, each with its role, in this order: escapes, classes, groups and `|`,
// counts, anchors, and what is left. A group's role is the position of the group that matched.
const REGEX_ROLES = ["rxe", "rxc", "rxg", "rxq", "rxa", "rx"];
const REGEX_PARTS = new RegExp(
  [
    String.raw`(\\[^\n])`,
    String.raw`(\[\^?\]?(?:\\[^\n]|[^\]\\])*\])`,
    `(\\((?:\\?(?:[:=!>]|<[=!]|P?<[${WORD}]+>|[a-zA-Z-]+:?))?|\\)|\\|)`,
    String.raw`([*+?]\??|\{\p{Nd}*,?\p{Nd}*\}\??)`,
    String.raw`([\^$.])`,
    String.raw`([^\\\[()|*+?{^$.]+|[^\n])`,
  ].join("|"),
  "gu",
);
const GLOB_ROLES = ["rxq", "rxc", "rxg", "rx"];
const GLOB_PARTS = new RegExp(
  [String.raw`(\*\*?|\?)`, String.raw`(\[[^\]]*\])`, "([{},])", String.raw`([^*?\[{},]+|[^\n])`].join("|"),
  "gu",
);

// Commands whose first argument that is no option is a regular expression.
const SEARCHERS = new Set(["rg", "grep", "egrep", "ag", "ack", "sed", "select-string", "sls"]);
// Their options that take a value, which is then no pattern.
const VALUED = new Set([
  ...["-A", "-B", "-C", "-m", "-g", "-t", "-T", "-f", "-d", "-D"],
  ...["--glob", "--type", "--type-not", "--max-depth", "--max-count", "--context"],
]);
const VALUED_PS = new Set(["-path", "-literalpath", "-context", "-encoding", "-include", "-exclude"]);
// PowerShell operators that take a regular expression on their right.
const MATCHES = /^-[ci]?(?:not)?(?:match|replace|split)(?=\n?$)/iu;

/**
 * A regular expression, or a glob, as `[role, text]` pieces.
 * @param {string} pattern
 * @param {boolean} [glob]
 * @returns {Piece[]}
 */
export function patternSpans(pattern, glob = false) {
  const roles = glob ? GLOB_ROLES : REGEX_ROLES;
  /** @type {Piece[]} */
  const out = [];
  for (const found of pattern.matchAll(glob ? GLOB_PARTS : REGEX_PARTS)) {
    const role = roles[found.findIndex((group, index) => index > 0 && group !== undefined) - 1];
    const previous = out[out.length - 1];
    if (previous && previous[0] === role && role === "rx") previous[1] += found[0];
    else out.push([role, found[0]]);
  }
  return out;
}

/**
 * A command's pattern argument, its quotes left as a string's.
 * @param {string} word
 * @returns {Piece[]}
 */
export function quotedPattern(word) {
  const text = length(word) <= STRING_CHARS ? word : `${slice(word, 0, STRING_CHARS - 2)}…${last(word)}`;
  if (length(text) > 1 && (text[0] === '"' || text[0] === "'") && last(text) === text[0]) {
    return [["str", text[0]], ...patternSpans(text.slice(1, -1)), ["str", text[0]]];
  }
  return patternSpans(text);
}

/**
 * Which of a step's words are regular expressions, as indexes in ascending order.
 * @param {string[]} words
 * @returns {number[]}
 */
export function patterns(words) {
  /** @type {Set<number>} */
  const found = new Set();
  words.forEach((word, i) => {
    if (MATCHES.test(word) && i + 1 < words.length) found.add(i + 1);
  });
  for (const [start, word] of words.entries()) {
    const name = (word.split(/[\\/]/).at(-1) ?? "").replace(/\.exe$/, "").toLowerCase();
    if (!SEARCHERS.has(name)) continue;
    const rest = words.slice(start + 1);
    const options = new Set(rest.filter((each) => each.startsWith("-")).map((each) => each.toLowerCase()));
    if (["-f", "--fixed-strings", "-simplematch"].some((each) => options.has(each)) && name !== "sed") break;
    /** @type {Set<number>} */
    let explicit = new Set();
    rest.forEach((each, i) => {
      if (each === "-e" || each === "--regexp" || each.toLowerCase() === "-pattern") explicit.add(i + 1);
    });
    let skipped = false;
    for (const [i, each] of rest.entries()) {
      if (explicit.size) break;
      if (skipped) {
        skipped = false;
      } else if (each.startsWith("-")) {
        skipped = VALUED.has(each) || VALUED_PS.has(each.toLowerCase());
      } else {
        explicit = new Set([i]);
      }
    }
    for (const i of explicit) if (i < rest.length) found.add(start + 1 + i);
    break;
  }
  return [...found].sort((a, b) => a - b);
}
