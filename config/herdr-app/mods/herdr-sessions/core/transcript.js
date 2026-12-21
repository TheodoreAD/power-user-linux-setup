// What an agent session has been doing, read from a Claude Code transcript: one record per line of
// JSON. The namer works on turns: what was asked, what came of it, and how many tools ran.

import { parseIsoInstant } from "../shared/iso-time.js";
import { isRecord } from "../shared/json.js";
import { cut, squeeze, stripSpace, textOf } from "../shared/text.js";

export const PROMPT_CHARS = 300;
export const REPLY_CHARS = 160;
export const RECAP_CHARS = 600;
const MARKS = ['"type":"user"', '"type":"assistant"', '"queued_command"', '"away_summary"'];
const NOT_A_PROMPT = ["isSidechain", "isMeta", "isCompactSummary", "isVisibleInTranscriptOnly"];

/**
 * @typedef {object} Turn
 * @property {number} at epoch milliseconds, 0 when the record had no readable time
 * @property {string} prompt what the person asked, cut to PROMPT_CHARS
 * @property {string} reply the last thing said in answer, cut to REPLY_CHARS
 * @property {number} calls how many tools ran for it
 */

/**
 * @typedef {object} ParsedTranscript
 * @property {Turn[]} turns
 * @property {string} recap the latest away summary, cut to RECAP_CHARS
 */

/**
 * The text of one line, squeezed to one line and cut: Python's `one_line`.
 * @param {unknown} text
 * @param {number} limit characters
 * @returns {string}
 */
export function oneLine(text, limit) {
  return cut(squeeze(textOf(text)), limit);
}

/**
 * What the person typed in a transcript record.
 * @param {Record<string, unknown>} record
 * @returns {string | undefined} undefined when the record holds no typed request
 */
export function typed(record) {
  /** @type {unknown} */
  let content;
  if (record.type === "attachment") {
    const attached = isRecord(record.attachment) ? record.attachment : {};
    if (attached.type !== "queued_command" || attached.commandMode !== "prompt") return undefined;
    content = attached.prompt;
  } else if (record.type === "user") {
    if (NOT_A_PROMPT.some((flag) => record[flag])) return undefined;
    content = isRecord(record.message) ? record.message.content : undefined;
  } else {
    return undefined;
  }
  if (Array.isArray(content)) {
    const blocks = content.filter(isRecord);
    if (blocks.some((block) => block.type === "tool_result")) return undefined;
    content = blocks
      .filter((block) => block.type === "text")
      .map((block) => (Object.hasOwn(block, "text") ? textOf(block.text) : ""))
      .join(" ");
  }
  const text = squeeze(textOf(content));
  return text === "" || text.startsWith("<") || text.startsWith("[Request interrupted") ? undefined : text;
}

/**
 * The instant a record happened, from its timestamp.
 * @param {Record<string, unknown>} record
 * @returns {number} epoch milliseconds; 0 for a missing or unreadable timestamp, and for one with no offset
 */
export function moment(record) {
  if (typeof record.timestamp !== "string") return 0;
  try {
    return parseIsoInstant(record.timestamp);
  } catch (error) {
    if (error instanceof RangeError) return 0; // not a timestamp: the turn has no time
    throw error;
  }
}

/**
 * The turn with an assistant record added to it: a tool counted, or the last text said.
 * @param {Turn} turn
 * @param {Record<string, unknown>} record
 * @returns {Turn}
 */
export function answered(turn, record) {
  const content = isRecord(record.message) ? record.message.content : undefined;
  let { calls, reply } = turn;
  for (const block of Array.isArray(content) ? content : []) {
    if (!isRecord(block)) continue;
    if (block.type === "tool_use") calls += 1;
    else if (block.type === "text" && stripSpace(textOf(block.text)) !== "") reply = oneLine(block.text, REPLY_CHARS);
  }
  return { ...turn, calls, reply };
}

/**
 * A parser fed the lines of a transcript in order, in as many pieces as it is read in. The state is
 * the turns so far, because an answer belongs to the request before it, however far back that was.
 * @returns {{ feed: (lines: readonly string[]) => void, result: () => ParsedTranscript }}
 */
export function createParser() {
  /** @type {Turn[]} */
  const turns = [];
  let recap = "";
  return {
    feed(lines) {
      for (const line of lines) {
        if (!MARKS.some((mark) => line.includes(mark))) continue;
        /** @type {unknown} */
        let record;
        try {
          record = JSON.parse(line);
        } catch (error) {
          if (error instanceof SyntaxError) continue; // not JSON: a cut line or a damaged one
          throw error;
        }
        if (!isRecord(record) || record.isSidechain) continue;
        if (record.subtype === "away_summary") {
          recap = textOf(record.content);
          continue;
        }
        const said = typed(record);
        const last = turns[turns.length - 1];
        if (said) turns.push({ at: moment(record), prompt: cut(said, PROMPT_CHARS), reply: "", calls: 0 });
        else if (last && record.type === "assistant") turns[turns.length - 1] = answered(last, record);
      }
    },
    result() {
      return { turns: [...turns], recap: cut(recap, RECAP_CHARS) };
    },
  };
}

/**
 * The turns in these transcript lines, and the latest recap.
 * @param {readonly string[]} lines
 * @returns {ParsedTranscript}
 */
export function parseLines(lines) {
  const parser = createParser();
  parser.feed(lines);
  return parser.result();
}

/**
 * The lines of a text: Python's `bytes.splitlines()`, which breaks on `\n`, `\r\n` and a lone `\r`.
 * @param {string} text
 * @returns {string[]}
 */
export function splitLines(text) {
  // Without a carriage return the two splits are the same, and the regex one costs about 140 ns a
  // character in Herdr's engine (286 ms for two megabytes, over half the time the engine allows a
  // script), where a plain split takes nothing. Transcripts hold a raw `\r` only if the file does.
  const lines = text.includes("\r") ? text.split(/\r\n|\r|\n/u) : text.split("\n");
  if (lines[lines.length - 1] === "") lines.pop();
  return lines;
}

/**
 * Whether the person named the session with `/rename`: a record of that kind is anywhere in it.
 * @param {string} text
 * @returns {boolean}
 */
export function mentionsRename(text) {
  return text.includes('"custom-title"');
}
