// A command's tokens as lines: ported from `shell_layout.py`'s `Splitter`. A new line starts at each
// operator and line end, inside a broken block, and at each arm of a `case`.

import { length } from "./python-str.js";

/** @import { Token } from "./shell-lexer.js" */

/** Longest `{ … }` kept on one line. */
export const BLOCK_CHARS = 70;

/**
 * One step of a chain: how it is joined to the one before, and its words, a word being the tokens
 * written with no space between them. `arm` marks a `case` pattern; `bodies` are the heredoc bodies
 * and here-strings that follow it, taken out into lines of their own by `split`.
 * @typedef {object} StepLine
 * @property {number} depth
 * @property {string} op
 * @property {Token[][]} words
 * @property {boolean} [arm]
 * @property {string[]} [bodies]
 */

/**
 * A block that is not part of the chain: a heredoc, a here-string.
 * @typedef {{ depth: number, body: string }} BodyLine
 */

/** @typedef {StepLine | BodyLine} SplitLine */

/**
 * Whether the `{` at `start` holds enough to be broken over lines.
 * @param {Token[]} found
 * @param {number} start
 */
export function broken(found, start) {
  let depth = 0;
  let size = 0;
  for (const [kind, text] of found.slice(start)) {
    depth += (kind === "open" ? 1 : 0) - (kind === "close" ? 1 : 0);
    if (!depth) break;
    if (kind === "nl" || kind === "here" || (kind === "op" && (text === ";" || text === "&&" || text === "||"))) {
      return true;
    }
    size += length(text) + 1;
  }
  return size > BLOCK_CHARS;
}

/**
 * The tokens as lines.
 * @param {Token[]} found
 * @returns {SplitLine[]}
 */
export function split(found) {
  /** @type {StepLine[]} */
  const lines = [];
  /** @type {StepLine} */
  let line = { depth: 0, op: "", words: [] };
  let depth = 0;
  /** @type {boolean[]} */
  const blocks = []; // for each open bracket, whether it was broken over lines
  /** @type {boolean[]} */
  const cases = []; // for each open `case`, whether a pattern is being read
  /** @type {StepLine[]} */
  const waiting = []; // lines whose heredoc's body is yet to come

  /** @param {string} [op] */
  function flush(op = "") {
    if (line.words.length) {
      lines.push(line);
    } else {
      // nothing yet: a line that ends in `|` carries it to the next
      op = op || line.op;
    }
    line = { depth, op, words: [] };
  }

  /** Starts a new line `by` levels further in. @param {number} by */
  function indent(by) {
    flush();
    depth += by;
    line.depth = depth;
  }

  /** @param {Token} token */
  function put(token) {
    if (line.words.length && !token[2]) line.words[line.words.length - 1].push(token);
    else line.words.push([token]);
  }

  /** @param {StepLine} step @param {string} body */
  function addBody(step, body) {
    if (!step.bodies) step.bodies = [];
    step.bodies.push(body);
  }

  /** Takes the token if it shapes a bash `case`, whose patterns use `|` and `)` their own way. @param {Token} token */
  function ofACase(token) {
    const [kind, text, spaced] = token;
    const words = line.words;
    if (kind === "word" && text === "in" && words.length && words[0][0][1] === "case") {
      put(token);
      cases.push(true);
      indent(1);
    } else if (!cases.length) {
      return false;
    } else if (cases[cases.length - 1] && text === "|") {
      put(["punct", text, spaced]);
    } else if (cases[cases.length - 1] && text === ")") {
      if (blocks.length) blocks.pop(); // the `(` a pattern may open with
      put(token);
      line.arm = true;
      cases[cases.length - 1] = false;
      indent(1);
    } else if (text === ";;") {
      indent(cases[cases.length - 1] ? 0 : -1);
      cases[cases.length - 1] = true;
    } else if (kind === "word" && text === "esac") {
      indent(cases.pop() ? -1 : -2);
      put(token);
    } else {
      return false;
    }
    return true;
  }

  /** @param {number} index @param {Token} token */
  function group(index, token) {
    const [kind, text, spaced] = token;
    if (kind === "here") {
      put(["str", "@'…'", spaced]);
      addBody(line, text);
    } else if (kind === "open") {
      const over = text === "{" && !blocks.includes(false) && broken(found, index);
      put(token);
      blocks.push(over);
      if (over) indent(1);
    } else {
      if (blocks.length && blocks.pop()) indent(-1);
      put(token);
    }
  }

  /** @param {Token} token */
  function plain(token) {
    const [kind, text] = token;
    const inline = blocks.includes(false); // inside a block kept on its line, nothing splits
    if (kind === "nl") {
      if (!inline) flush();
    } else if (kind === "op" && !inline && text === "&" && line.words.length) {
      put(token); // sent to the background: it ends its line
      flush();
    } else if (kind === "op" && !inline && text !== "&") {
      flush(text.startsWith(";") ? "" : text);
    } else {
      put(token);
      if (kind === "redir" && text.startsWith("<<") && text !== "<<<") waiting.push(line);
    }
  }

  found.forEach((token, index) => {
    const kind = token[0];
    if (kind === "doc") {
      const opener = waiting.shift();
      if (opener) addBody(opener, token[1]);
    } else if (ofACase(token)) {
      // taken
    } else if (kind === "open" || kind === "close" || kind === "here") {
      group(index, token);
    } else {
      plain(token);
    }
  });
  flush();

  /** @type {SplitLine[]} */
  const out = [];
  for (const step of lines) {
    const bodies = step.bodies ?? [];
    delete step.bodies;
    out.push(step);
    for (const body of bodies) out.push({ depth: step.depth + 1, body });
  }
  return out;
}
