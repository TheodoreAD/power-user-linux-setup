// One tool call in full, for the row the person opens: the command or arguments, the output cut to a
// size a window can hold, and for an edit the changed lines. The output is what the terminal showed,
// so colour codes are gone and a line redrawn in place is only what was written last.

import { getOr, isRecord } from "../shared/json.js";
import { lengthOf, splitTextLines, stripEnd, stripSpace } from "../shared/text.js";
import { DIFF_LINES, unifiedDiff } from "./line-diff.js";
import { asList, asRecord, jsonDumps, or, pyStr, truthy } from "./python.js";
import { parseRecord } from "./records.js";
import { HANDBACK } from "./subagents.js";
import { commandLayout, kindOf } from "./tool-calls.js";

/** @import { Json } from "./types.js" */

// How much of a call's output `call` gives: lines and characters, without and with --full.
export const OUTPUT_CAP = /** @type {const} */ ([200, 20_000]);
export const FULL_OUTPUT_CAP = /** @type {const} */ ([4000, 400_000]);
const LINE_CHARS = 600;

const ESC = "\\x1b";
const BEL = "\\x07";
const ANSI = new RegExp(`${ESC}(?:\\[[0-?]*[ -/]*[@-~]|\\][^${BEL}${ESC}]*(?:${BEL}|${ESC}\\\\)|[@-_])`, "gu");
const TRAILING_CR = /\r+$/u;

/**
 * Terminal output as it reads: no colour codes, and only what was written last on a line that was
 * redrawn.
 * @param {string} text
 * @returns {string}
 */
export function plain(text) {
  const clean = text.replaceAll("\r\n", "\n").replace(ANSI, "");
  return clean
    .split("\n")
    .map((line) => {
      const bare = line.replace(TRAILING_CR, "");
      return bare.slice(bare.lastIndexOf("\r") + 1);
    })
    .join("\n");
}

/**
 * @param {string} text
 * @param {number} count code points
 * @returns {string[]}
 */
function codePoints(text, count) {
  return Array.from(text).slice(0, count);
}

/**
 * The start and the end of a long output, with what was left out said in between.
 * @param {string} text
 * @param {number} lines
 * @param {number} chars
 * @returns {{ text: string, lines: number }}
 */
export function capped(text, lines, chars) {
  let every = stripEnd(text)
    .split("\n")
    .map((line) =>
      line.length <= LINE_CHARS || lengthOf(line) <= LINE_CHARS
        ? line
        : `${codePoints(line, LINE_CHARS - 1).join("")}…`,
    );
  const total = stripSpace(text) !== "" ? every.length : 0;
  const head = Math.floor((lines * 3) / 4);
  if (every.length > lines) {
    every = [...every.slice(0, head), `… ${every.length - lines} lines cut …`, ...every.slice(-(lines - head))];
  }
  let joined = every.join("\n");
  if (joined.length > chars && lengthOf(joined) > chars) {
    const points = Array.from(joined);
    joined = `${points.slice(0, Math.floor((chars * 3) / 4)).join("")}\n… cut …\n${points.slice(Math.floor(-chars / 4)).join("")}`;
  }
  return { text: total > 0 ? joined : "", lines: total };
}

/**
 * An edit as `[sign, line]` rows: `+`, `-`, a space for context and `@` between hunks.
 * @param {string} tool
 * @param {Json} args
 * @returns {[string, string][]}
 */
export function diffLines(tool, args) {
  if (tool === "Write") return splitTextLines(pyStr(getOr(args, "content", ""))).map((line) => ["+", line]);
  if (tool === "NotebookEdit") return splitTextLines(pyStr(getOr(args, "new_source", ""))).map((line) => ["+", line]);
  /** @type {[string, string][]} */
  const rows = [];
  const edits = Array.isArray(args.edits) && args.edits.length > 0 ? args.edits : [args];
  for (const edit of edits) {
    const one = asRecord(edit);
    const old = splitTextLines(pyStr(getOr(one, "old_string", "")));
    const replacement = splitTextLines(pyStr(getOr(one, "new_string", "")));
    if (old.length + replacement.length > DIFF_LINES) {
      rows.push(...old.map((line) => /** @type {[string, string]} */ (["-", line])));
      rows.push(...replacement.map((line) => /** @type {[string, string]} */ (["+", line])));
      continue;
    }
    for (const line of unifiedDiff(old, replacement, 2).slice(2)) {
      rows.push(line.startsWith("@@") ? ["@", ""] : [line.slice(0, 1), line.slice(1)]);
    }
  }
  return rows;
}

/**
 * What a call was given, as text.
 * @param {string} tool
 * @param {Json} args
 * @returns {string}
 */
export function inputText(tool, args) {
  const kind = kindOf(tool);
  if (kind === "shell") return pyStr(getOr(args, "command", ""));
  if (kind === "edit") return "";
  if (kind === "agent" && truthy(args.prompt)) return pyStr(args.prompt);
  return Object.entries(args)
    .map(([key, value]) => `${key}: ${typeof value === "string" ? value : jsonDumps(value)}`)
    .join("\n");
}

/**
 * @param {unknown} content a tool result's content: text, or blocks
 * @returns {string}
 */
export function resultText(content) {
  if (typeof content === "string") return content;
  return asList(content)
    .filter(isRecord)
    .map((block) => (block.type === "text" ? pyStr(getOr(block, "text", "")) : `[${pyStr(block.type)}]`))
    .join("\n");
}

/**
 * Adds to `found` each wanted call a transcript's lines hold: the call as made, and what came back.
 * @param {readonly string[]} lines the lines of one transcript, without their line breaks
 * @param {readonly string[]} wanted tool use ids
 * @param {boolean} full much more of a long output
 * @param {Record<string, Json>} [found] changed in place, and returned
 * @returns {Record<string, Json>}
 */
export function readCalls(lines, wanted, full, found = {}) {
  const [lineCap, charCap] = full ? FULL_OUTPUT_CAP : OUTPUT_CAP;
  for (const line of lines) {
    if (!wanted.some((id) => line.includes(id))) continue;
    for (const block of asList(asRecord(asRecord(parseRecord(line)).message).content)) {
      if (!isRecord(block)) continue;
      const callId = block.type === "tool_use" ? pyStr(block.id) : "";
      if (block.type === "tool_use" && wanted.includes(callId)) {
        const tool = pyStr(block.name);
        const args = asRecord(or(block.input, {}));
        /** @type {Json} */
        const entry = {
          id: callId,
          tool,
          kind: kindOf(tool),
          input: capped(inputText(tool, args), ...FULL_OUTPUT_CAP).text,
        };
        Object.assign(entry, { output: "", lines: 0, failed: false, done: false });
        if (entry.kind === "shell") entry.script = commandLayout(tool, pyStr(getOr(args, "command", "")));
        if (entry.kind === "edit") entry.diff = diffLines(tool, args).slice(0, lineCap);
        found[callId] = entry;
      } else if (block.type === "tool_result") {
        const resultId = pyStr(block.tool_use_id);
        const entry = Object.hasOwn(found, resultId) ? found[resultId] : undefined;
        if (entry === undefined) continue;
        const output = capped(plain(resultText(block.content)), lineCap, charCap);
        Object.assign(entry, { output: output.text, lines: output.lines, done: true, failed: truthy(block.is_error) });
      }
    }
  }
  return found;
}

/**
 * What a subagent reported: what it handed back, else the last thing it wrote.
 * @param {readonly string[]} lines the lines of its transcript
 * @returns {string}
 */
export function reportOf(lines) {
  let report = "";
  for (const line of lines) {
    const record = parseRecord(line);
    if (record === null) continue;
    const content = asRecord(record.message).content;
    if (record.type !== "assistant" || !Array.isArray(content)) continue;
    for (const block of content) {
      const one = asRecord(block);
      if (one.type === "tool_use" && one.name === HANDBACK) {
        const input = asRecord(or(one.input, {}));
        return pyStr(getOr(input, "message", ""));
      }
      if (one.type === "text" && stripSpace(pyStr(getOr(one, "text", ""))) !== "") report = pyStr(one.text);
    }
  }
  return report;
}

/**
 * A background subagent's result in the main transcript only says that it was launched; this puts what
 * it reported in its place.
 * @param {Json} entry the call, changed in place
 * @param {string} report
 * @param {Json} meta the subagent's meta file
 * @param {boolean} full
 */
export function addReport(entry, report, meta, full) {
  const [lines, chars] = full ? FULL_OUTPUT_CAP : OUTPUT_CAP;
  const output = capped(report, lines, chars);
  Object.assign(entry, { output: output.text, lines: output.lines, report: true });
  const running = meta.requestShape === "background" && !truthy(meta.finished);
  entry.done = output.text !== "" || !running;
}
