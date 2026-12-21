// Tool calls in full, read from the transcript when the panel opens a row: the command or arguments,
// the output and, for an edit, the changed lines. A transcript is read in pieces, never whole, and a
// call that a subagent made is found in that subagent's own transcript.

import { addReport, readCalls, reportOf } from "../core/call-details.js";
import { pyStr } from "../core/python.js";
import { agentMeta } from "../core/subagents.js";
import { transcriptOf } from "./sessions.js";
import { readAppended, subagentFiles, TranscriptGone } from "./transcripts.js";

/** @import { Json } from "../core/types.js" */
/** @import { Host } from "./host-type.js" */
/** @import { Store } from "./store.js" */

/**
 * Hands every complete line of a file to `onLines`, in pieces.
 * @param {Host} host
 * @param {string} path
 * @param {(lines: string[]) => void} onLines
 * @returns {Promise<void>}
 */
async function eachLine(host, path, onLines) {
  try {
    await readAppended(host, path, { offset: 0, lines: 0, big: false }, onLines);
  } catch (error) {
    if (!(error instanceof TranscriptGone)) throw error; // a file that is not there has no lines
  }
}

/**
 * A background subagent's result in the main transcript only says that it was launched; what it
 * reported is in its own transcript.
 * @param {Host} host
 * @param {string} transcript
 * @param {Record<string, Json>} found changed in place
 * @param {boolean} full
 * @returns {Promise<void>}
 */
async function addReports(host, transcript, found, full) {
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
    /** @type {string[]} */
    const lines = [];
    await eachLine(host, file.path, (more) => lines.push(...more));
    addReport(entry, reportOf(lines), meta, full);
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
  const paths = [transcript, ...(await subagentFiles(host, transcript)).map((file) => file.path)];
  for (const path of paths) {
    if (request.call.every((id) => Object.hasOwn(found, id))) break;
    await eachLine(host, path, (lines) => {
      readCalls(lines, request.call, full, found);
    });
  }
  await addReports(host, transcript, found, full);
  return { calls: request.call.filter((id) => Object.hasOwn(found, id)).map((id) => found[id]) };
}
