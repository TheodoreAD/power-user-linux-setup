// Tool calls in full, read from the transcript when the panel opens a row: the command or arguments,
// the output and, for an edit, the changed lines. A transcript is read in pieces, never whole, and a
// call that a subagent made is found in that subagent's own transcript.
//
// Where a call is was written down when its transcript was parsed (`call_at`: its line and byte), so a
// row opens by reading from there until its result is in, not by scanning a file that can be hundreds of
// megabytes from the top for every click. A call the parse did not place, or with no parse to go by, is
// looked for from the top, as it was before positions were kept.

import { addReport, readCalls, reportReader } from "../core/call-details.js";
import { pyStr } from "../core/python.js";
import { agentMeta, isRunning } from "../core/subagents.js";
import { readAppended, TranscriptGone, TranscriptRewritten } from "../shared/append-reader.js";
import { DataError, HostError } from "../shared/errors.js";
import { transcriptOf } from "./sessions.js";
import { loadSession, subagentFiles } from "./transcripts.js";

/** @import { Agent, CallAt, Json, SessionState } from "../core/types.js" */
/** @import { Cursor } from "../shared/append-reader.js" */
/** @import { Host } from "./host-type.js" */
/** @import { Store } from "./store.js" */

/**
 * Hands every complete line of a file, from a cursor, to `onLines`, in pieces.
 * @param {Host} host
 * @param {string} path
 * @param {Cursor} from
 * @param {(lines: string[]) => void | false} onLines
 * @returns {Promise<void>}
 */
async function eachLine(host, path, from, onLines) {
  try {
    await readAppended(host, path, from, onLines);
  } catch (error) {
    // A file that is not there, or was replaced since the parse, has no lines to give.
    if (!(error instanceof TranscriptGone || error instanceof TranscriptRewritten)) throw error;
  }
}

/** @returns {Cursor} the top of a file */
const top = () => ({ offset: 0, lines: 0, big: false });

/**
 * @param {readonly CallAt[]} places
 * @param {boolean} big whether the file is read by byte range
 * @returns {Cursor} the earliest of them: the line before it is what the reader has consumed
 */
function earliest(places, big) {
  const [line, offset] = places.reduce((best, one) => (one[0] < best[0] ? one : best));
  return { offset, lines: line - 1, big };
}

/**
 * Which file each wanted call is in, and where to start reading it.
 * @param {SessionState | null} state what the parse knows, if it could be had
 * @param {string} transcript
 * @param {readonly { name: string, path: string }[]} files the subagents' transcripts
 * @param {readonly string[]} wanted
 * @returns {{ path: string, ids: string[], from: Cursor }[]}
 */
function plan(state, transcript, files, wanted) {
  if (state === null) {
    return [transcript, ...files.map((file) => file.path)].map((path) => ({ path, ids: [...wanted], from: top() }));
  }
  /** @type {{ path: string, ids: string[], from: Cursor }[]} */
  const reads = [];
  const placed = wanted.filter((id) => Object.hasOwn(state.call_at, id));
  const inAgents = new Set();
  for (const file of files) {
    const agent = Object.hasOwn(state.agents, file.name) ? state.agents[file.name] : undefined;
    const ids = agent ? wanted.filter((id) => Object.hasOwn(agent.call_at, id)) : [];
    if (!agent || ids.length === 0) continue;
    for (const id of ids) inAgents.add(id);
    reads.push({
      path: file.path,
      ids,
      from: earliest(
        ids.map((id) => agent.call_at[id]),
        agent.big,
      ),
    });
  }
  // A call the parse did not place (one in a record it does not index, or past where it stopped) could be
  // anywhere in the main transcript, so it is looked for from the top, as before positions were kept.
  const unseen = wanted.filter((id) => !placed.includes(id) && !inAgents.has(id));
  /** @type {CallAt[]} */
  const places = placed.map((id) => state.call_at[id]);
  if (unseen.length > 0) places.push([1, 0]);
  if (places.length > 0)
    reads.unshift({ path: transcript, ids: [...placed, ...unseen], from: earliest(places, state.big) });
  return reads;
}

/**
 * Where to start reading for a subagent's report: at the newest of it the parse saw, or where the parse
 * stopped when it saw none.
 * @param {Agent | undefined} agent
 * @returns {Cursor}
 */
function reportFrom(agent) {
  if (agent?.report === undefined) return top();
  if (agent.report.at !== null) return earliest([agent.report.at], agent.big);
  return { offset: agent.offset, lines: agent.lines, big: agent.big };
}

/**
 * A background subagent's result in the main transcript only says that it was launched; what it
 * reported is in its own transcript.
 * @param {Host} host
 * @param {SessionState | null} state what the parse knows, if it could be had
 * @param {string} transcript
 * @param {Record<string, Json>} found changed in place
 * @param {boolean} full
 * @returns {Promise<void>}
 */
async function addReports(host, state, transcript, found, full) {
  const asked = new Set(
    Object.entries(found)
      .filter(([, entry]) => entry.kind === "agent")
      .map(([id]) => id),
  );
  if (asked.size === 0) return;
  for (const file of await subagentFiles(host, transcript)) {
    const meta = agentMeta(await host.readText(file.meta));
    const callId = pyStr(meta.toolUseId);
    const entry = asked.has(callId) ? found[callId] : undefined;
    if (entry === undefined) continue;
    const agent = state !== null && Object.hasOwn(state.agents, file.name) ? state.agents[file.name] : undefined;
    const report = reportReader();
    await eachLine(host, file.path, reportFrom(agent), report.feed);
    addReport(entry, report.text(), isRunning(meta, agent ?? { ended: false }), full);
  }
}

/**
 * The calls named in `wanted`, each with its arguments and output, in the order asked.
 * @param {Host} host
 * @param {Store} store
 * @param {{ id: string, call: readonly string[], full?: boolean }} request
 * @returns {Promise<Json>}
 */
export async function callFlow(host, store, request) {
  const transcript = await transcriptOf(host, store, request.id);
  if (transcript === undefined) return { error: "transcript not found" };
  const full = request.full ?? false;
  /** @type {Record<string, Json>} */
  const found = {};
  const files = await subagentFiles(host, transcript);
  /** @type {SessionState | null} */
  let state = null;
  try {
    state = await loadSession(host, store, transcript);
  } catch (error) {
    // Without a parse every file is read from its top, as before call positions were kept.
    if (!(error instanceof DataError || error instanceof HostError)) throw error;
  }
  for (const read of plan(state, transcript, files, request.call)) {
    if (read.ids.every((id) => Object.hasOwn(found, id))) continue;
    await eachLine(host, read.path, read.from, (lines) => {
      readCalls(lines, read.ids, full, found);
      // The result of every call asked of this file is in: nothing further down can change them.
      return read.ids.every((id) => Object.hasOwn(found, id) && found[id].done === true) ? false : undefined;
    });
  }
  await addReports(host, state, transcript, found, full);
  return { calls: request.call.filter((id) => Object.hasOwn(found, id)).map((id) => found[id]) };
}
