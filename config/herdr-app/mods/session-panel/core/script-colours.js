// The tokens of a script, each with its role: ported from `shell_layout.py`'s `python_colours` and
// `shell_colours`. The Python half is only as good as the lexer behind it (`python-lexer.js`), and a
// script cut short keeps the tokens read before the cut.

import { isKeyword, pythonTokens } from "./python-lexer.js";
import { strip } from "./python-str.js";
import { tokens } from "./shell-lexer.js";
import { roles } from "./shell-painter.js";

/** @import { PythonToken } from "./python-lexer.js" */
/** @import { Token } from "./shell-lexer.js" */

/** A piece of a script with its role. @typedef {[role: string, text: string]} Coloured */

/**
 * The role of the token at `index` of a Python text.
 * @param {PythonToken[]} found
 * @param {number} index
 */
export function pythonRole(found, index) {
  const [kind, text] = found[index];
  if (kind === "STRING" || kind.startsWith("FSTRING")) return "str";
  if (kind === "COMMENT") return "comment";
  if (kind === "NUMBER") return "num";
  if (kind !== "NAME") return "text";
  if (isKeyword(text)) return "kw";
  const after = index + 1 < found.length ? found[index + 1][1] : "";
  const before = index ? found[index - 1][1] : "";
  return after === "(" || before === "def" || before === "class" ? "cmd" : "text";
}

/**
 * Each token of a Python text with its role, as far as it can be read.
 * @param {string} source
 * @returns {Coloured[]}
 */
export function pythonColours(source) {
  const { tokens: found } = pythonTokens(source);
  /** @type {Coloured[]} */
  const out = [];
  found.forEach(([, text], index) => {
    if (strip(text)) out.push([pythonRole(found, index), text]);
  });
  return out;
}

/**
 * Each token of a shell script with its role.
 * @param {string} source
 * @param {boolean} powershell
 * @returns {Coloured[]}
 */
export function shellColours(source, powershell) {
  /** @type {Coloured[]} */
  const out = [];
  /** @type {Token[]} */
  let statement = [];
  for (const token of [...tokens(source, powershell), /** @type {Token} */ (["nl", "\n", false])]) {
    if (token[0] !== "nl" && token[0] !== "op") {
      statement.push(token);
      continue;
    }
    for (const word of roles(
      statement.map((each) => [each]),
      false,
    )) {
      for (const [role, text] of word) out.push([role, text]);
    }
    statement = [];
    if (token[0] === "op") out.push(["op", token[1]]);
  }
  return out;
}
