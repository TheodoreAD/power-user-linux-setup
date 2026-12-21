// Blocks of a command that are not part of its chain (a here-string, a commit message, an inline
// program) and the language a command or a script is in: ported from `shell_layout.py`'s "blocks" and
// "programs inside a string" sections.

import { length, SPACE, slice, strip, stripNewlines, WORD } from "./python-str.js";
import { pythonColours, shellColours } from "./script-colours.js";

/** @import { Token } from "./shell-lexer.js" */
/** @import { Piece } from "./search-patterns.js" */
/** @import { SplitLine, StepLine } from "./shell-splitter.js" */
/** @import { Coloured } from "./script-colours.js" */

/**
 * A block of text under its step: the text, its rows as pieces, how many lines were left out, what
 * kind of block it is (`script` or `message`) and the language of a script (`python`, `powershell`,
 * `bash` or none). `indent` is set when the whole command has been laid out.
 * @typedef {object} Block
 * @property {number} depth
 * @property {number} [indent]
 * @property {string} body
 * @property {Piece[][]} spans
 * @property {number} cut
 * @property {string} style
 * @property {string} lang
 */

/** The most lines of one block kept; the view shows its first few until asked for all. */
export const BODY_LINES = 400;
/** The longest row of a block kept. */
export const ROW_CHARS = 1000;
/** A program or a string longer than this gets a block of its own. */
export const INLINE_CHARS = 42;

// Each ends where the Python's `$` does: at the end, or before a last newline.
const END = String.raw`(?=\n?$)`;
const SHELLS = new RegExp(String.raw`(?:^|[\\/])(bash|zsh|sh|dash|pwsh|powershell)(?:\.exe)?${END}`);
const PYTHONS = new RegExp(String.raw`(?:^|[\\/])(python[\p{Nd}.]*|py)(?:\.exe)?${END}`, "u");
const RUNS_A_STRING = new RegExp(`^-(?:[a-z]*c|Command)${END}`);
const SCRIPT_FILE = new RegExp(String.raw`\.(py|ps1|sh|bash|zsh)['"]?${END}`);
/** @type {Record<string, string>} */
const EXTENSIONS = { py: "python", ps1: "powershell", sh: "bash", bash: "bash", zsh: "bash" };

// What a script with no file name to go by looks like. `\w` and `\s` are spelled out as Python reads
// them, `\b` as the test it is, and a line ends only at `\n` (see `sniffable`).
const W = `[${WORD}]`;
const S = `[${SPACE}]`;
const SNIFF = /** @type {const} */ ([
  ["python", new RegExp(`^#![^\\n]*python|^(?:from [${WORD}.]+ import |import ${W}|def ${W}+\\(|class ${W}+)`, "mu")],
  [
    "powershell",
    new RegExp(`^${S}*\\$[${WORD}:]+${S}*=|(?:^|[^${WORD}])(?:Get|Set|New|Remove|Select|Where)-[A-Z]${W}+`, "mu"),
  ],
  ["bash", new RegExp(`^#![^\\n]*sh(?!${W})|^${S}*(?:set -[a-z]|export ${W}+=|echo |if \\[)`, "mu")],
]);

/**
 * The language a word of a command runs: an interpreter's, or a script file's.
 * @param {string} word
 */
export function languageOf(word) {
  if (PYTHONS.test(word)) return "python";
  const shell = SHELLS.exec(word);
  if (shell) return shell[1] === "pwsh" || shell[1] === "powershell" ? "powershell" : "bash";
  const file = SCRIPT_FILE.exec(word);
  return file ? EXTENSIONS[file[1]] : "";
}

/**
 * What a here-string holds: named by what takes it on the lines around, else by its look.
 * @param {string} body
 * @param {SplitLine[]} around
 */
export function scriptLanguage(body, around) {
  for (const line of around) {
    if (!("words" in line)) continue;
    for (const word of line.words) {
      const lang = languageOf(word.map((token) => token[1]).join(""));
      if (lang) return lang;
    }
  }
  // JavaScript's `^` also starts a line after a carriage return or U+2028; Python's does not.
  const sniffable = body.replace(/[\r\u2028\u2029]/g, "\v");
  for (const [lang, pattern] of SNIFF) if (pattern.test(sniffable)) return lang;
  return "";
}

/**
 * The text's rows as `[role, text]` pieces, spacing included.
 * @param {string} source
 * @param {Coloured[]} coloured
 * @returns {Piece[][]}
 */
export function spans(source, coloured) {
  /** @type {Piece[][]} */
  const rows = [[]];
  let at = 0;
  /** @param {string} role @param {string} piece */
  function put(role, piece) {
    piece.split("\n").forEach((part, number) => {
      if (number) rows.push([]);
      if (part) rows[rows.length - 1].push([role, part]);
    });
  }
  for (const [role, token] of coloured) {
    const found = source.indexOf(token, at);
    if (found < 0) continue;
    put("text", source.slice(at, found));
    put(role, token);
    at = found + token.length;
  }
  put("text", source.slice(at));
  return rows;
}

/**
 * A block of text under its step, its rows coloured as the language says.
 * @param {number} depth
 * @param {string} body
 * @param {string} style
 * @param {string} [lang]
 * @returns {Block}
 */
export function bodyBlock(depth, body, style, lang = "") {
  const rows = stripNewlines(body).split("\n");
  const shown = rows
    .slice(0, BODY_LINES)
    .map((row) => (length(row) <= ROW_CHARS ? row : `${slice(row, 0, ROW_CHARS)}…`));
  const source = shown.join("\n");
  /** @type {Coloured[]} */
  let coloured = [];
  if (lang === "python") coloured = pythonColours(source);
  else if (lang) coloured = shellColours(source, lang === "powershell");
  return { depth, body: source, spans: spans(source, coloured), cut: rows.length - shown.length, style, lang };
}

/**
 * An inline Python program with each statement on its own line.
 * @param {string} program
 */
export function statements(program) {
  let out = "";
  let depth = 0;
  let quote = "";
  let i = 0;
  while (i < program.length) {
    let char = program[i];
    let step = quote && char === "\\" ? 2 : 1;
    if (quote) {
      if (char === quote) quote = "";
    } else if (char === ";" && !depth) {
      char = "\n";
      step = 1;
      while (program[i + step] === " ") step += 1;
    } else {
      quote = char === '"' || char === "'" ? char : "";
      depth += ("([{".includes(char) ? 1 : 0) - (")]}".includes(char) ? 1 : 0);
    }
    out += step === 2 && char === "\\" ? program.slice(i, i + 2) : char;
    i += step;
  }
  return strip(out);
}

/**
 * Takes the program out of `python -c '…'` or `bash -lc '…'`: its language and its text.
 * @param {StepLine} line
 * @returns {[language: string, source: string] | null}
 */
export function inlineProgram(line) {
  let language = "";
  let flagged = false;
  for (const word of line.words) {
    const [kind, text, spaced] = word[0];
    const worth = length(text) > INLINE_CHARS || [";", "|", "&&", "\n"].some((mark) => text.includes(mark));
    if (flagged && kind === "str" && length(text) > 2 && worth) {
      word[0] = ["str", `${text[0]}…${text[0]}`, spaced];
      return [language, slice(text, 1, -1)];
    }
    flagged = Boolean(language) && kind === "word" && RUNS_A_STRING.test(text);
    if (kind === "word") {
      const shell = PYTHONS.test(text) ? null : SHELLS.exec(text);
      if (PYTHONS.test(text)) language = "python";
      else if (shell) language = shell[1];
    }
  }
  return null;
}

/**
 * Takes the strings that run over several lines out of a line's words: each would stretch its step to
 * the height of the whole string.
 * @param {StepLine} line
 * @returns {string[]}
 */
export function longStrings(line) {
  /** @type {string[]} */
  const taken = [];
  for (const word of line.words) {
    word.forEach((/** @type {Token} */ token, index) => {
      const [kind, text, spaced] = token;
      if (kind === "str" && strip(text).includes("\n") && length(text) > INLINE_CHARS) {
        word[index] = ["str", `${text[0]}…${text[0]}`, spaced];
        taken.push(slice(text, 1, -1));
      }
    });
  }
  return taken;
}
