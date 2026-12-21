// A step's words with a role each, and long paths shortened: ported from `shell_layout.py`'s "roles and
// shortening" section. Roles are `cmd`, `flag`, `var`, `str`, `num`, `kw`, `redir`, `op`, `punct`,
// `comment`, `echo` (a string that is only printed) and `text`, plus the pattern roles.

import { last, length, SPACE, slice, WORD } from "./python-str.js";
import { patterns, quotedPattern, STRING_CHARS } from "./search-patterns.js";

/** @import { Token } from "./shell-lexer.js" */
/** @import { Piece } from "./search-patterns.js" */
/** @import { StepLine } from "./shell-splitter.js" */

/** The words of a step as pieces. @typedef {Piece[][]} Painted */

/** The longest path shown whole. */
export const PATH_CHARS = 56;

// Keywords after which a command follows, and those that are keywords wherever they stand.
const LEADS_A_COMMAND = new Set([
  "if",
  "elseif",
  "elif",
  "else",
  "then",
  "do",
  "while",
  "until",
  "try",
  "finally",
  "catch",
]);
const ANYWHERE = new Set(["in", "then", "do", "else"]);
const OTHER_KEYWORDS = new Set([
  "fi",
  "for",
  "foreach",
  "done",
  "switch",
  "case",
  "esac",
  "function",
  "param",
  "return",
]);
const KEYWORDS = new Set([...LEADS_A_COMMAND, ...ANYWHERE, ...OTHER_KEYWORDS, "break", "continue"]);

const ASSIGNMENT = new RegExp(`^[A-Za-z_][${WORD}]*\\+?=`, "u");
const SEPARATOR = /[\\/]/;
const THREE_WORDS = new RegExp(`[${SPACE}][^${SPACE}]+[${SPACE}][^${SPACE}]+[${SPACE}][^${SPACE}]+[${SPACE}]`);
const AFTER_TWO_SEPARATORS = /^[^\\/]*[\\/]+[^\\/]*[\\/]/;

/** What a token's kind says about its role, and whether the word after it names a command. */
const FIXED = new Map([
  ["open", ["punct", true]],
  ["close", ["punct", false]],
  ["op", ["op", true]],
  ["str", ["str", false]],
]);

/**
 * A long path with its middle left out: where it starts and what it names.
 * @param {string} text
 */
export function shortPath(text) {
  if (length(text) <= PATH_CHARS || !SEPARATOR.test(text) || THREE_WORDS.test(text)) {
    return length(text) <= STRING_CHARS ? text : `${slice(text, 0, STRING_CHARS - 2)}…${last(text)}`;
  }
  const cut = AFTER_TWO_SEPARATORS.exec(text);
  const head = cut && length(cut[0]) < 24 ? cut[0] : slice(text, 0, 12);
  const tail = slice(text, -30);
  const at = SEPARATOR.exec(slice(tail, 0, -4));
  return `${head}…${at ? tail.slice(at.index) : tail}`;
}

/**
 * A bare word's role, and whether the word after it names a command.
 * @param {string} text
 * @param {boolean} expect
 * @returns {[role: string, expect: boolean]}
 */
export function wordRole(text, expect) {
  if (KEYWORDS.has(text) && (expect || ANYWHERE.has(text))) return ["kw", LEADS_A_COMMAND.has(text)];
  if (text.startsWith("$")) return ["var", expect];
  if (text === "=" || text === "+=" || text === "-=" || (expect && (text === "&" || text === "."))) return ["op", true];
  if (expect && ASSIGNMENT.test(text)) return ["var", true];
  if (text.startsWith("-") && text.length > 1) return ["flag", false];
  return [expect ? "cmd" : "text", false];
}

/**
 * A token's role, and whether the word after it names a command.
 * @param {string} kind
 * @param {string} text
 * @param {boolean} expect
 * @returns {[role: string, expect: boolean]}
 */
export function paint(kind, text, expect) {
  if (kind === "word") return wordRole(text, expect);
  const fixed = FIXED.get(kind);
  return fixed ? [String(fixed[0]), Boolean(fixed[1])] : [kind, expect];
}

/**
 * Each word of a step as `[role, text]` pieces.
 * @param {Token[][]} words
 * @param {boolean} [shorten]
 * @returns {Painted}
 */
export function roles(words, shorten = true) {
  let expect = true; // whether the next word names a command
  /** @type {Painted} */
  const out = [];
  const regex = patterns(words.map((word) => word.map((token) => token[1]).join("")));
  words.forEach((word, index) => {
    /** @type {Piece[]} */
    const painted = [];
    for (const [kind, text] of word) {
      const [role, next] = paint(kind, text, expect);
      expect = next;
      if (regex.includes(index) && (kind === "word" || kind === "str")) {
        painted.push(...quotedPattern(text));
      } else {
        painted.push([role, shorten && (kind === "word" || kind === "str") ? shortPath(text) : text]);
      }
    }
    out.push(painted);
  });
  return out;
}

/**
 * A step's words painted, a `case` arm and a printed string told apart.
 * @param {StepLine} line
 * @returns {Painted}
 */
export function paintedLine(line) {
  let painted = roles(line.words);
  if (line.arm) {
    // a `case` pattern is matched, not run
    painted = painted.map((word) =>
      word.map(([role, text]) => [role === "punct" || role === "close" ? "punct" : "str", text]),
    );
  }
  const alone = !line.op && painted.length === 1 && painted[0].length === 1 && painted[0][0][0] === "str";
  if (alone && painted[0][0][1] !== "@'…'") painted[0][0][0] = "echo"; // a here-string's stand-in is not something printed
  return painted;
}
