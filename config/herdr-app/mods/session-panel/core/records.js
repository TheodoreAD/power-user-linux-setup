// Reading one transcript record: what the user typed in it, when it was written, and what names the
// session. A record or a field this does not know is skipped, never an error: the files are
// undocumented and change between Claude Code versions.

import { parseIsoInstant } from "../shared/iso-time.js";
import { getOr, isRecord } from "../shared/json.js";
import { cut, lengthOf, splitTextLines, stripSpace } from "../shared/text.js";
import { asRecord, pyStr, truthy } from "./python.js";

/** @import { Json } from "./types.js" */

export const PROMPT_CHARS = 200;
export const PROMPT_EXCERPT_CHARS = 1200;

// Text Claude Code puts in a user record that the user did not type.
const NOT_A_PROMPT = [
  "<local-command",
  "<system-reminder",
  "<task-notification",
  "<bash-",
  "Caveat:",
  "[Request interrupted",
];
// Slash commands that steer Claude Code itself and ask the agent for nothing.
const HOUSEKEEPING = new Set([
  "/clear",
  "/compact",
  "/config",
  "/context",
  "/cost",
  "/effort",
  "/exit",
  "/help",
  "/model",
  "/rename",
  "/resume",
  "/status",
  "/usage",
]);
// Claude Code wraps pasted text in these; the words inside are what the prompt says.
const PASTE_TAG = /<\/?pasted_content\b[^>]*>/gu;
const COMMAND_NAME = /<command-name>\s*([\s\S]*?)\s*<\/command-name>/u;
const COMMAND_ARGS = /<command-args>\s*([\s\S]*?)\s*<\/command-args>/u;
const TITLE_RECORDS = new Map([
  ["custom-title", "customTitle"],
  ["agent-name", "agentName"],
  ["ai-title", "aiTitle"],
]);

/**
 * The first line of the text that says something, cut to `limit` characters.
 * @param {string} text
 * @param {number} limit
 * @returns {string}
 */
export function firstLine(text, limit) {
  const line =
    splitTextLines(text)
      .map(stripSpace)
      .find((one) => one !== "") ?? "";
  return lengthOf(line) <= limit ? line : `${cut(line, limit - 1)}…`;
}

/**
 * The text with its line breaks, cut at `limit` characters.
 * @param {string} text
 * @param {number} limit
 * @returns {string}
 */
export function excerpt(text, limit) {
  const whole = stripSpace(text);
  return lengthOf(whole) <= limit ? whole : `${cut(whole, limit - 1)}…`;
}

/**
 * A record's ISO timestamp as Unix seconds, or null when it has none. A time with no offset is null
 * too: the Python read it in the machine's own zone, which no other machine can reproduce.
 * @param {unknown} stamp
 * @returns {number | null}
 */
export function epochSeconds(stamp) {
  if (typeof stamp !== "string") return null;
  try {
    return parseIsoInstant(stamp) / 1000;
  } catch (error) {
    if (error instanceof RangeError) return null;
    throw error;
  }
}

/**
 * What the user typed in this record, or null when it is not a prompt of theirs. Tool results, the
 * harness's own notes, a compaction summary and a subagent's conversation are all user records too.
 * @param {Json} record
 * @returns {string | null}
 */
export function promptText(record) {
  if (record.type !== "user") return null;
  for (const flag of ["isSidechain", "isMeta", "isCompactSummary", "isVisibleInTranscriptOnly"]) {
    if (truthy(record[flag])) return null;
  }
  const content = asRecord(record.message).content;
  let text;
  if (Array.isArray(content)) {
    const blocks = content.filter(isRecord);
    if (blocks.some((block) => block.type === "tool_result")) return null;
    text = blocks
      .filter((block) => block.type === "text")
      .map((block) => pyStr(getOr(block, "text", "")))
      .join("\n");
  } else if (typeof content === "string") {
    text = content;
  } else {
    return null;
  }
  text = stripSpace(text);
  const name = COMMAND_NAME.exec(text);
  if (name) {
    // a slash command or a skill the user invoked
    const command = name[1] ?? "";
    if (HOUSEKEEPING.has(command)) return null;
    const args = COMMAND_ARGS.exec(text);
    return stripSpace(`${command} ${args ? args[1] : ""}`);
  }
  if (text === "" || NOT_A_PROMPT.some((start) => text.startsWith(start))) return null;
  return stripSpace(text.replace(PASTE_TAG, ""));
}

/**
 * A prompt the user sent while the agent was working, which arrives as an attachment.
 * @param {Json} record
 * @returns {string | null}
 */
export function queuedPrompt(record) {
  const attachment = record.attachment;
  if (record.type !== "attachment" || !isRecord(attachment)) return null;
  if (attachment.type !== "queued_command" || attachment.commandMode !== "prompt") return null;
  const origin = attachment.origin;
  const text = attachment.prompt;
  if (isRecord(origin) && origin.kind !== "human") return null;
  return typeof text === "string" && stripSpace(text) !== "" ? stripSpace(text) : null;
}

/**
 * The prompt this record is and when it was sent, or null when it is not one.
 * @param {Json} record
 * @returns {[string, number | null] | null}
 */
export function turnStart(record) {
  const text = promptText(record);
  if (text !== null) return [text, epochSeconds(record.timestamp)];
  const queued = queuedPrompt(record);
  if (queued === null) return null;
  const sent = epochSeconds(asRecord(record.attachment).timestamp);
  return [queued, truthy(sent) ? sent : epochSeconds(record.timestamp)];
}

/**
 * One transcript line as a record, or null for a line that is not one.
 * @param {string} line
 * @returns {Json | null}
 */
export function parseRecord(line) {
  try {
    const record = JSON.parse(line);
    return isRecord(record) ? record : null;
  } catch (error) {
    if (error instanceof SyntaxError) return null;
    throw error;
  }
}

/**
 * Remembers a record that names the session. `/rename` writes custom-title and wins.
 * @param {Record<string, string>} titles changed in place
 * @param {Json} record
 */
export function noteTitle(titles, record) {
  const type = pyStr(record.type);
  const field = TITLE_RECORDS.get(type);
  const value = field === undefined ? undefined : record[field];
  if (typeof value === "string") titles[type] = value;
}

/**
 * @param {Record<string, string>} titles
 * @returns {string | null} the name the person gave, else the agent's, else the generated one
 */
export function bestTitle(titles) {
  return titles["custom-title"] || titles["agent-name"] || titles["ai-title"] || (titles["ai-title"] ?? null);
}
