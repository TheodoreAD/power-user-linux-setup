// A subagent's own transcript, read the way a turn is: its tokens, its calls and whether it has ended.
// Claude Code keeps one beside the session's, under `<session id>/subagents/`, with a `.meta.json`
// that names the tool call which started it.

import { isRecord } from "../shared/json.js";
import { asList, asRecord, or, pyStr, truthy } from "./python.js";
import { epochSeconds, parseRecord } from "./records.js";
import { newCall } from "./tool-calls.js";
import { atLine, markResults } from "./turns.js";
import { countUsage, noTokens } from "./usage.js";

/** @import { Agent, Json } from "./types.js" */

/** The call by which a background subagent delivers its report. */
export const HANDBACK = "SubagentHandback";

/** @returns {Agent} */
export function newAgent() {
  return {
    offset: 0,
    lines: 0,
    big: false,
    quiet: 0,
    call_at: {},
    tokens: noTokens(),
    start: null,
    end: null,
    call: null,
    type: "",
    model: "",
    ended: false,
    running: false,
    calls: [],
    tool_index: {},
  };
}

/**
 * One record of a subagent's own transcript: its tokens, its calls and whether it has ended.
 * @param {{ counted: Record<string, number> }} state
 * @param {Agent} seen changed in place
 * @param {Json} record
 * @param {import("./types.js").CallAt | null} [at] where the record is in the file, when the reader knows
 */
export function addAgentRecord(state, seen, record, at = null) {
  if (record.type === "user") {
    // The same result marking as for a turn: the subagent is one turn of its own.
    markResults({ tool_index: seen.tool_index, turns: [seen] }, record);
  }
  if (record.type !== "assistant") return;
  countUsage(state.counted, seen.tokens, record);
  seen.end = or(epochSeconds(record.timestamp), seen.end);
  const message = asRecord(record.message);
  seen.model = pyStr(or(message.model, seen.model));
  seen.ended = message.stop_reason === "end_turn";
  for (const block of asList(message.content)) {
    if (!isRecord(block) || block.type !== "tool_use") continue;
    const tool = pyStr(block.name);
    const args = asRecord(or(block.input, {}));
    const callId = pyStr(block.id);
    // Even the handback is a call a row can open, though it is not shown as one of the subagent's work.
    if (at !== null) seen.call_at[callId] = at;
    if (tool === HANDBACK) {
      // its report, not a piece of its work
      seen.ended = true;
      continue;
    }
    seen.tool_index[callId] = [0, seen.calls.length];
    seen.calls.push(newCall(tool, callId, args));
  }
}

/**
 * What Claude Code wrote beside a subagent's transcript: the tool use that started it, its type, and
 * for one that runs in the background whether it has finished.
 * @param {string | null} text the file's text, null when there is none
 * @returns {Json}
 */
export function agentMeta(text) {
  if (text === null) return {};
  try {
    return asRecord(JSON.parse(text));
  } catch (error) {
    if (error instanceof SyntaxError) return {};
    throw error;
  }
}

/**
 * Reads complete lines of a subagent's transcript into what is known of it.
 * @param {{ counted: Record<string, number> }} state
 * @param {Agent} seen changed in place
 * @param {readonly string[]} lines
 * @param {import("./types.js").Placed} [placed] where `lines` are in the file
 */
export function feedAgent(state, seen, lines, placed) {
  for (const [index, line] of lines.entries()) {
    const record = parseRecord(line);
    if (record === null) continue;
    // Not the first record: the transcript opens with attachments copied from the session, which keep
    // the times they had there.
    if (seen.start === null && (record.type === "user" || record.type === "assistant")) {
      seen.start = epochSeconds(record.timestamp);
    }
    addAgentRecord(state, seen, record, atLine(placed, index));
  }
}

/**
 * Whether a background subagent is still at work. A background subagent's call gets its result at
 * launch, so only this says it still runs.
 * @param {Json} meta
 * @param {Agent} seen
 * @returns {boolean}
 */
export function isRunning(meta, seen) {
  return meta.requestShape === "background" && !truthy(meta.finished) && !seen.ended;
}
