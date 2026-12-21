// A PowerShell or bash command as tokens: ported from `shell_layout.py`'s `Lexer` and the helpers it
// calls. It is for the eye, not for running: it splits where a reader would and keeps quotes and
// brackets together.

import { isSpace, matchAt, WORD } from "./python-str.js";

/**
 * One piece of a command: its kind (`word`, `str`, `op`, `redir`, `open`, `close`, `comment`, `nl`,
 * `here` or `doc`), its text, and whether space came before it.
 * @typedef {[kind: string, text: string, spaced: boolean]} Token
 */

// `>`, `2>`, `*>`, `>>`, `2>&1`, `&>`; a digit counts only where a word starts.
const REDIRECT = /(?:[0-9*]|&)?>>?(?:&[0-9]|&-)?|<<<|</y;
const HEREDOC = new RegExp(`<<-?[ \\t]*(['"]?)([A-Za-z_][${WORD}]*)\\1`, "uy");

/**
 * Where the string that opens at `start` ends, past its closing quote.
 * @param {string} text
 * @param {number} start
 * @param {boolean} powershell
 */
export function quoted(text, start, powershell) {
  const quote = text[start];
  const backslash = powershell ? "`" : "\\";
  let i = start + 1;
  let inner = 0;
  while (i < text.length) {
    const char = text[i];
    if (quote === '"' && (char === backslash || text.startsWith("$(", i))) {
      inner += char === backslash ? 0 : 1;
      i += 2;
      continue;
    }
    if (inner && char === ")") {
      inner -= 1;
    } else if (char === quote && !inner) {
      if (!(powershell && text.slice(i + 1, i + 2) === quote)) return i + 1; // '' and "" are one quote
      i += 1;
    }
    i += 1;
  }
  return text.length;
}

/**
 * Past the `}` of `${x}`, `@{u}`, `{0}` or `a{b,c}`, which belong to their word; else 0.
 * @param {string} text
 * @param {number} start
 */
export function bracesEnd(text, start) {
  const close = text.indexOf("}", start);
  if (close <= 0) return 0;
  for (let i = start; i < close; i += 1) if (isSpace(text[i])) return 0;
  return close + 1;
}

/**
 * Where the bare word that starts at `start` ends.
 * @param {string} text
 * @param {number} start
 * @param {boolean} powershell
 */
export function wordEnd(text, start, powershell) {
  const backslash = powershell ? "`" : "\\";
  let i = start;
  while (i < text.length) {
    const char = text[i];
    const after = text.slice(i + 1, i + 2);
    if (char === backslash && after !== "" && after !== "\n") {
      i += 2;
    } else if (char === "{" && i > start && bracesEnd(text, i)) {
      i = bracesEnd(text, i);
    } else if (
      isSpace(char) ||
      ";|&<>(){}\"'".includes(char) ||
      (char === backslash && after === "\n") ||
      text.startsWith("$(", i)
    ) {
      break;
    } else {
      i += 1;
    }
  }
  return Math.max(i, start + 1);
}

/**
 * The line that ends a heredoc: the first line from `from` that is the word, indented or not.
 * @param {string} text
 * @param {number} from A line start, or past the end.
 * @param {string} word
 * @returns {{ start: number, end: number } | null}
 */
function heredocEnd(text, from, word) {
  if (from > text.length) return null;
  let start = from;
  while (start <= text.length) {
    const found = text.indexOf("\n", start);
    const end = found < 0 ? text.length : found;
    if (text.slice(start, end).replace(/^[ \t]*/, "") === word) return { start, end };
    if (found < 0) break;
    start = found + 1;
  }
  return null;
}

/**
 * The command as tokens.
 * @param {string} source
 * @param {boolean} powershell
 * @returns {Token[]}
 */
export function tokens(source, powershell) {
  const text = source.replaceAll("\r\n", "\n");
  /** @type {Token[]} */
  const out = [];
  /** @type {string[]} */
  let heredocs = []; // the words that end the heredocs opened on this line
  let at = 0;
  let spaced = true;

  /** Takes the text from here to `end` as one token of `kind`. @param {string} kind @param {number} end */
  function add(kind, end) {
    out.push([kind, text.slice(at, end), spaced]);
    at = end;
    spaced = false;
    return true;
  }

  function blank() {
    const continuation = powershell ? "`\n" : "\\\n";
    if (text[at] === " " || text[at] === "\t") {
      at += 1;
    } else if (text.startsWith(continuation, at)) {
      at += 2;
    } else {
      return false;
    }
    spaced = true;
    return true;
  }

  function newline() {
    if (text[at] !== "\n") return false;
    add("nl", at + 1);
    for (const word of heredocs) {
      // their bodies start here, ahead of this line's end
      const found = heredocEnd(text, at, word);
      const end = found ? found.start : text.length;
      out.splice(out.length - 1, 0, ["doc", text.slice(at, end).replace(/\n+$/, ""), true]);
      at = found ? found.end + 1 : text.length;
    }
    heredocs = [];
    spaced = true;
    return true;
  }

  function comment() {
    if (powershell && text.startsWith("<#", at)) {
      const end = text.indexOf("#>", at);
      return add("comment", end < 0 ? text.length : end + 2);
    }
    const previous = out.length ? out[out.length - 1][0] : "";
    const starts = spaced || previous === "op" || previous === "nl" || previous === "open";
    if (text[at] !== "#" || !starts) return false;
    const end = text.indexOf("\n", at);
    return add("comment", end < 0 ? text.length : end);
  }

  function string() {
    const opening = text.slice(at, at + 3);
    if (powershell && (opening === "@'\n" || opening === '@"\n')) {
      const close = text.indexOf(`\n${text[at + 1]}@`, at + 2);
      const end = close < 0 ? text.length : close;
      out.push(["here", text.slice(at + 3, end), spaced]);
      at = Math.min(text.length, end + 3);
      spaced = false;
      return true;
    }
    if (text[at] !== '"' && text[at] !== "'") return false;
    return add("str", quoted(text, at, powershell));
  }

  function operator() {
    const char = text[at];
    const pair = text.slice(at, at + 2);
    if (!powershell) {
      const heredoc = matchAt(HEREDOC, text, at);
      if (heredoc) {
        heredocs.push(heredoc[2]);
        return add("redir", at + heredoc[0].length);
      }
    }
    if (pair === "&&" || pair === "||" || pair === "|&" || pair === ";;") return add("op", at + 2);
    const redirect = matchAt(REDIRECT, text, at);
    if (redirect && (!(char >= "0" && char <= "9") || spaced)) return add("redir", at + redirect[0].length);
    return ";|&".includes(char) && add("op", at + 1);
  }

  function bracket() {
    const char = text[at];
    const pair = text.slice(at, at + 2);
    if (pair === "$(" || pair === "@(" || (powershell && pair === "@{")) return add("open", at + 2);
    if (char === "(" || char === "{") return add("open", at + 1);
    return (char === ")" || char === "}") && add("close", at + 1);
  }

  const takers = [blank, newline, comment, string, operator, bracket];
  while (at < text.length) {
    if (!takers.some((take) => take())) add("word", wordEnd(text, at, powershell));
  }
  return out;
}
