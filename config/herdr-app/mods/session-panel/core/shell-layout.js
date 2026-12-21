// A PowerShell or bash command laid out for reading, for the session panel to draw: ported from
// `shell_layout.py` (`layout`, `runs` and what they lean on), which it replaces.
//
// `layout(command, powershell)` returns a list of lines. A line of the command is
// `{ depth, indent, op, words }`: one step of a chain, the operator that joins it to the step before,
// and its words, a word being the tokens written with no space between them as `[role, text]` pieces.
// `indent` is the column to draw it at: a statement starts its block's column, and a step joined to it
// stands two further in, its operator in the one between.
//
// A block of text that is not part of the chain (a here-string, a commit message, an inline program)
// follows its line as `{ depth, indent, body, cut, style, lang, spans }`, its rows coloured. The
// lines of an inline shell program carry `lang` too. `runs` says which languages a command runs.
//
// This is for the eye, not for running: it splits where a reader would, keeps quotes and brackets
// together, and shortens long paths.

import { length } from "./python-str.js";
import { bodyBlock, inlineProgram, languageOf, longStrings, scriptLanguage, statements } from "./script-blocks.js";
import { tokens } from "./shell-lexer.js";
import { paintedLine } from "./shell-painter.js";
import { split } from "./shell-splitter.js";

/** @import { Block } from "./script-blocks.js" */
/** @import { Painted } from "./shell-painter.js" */
/** @import { SplitLine } from "./shell-splitter.js" */

/**
 * One step of the laid out command.
 * @typedef {object} Step
 * @property {number} depth
 * @property {number} [indent]
 * @property {string} op
 * @property {Painted} words
 * @property {string} [lang]
 */

/** @typedef {Step | Block} Line */

/** The most lines of a command kept. */
export const MAX_LINES = 200;

// Commands that run another: the interpreter or script may be a later word of theirs.
const LAUNCHERS = new Set(["uv", "uvx", "wsl", "wsl.exe", "env", "sudo", "xargs", "timeout", "time", "nohup", "exec"]);
// What closes a block stands where the line that opened it does.
const CLOSERS = ["}", ")", "done", "fi", "esac", "else", "elif"];

/**
 * Indents what `do` and `then` open, which bash writes without brackets.
 * @param {SplitLine[]} lines Changed in place.
 */
export function indentBash(lines) {
  let opened = 0;
  for (const line of lines) {
    const first = "words" in line && line.words.length ? line.words[0][0][1] : "";
    if (["done", "fi", "esac", "else", "elif"].includes(first)) opened = Math.max(0, opened - 1);
    line.depth += opened;
    if (["do", "then", "else"].includes(first)) opened += 1;
  }
}

/**
 * Sets each line's `indent`, so that what starts at a block's column is always one statement.
 * @param {Line[]} lines Changed in place.
 */
export function place(lines) {
  /** @type {Map<number, number>} */
  let at = new Map(); // depth -> the column of the last line there
  for (const line of lines) {
    const depth = line.depth;
    const base = depth ? (at.get(depth - 1) ?? -1) + 1 : 0;
    if ("body" in line) {
      line.indent = base;
      continue;
    }
    const first = line.words[0][0][1];
    const column = at.get(depth);
    if (column !== undefined && CLOSERS.includes(first)) line.indent = column;
    // the first line of a block opens it, whatever joins it
    else line.indent = base + (line.op && column !== undefined ? 2 : 0);
    at = new Map([...at].filter(([each]) => each < depth));
    at.set(depth, line.indent);
  }
}

/**
 * An inline program: Python as a block, a shell's as steps of its own.
 * @param {string} language
 * @param {string} source
 * @param {number} depth
 * @returns {Line[]}
 */
export function programLines(language, source, depth) {
  if (language === "python") return [bodyBlock(depth, statements(source), "script", "python")];
  const powershell = language === "pwsh" || language === "powershell";
  const lang = powershell ? "powershell" : "bash";
  return layout(source, powershell, true).map((each) => ({
    ...each,
    depth: each.depth + depth,
    lang: ("lang" in each && each.lang) || lang,
  }));
}

/**
 * A command as lines: its steps and the blocks inside it.
 * @param {string} command
 * @param {boolean} powershell
 * @param {boolean} [nested] Whether this is a program inside a string, which is not looked into again.
 * @returns {Line[]}
 */
export function layout(command, powershell, nested = false) {
  /** @type {Line[]} */
  const out = [];
  const found = split(tokens(command, powershell));
  if (!powershell) indentBash(found);
  let message = false; // whether the line before commits, so a body after it is its message
  found.forEach((line, index) => {
    if ("body" in line) {
      const around = [...found.slice(Math.max(0, index - 1), index), ...found.slice(index + 1, index + 3)];
      const style = message ? "message" : "script";
      const language = message ? "" : scriptLanguage(line.body, around);
      out.push(bodyBlock(line.depth, line.body, style, language));
      return;
    }
    const program = nested ? null : inlineProgram(line);
    const strings = longStrings(line);
    const texts = line.words.map((word) => word[0][1]);
    message = texts.includes("commit") && ["-m", "-F", "--body", "-am"].some((flag) => texts.includes(flag));
    out.push({ depth: line.depth, op: line.op, words: paintedLine(line) });
    const below = line.depth + 1;
    for (const each of strings) out.push(bodyBlock(below, each, "script", scriptLanguage(each, [])));
    if (program) out.push(...programLines(program[0], program[1], below));
  });
  if (!nested) place(out);
  return out.slice(0, MAX_LINES);
}

/**
 * The language one line runs: its command's, or that of what a launcher or `&` is given.
 * @param {Line} line
 */
export function runBy(line) {
  const painted = "words" in line ? line.words : [];
  const words = painted.map((word) => word.map((piece) => piece[1]).join(""));
  for (const [index, word] of painted.entries()) {
    const role = word[0][0];
    /** @type {string[]} */
    let given;
    if (role === "op" && (words[index] === "&" || words[index] === ".")) given = words.slice(index + 1, index + 2);
    else if (role === "cmd") given = LAUNCHERS.has(words[index]) ? words.slice(index) : [words[index]];
    else continue;
    for (const each of given) {
      const lang = length(each) < 200 ? languageOf(each) : "";
      if (lang) return lang;
    }
  }
  return "";
}

/**
 * The script languages a laid out command runs, in the order it names them.
 * @param {Line[]} lines
 * @returns {string[]}
 */
export function runs(lines) {
  /** @type {Set<string>} */
  const seen = new Set();
  for (const line of lines) {
    for (const lang of [line.lang, runBy(line)]) if (lang) seen.add(lang);
  }
  return [...seen];
}
