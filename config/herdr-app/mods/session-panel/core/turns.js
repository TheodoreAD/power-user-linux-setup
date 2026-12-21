// A transcript's records, turned into the prompts of a session and what happened under each. The
// state is plain JSON, the same shape the Python helper cached, so that what one run learned is kept
// for the next and only what was appended is read again.

import { getOr, isRecord } from "../shared/json.js";
import { stripSpace } from "../shared/text.js";
import { asList, asRecord, numeric, or, pyStr, truthy } from "./python.js";
import {
  epochSeconds,
  excerpt,
  firstLine,
  noteTitle,
  PROMPT_CHARS,
  PROMPT_EXCERPT_CHARS,
  parseRecord,
  turnStart,
} from "./records.js";
import { kindOf, newCall } from "./tool-calls.js";
import { countUsage, noTokens, TOKENS } from "./usage.js";

/** @import { Json, ResultSink, SessionState, Turn } from "./types.js" */

export const CACHE_VERSION = 15; // 14: a line cursor beside the byte offset; 15: where each call sits (call_at)
export const HOUR = 3600;
const REPLY_CHARS = 2000;
const EARLIER_REPLIES = 20; // of a turn, newest kept, each cut shorter than the last reply
const EARLIER_CHARS = 1200;

/** @returns {SessionState} */
export function emptyState() {
  return {
    version: CACHE_VERSION,
    offset: 0,
    lines: 0,
    big: false,
    call_at: {},
    turns: [],
    tool_index: {},
    titles: {},
    cwd: null,
    counted: {}, // message ids whose tokens are in
    last: null, // the session's newest model call of its own: model, effort, context, cache
    agent_calls: {}, // tool use id of a subagent call -> the turn that made it
    agents: {}, // subagent transcript -> how far it was read and what it used
  };
}

/**
 * @param {string} text
 * @param {number | null} stamp
 * @param {unknown} key
 * @returns {Turn}
 */
function newTurn(text, stamp, key) {
  return {
    id: key,
    start: stamp,
    end: stamp,
    prompt: firstLine(text, PROMPT_CHARS),
    full: excerpt(text, PROMPT_EXCERPT_CHARS),
    calls: [],
    reply: "",
    replied: null,
    earlier: [], // the replies before it, oldest first
    tokens: noTokens(),
    agent_tokens: noTokens(), // from a transcript that keeps its subagents' records inline
  };
}

/**
 * Keeps what the newest model call says about the session: what it ran on and what it held.
 * @param {SessionState} state
 * @param {Json} record
 */
function noteCall(state, record) {
  const message = asRecord(record.message);
  const usage = message.usage;
  if (!isRecord(usage)) return;
  const before = state.last;
  const written = asRecord(usage.cache_creation);
  // A call that wrote nothing keeps the lifetime of what was written before it.
  let hour = truthy(written.ephemeral_1h_input_tokens);
  if (!hour && !truthy(written.ephemeral_5m_input_tokens)) hour = before?.cache_seconds === HOUR;
  let context = 0;
  for (const name of /** @type {const} */ (["in", "write", "read"])) context += numeric(usage[TOKENS[name]]);
  state.last = {
    at: epochSeconds(record.timestamp),
    model: pyStr(or(message.model, or(before?.model, ""))),
    effort: pyStr(or(record.effort, or(before?.effort, ""))),
    context,
    cache_seconds: hour ? HOUR : 300,
  };
}

/**
 * @param {import("./types.js").Placed | undefined} placed
 * @param {number} index which of the lines
 * @returns {import("./types.js").CallAt | null}
 */
export function atLine(placed, index) {
  const offset = placed?.offsets[index];
  return placed === undefined || offset === undefined ? null : [placed.line + index, offset];
}

/**
 * Adds an assistant record to the turn it belongs to: its replies and its tool calls.
 * @param {SessionState} state
 * @param {Turn} turn
 * @param {Json} record
 * @param {import("./types.js").CallAt | null} at where the record is, when the reader knows
 */
function addAssistant(state, turn, record, at) {
  for (const block of asList(asRecord(record.message).content)) {
    if (!isRecord(block)) continue;
    if (block.type === "text" && stripSpace(pyStr(getOr(block, "text", ""))) !== "") {
      if (turn.reply !== "") {
        const before = { at: turn.replied, text: excerpt(turn.reply, EARLIER_CHARS) };
        turn.earlier = [...turn.earlier, before].slice(-EARLIER_REPLIES);
      }
      turn.reply = excerpt(pyStr(block.text), REPLY_CHARS);
      turn.replied = epochSeconds(record.timestamp);
    }
    if (block.type !== "tool_use") continue;
    const tool = pyStr(block.name);
    const args = asRecord(or(block.input, {}));
    const callId = pyStr(block.id);
    state.tool_index[callId] = [state.turns.length - 1, turn.calls.length];
    if (at !== null) state.call_at[callId] = at;
    turn.calls.push(newCall(tool, callId, args));
    if (kindOf(tool) === "agent") state.agent_calls[callId] = state.turns.length - 1;
  }
}

/**
 * A tool result ends its call. One that is an error means the call, an edit say, failed.
 * @param {ResultSink} state changed in place
 * @param {Json} record
 */
export function markResults(state, record) {
  for (const block of asList(asRecord(record.message).content)) {
    if (!isRecord(block) || block.type !== "tool_result") continue;
    const id = pyStr(block.tool_use_id);
    const where = Object.hasOwn(state.tool_index, id) ? state.tool_index[id] : undefined;
    if (where === undefined) continue;
    delete state.tool_index[id];
    const call = state.turns[where[0]]?.calls[where[1]];
    if (call) {
      call.done = true;
      call.failed = truthy(block.is_error);
    }
  }
}

/**
 * Adds the transcript records in `lines` to `state`, which holds the turns found so far.
 * @param {SessionState} state changed in place
 * @param {readonly string[]} lines
 * @param {import("./types.js").Placed} [placed] where `lines` are in the file, to remember where each call is
 */
export function feed(state, lines, placed) {
  const turns = state.turns;
  for (const [index, line] of lines.entries()) {
    const at = atLine(placed, index);
    const record = parseRecord(line);
    if (record === null) continue;
    if (truthy(record.cwd)) state.cwd = pyStr(record.cwd);
    noteTitle(state.titles, record);
    const start = turnStart(record);
    const newest = turns[turns.length - 1];
    if (start) {
      // The panel keys what is open by this, so no two turns may share one.
      const key = or(record.uuid, or(record.promptId, turns.length));
      turns.push(newTurn(start[0], start[1], key));
    } else if (newest && truthy(record.isSidechain)) {
      countUsage(state.counted, newest.agent_tokens, record);
    } else if (newest) {
      const stamp = epochSeconds(record.timestamp);
      const kind = record.type;
      if (stamp !== null && (kind === "assistant" || kind === "user")) newest.end = stamp;
      if (kind === "assistant") {
        countUsage(state.counted, newest.tokens, record);
        noteCall(state, record);
        addAssistant(state, newest, record, at);
      } else if (kind === "user") {
        markResults(state, record);
      }
    }
  }
}
