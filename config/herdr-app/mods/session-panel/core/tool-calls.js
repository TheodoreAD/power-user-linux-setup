// What a tool call is, for the timeline: its kind (which is how the panel groups and colours it), the
// one line that says what it was about, and for an edit the lines it changed.

import { getOr, isRecord } from "../shared/json.js";
import { SPACE_CLASS, splitTextLines, stripSpace } from "../shared/text.js";
import { lineCounts } from "./line-diff.js";
import { asList, asRecord, or, pyStr, truthy } from "./python.js";
import { firstLine } from "./records.js";
import { patternSpans } from "./search-patterns.js";
import { layout, runs } from "./shell-layout.js";

/** @import { Call, Json } from "./types.js" */

export const LABEL_CHARS = 160;

// What a tool call does. Anything else is "other".
/** @type {Record<string, string[]>} */
const KINDS = {
  shell: ["Bash", "PowerShell", "Monitor"],
  edit: ["Edit", "MultiEdit", "Write", "NotebookEdit"],
  read: ["Read", "NotebookRead", "LSP"],
  search: ["Grep", "Glob"],
  web: ["WebFetch", "WebSearch"],
  agent: ["Agent", "Task", "Workflow"],
  ask: ["AskUserQuestion"],
};
/** @type {Map<string, string>} */
const KIND_OF = new Map(Object.entries(KINDS).flatMap(([kind, tools]) => tools.map((tool) => [tool, kind])));

// The program a command line starts with, after PowerShell's call operator and a `cd` out of the way.
// Python's `\s` and `\w` are Unicode, so the classes are written out.
const SPACE = `[${SPACE_CLASS}]`;
const PROGRAM = new RegExp(
  `^${SPACE}*(?:(?:cd|Set-Location)${SPACE}+(?:"[^"]*"|'[^']*'|[^${SPACE_CLASS}]+)${SPACE}*(?:&&|;)${SPACE}*)?(?:&${SPACE}*)?["']?([A-Za-z][\\p{L}\\p{N}_.-]*)`,
  "u",
);

/**
 * @param {string} tool
 * @returns {string} the kind of a tool: shell, edit, read, search, web, agent, ask or other
 */
export function kindOf(tool) {
  return KIND_OF.get(tool) ?? "other";
}

/**
 * A command's first line that does something: not blank and not only a comment.
 * @param {string} command
 * @returns {string}
 */
export function commandLabel(command) {
  const telling = splitTextLines(command)
    .map(stripSpace)
    .find((line) => line !== "" && !line.startsWith("#"));
  return firstLine(telling || command, LABEL_CHARS);
}

/**
 * @param {string} command
 * @returns {string} the program the command's label starts with, or nothing
 */
export function commandProgram(command) {
  return PROGRAM.exec(commandLabel(command))?.[1] ?? "";
}

/**
 * `str(args.get(key, ""))`: the field as text, `None` where it is null.
 * @param {Json} args
 * @param {string} key
 * @returns {string}
 */
function field(args, key) {
  return pyStr(getOr(args, key, ""));
}

/**
 * The one line that says what a tool call was about.
 * @param {string} tool
 * @param {Json} args
 * @returns {string}
 */
export function callLabel(tool, args) {
  const kind = kindOf(tool);
  if (kind === "shell") return commandLabel(field(args, "command"));
  if (kind === "edit" || kind === "read") {
    return pyStr(or(args.file_path, or(args.notebook_path, or(args.filePath, tool))));
  }
  if (kind === "search") {
    const where = truthy(args.path) ? `  in ${pyStr(args.path)}` : "";
    return firstLine(field(args, "pattern"), LABEL_CHARS) + where;
  }
  if (kind === "web") return firstLine(pyStr(or(args.url, or(args.query, tool))), LABEL_CHARS);
  if (kind === "agent") return firstLine(pyStr(or(args.description, or(args.subagent_type, tool))), LABEL_CHARS);
  if (kind === "ask") {
    const asked = asList(args.questions)
      .filter(isRecord)
      .map((question) => field(question, "question"));
    return firstLine(asked.join(" · "), LABEL_CHARS) || tool;
  }
  const name = (tool.startsWith("mcp__") ? tool.slice(5) : tool).replaceAll("__", " · ");
  const detail = pyStr(or(args.skill, or(args.description, or(args.query, ""))));
  return firstLine(stripSpace(`${name}  ${detail}`), LABEL_CHARS);
}

/**
 * The file a tool call changes with the lines it adds and removes, or null.
 * @param {string} tool
 * @param {Json} args
 * @returns {[string, number, number] | null}
 */
export function fileChange(tool, args) {
  const path = or(args.file_path, args.notebook_path);
  if (typeof path !== "string") return null;
  if (tool === "Edit") return [path, ...lineCounts(field(args, "old_string"), field(args, "new_string"))];
  if (tool === "MultiEdit") {
    const edits = Array.isArray(args.edits) ? args.edits : [];
    const pairs = edits.map((edit) =>
      lineCounts(field(asRecord(edit), "old_string"), field(asRecord(edit), "new_string")),
    );
    return [path, sum(pairs.map((pair) => pair[0])), sum(pairs.map((pair) => pair[1]))];
  }
  if (tool === "Write") return [path, splitTextLines(field(args, "content")).length, 0];
  return [path, splitTextLines(field(args, "new_source")).length, 0]; // NotebookEdit
}

/**
 * @param {number[]} numbers
 * @returns {number}
 */
function sum(numbers) {
  return numbers.reduce((total, one) => total + one, 0);
}

/**
 * The lines of a command, laid out as the view draws them.
 * @param {string} tool
 * @param {string} command
 */
export function commandLayout(tool, command) {
  return layout(command, tool !== "Bash");
}

/**
 * @param {string} tool
 * @param {string} callId
 * @param {Json} args
 * @returns {Call}
 */
export function newCall(tool, callId, args) {
  const kind = kindOf(tool);
  /** @type {Call} */
  const call = { id: callId, tool, kind, label: callLabel(tool, args), failed: false, done: false };
  if (kind === "shell") {
    const command = field(args, "command");
    call.desc = firstLine(pyStr(or(args.description, "")), LABEL_CHARS);
    call.program = commandProgram(command);
    call.runs = runs(commandLayout(tool, command));
  } else if (kind === "search") {
    const pattern = firstLine(field(args, "pattern"), LABEL_CHARS);
    call.spans = patternSpans(pattern, tool === "Glob");
  } else if (kind === "edit") {
    const change = fileChange(tool, args);
    if (change) [, call.added, call.removed] = change;
  }
  return call;
}
