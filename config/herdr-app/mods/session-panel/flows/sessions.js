// Finding a session, and the prompt timeline of one. A session is found from a Herdr terminal's shell
// pid through the process tree, from Claude Code's own record of each session that runs; or by its id,
// or by its transcript's path. A terminal that shows a background session (`claude attach <id>`) has
// only the attach process under it, so there the session is the one whose record has that id.

import { present, stampOf } from "../core/present.js";
import { asRecord, or, pyStr } from "../core/python.js";
import { TranscriptGone } from "../shared/append-reader.js";
import { findTranscript, runningClaudeSessions } from "../shared/claude-files.js";
import { isRecord } from "../shared/json.js";
import { descendsFrom } from "../shared/process-tree.js";
import { baseName } from "../shared/text.js";
import { readFacts } from "./facts.js";
import { loadSession } from "./transcripts.js";

/** @import { Json } from "../core/types.js" */
/** @import { Host } from "./host-type.js" */
/** @import { Store } from "./store.js" */

/** How long which session runs under a terminal is believed without looking at the process table again. */
export const PID_MS = 60_000;
export const DEFAULT_LIMIT = 50;

/**
 * @typedef {object} SessionRequest
 * @property {number} [pid] the pid of a Herdr terminal's shell
 * @property {string} [id] a session id
 * @property {string} [transcript] a transcript file
 * @property {number} [limit] newest prompts to show, 0 for all
 * @property {string} [known] the stamp of the answer the caller already has
 */

/**
 * @param {Host} host
 * @param {Store} store
 * @param {string} sessionId
 * @returns {Promise<string | undefined>} where its transcript is
 */
export async function transcriptOf(host, store, sessionId) {
  const kept = store.transcripts.get(sessionId);
  if (kept !== undefined && (await host.exists(kept))) return kept;
  store.transcripts.delete(sessionId);
  const found = await findTranscript(host, sessionId);
  if (found !== undefined) store.transcripts.set(sessionId, found);
  return found;
}

/**
 * The most recently updated running session whose process runs under `pid`, else the one a `claude
 * attach` under it shows. Which one that is only changes when a session starts or ends, so the process
 * table is not read at every poll: what is kept is the session's record, which is read again for its
 * status.
 * @param {Host} host
 * @param {Store} store
 * @param {number} pid
 * @returns {Promise<Json | undefined>}
 */
export async function sessionForPid(host, store, pid) {
  const now = host.now();
  const kept = store.pids.get(pid);
  if (kept !== undefined && now - kept.at < PID_MS) {
    const text = await host.readText(`${host.home}/.claude/sessions/${kept.recordPid}.json`);
    try {
      const record = text === null ? null : JSON.parse(text);
      if (isRecord(record) && record.sessionId === kept.sessionId) return record;
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
  }
  store.pids.delete(pid);
  const { sessions, parents, attached } = await runningClaudeSessions(host);
  let under = sessions.filter((record) => descendsFrom(Number(record.pid), pid, parents));
  if (under.length === 0) {
    const shown = new Set([...attached].filter(([viewer]) => descendsFrom(viewer, pid, parents)).map(([, id]) => id));
    under = sessions.filter((record) => record.jobId !== undefined && shown.has(record.jobId));
  }
  /** @type {Json | undefined} */
  let best;
  for (const record of under) {
    if (best === undefined || Number(or(record.updatedAt, 0)) > Number(or(best.updatedAt, 0))) best = { ...record };
  }
  if (best !== undefined)
    store.pids.set(pid, { recordPid: pyStr(best.pid), sessionId: pyStr(best.sessionId), at: now });
  return best;
}

/**
 * The prompt timeline of one session.
 * @param {Host} host
 * @param {Store} store
 * @param {SessionRequest} request
 * @returns {Promise<Json>} what the panel draws, or `{ error }`
 */
export async function sessionFlow(host, store, request) {
  const limit = request.limit ?? DEFAULT_LIMIT;
  /** @type {string | undefined} */
  let transcript;
  /** @type {unknown} */
  let status = null;
  if (request.pid) {
    const record = await sessionForPid(host, store, request.pid);
    if (record === undefined) return { error: "no running Claude Code session under that process" };
    transcript = await transcriptOf(host, store, pyStr(record.sessionId));
    status = asRecord(record).status ?? null;
  } else if (request.id) {
    transcript = await transcriptOf(host, store, request.id);
  } else if (request.transcript) {
    transcript = request.transcript;
  }
  if (transcript === undefined) return { error: "transcript not found" };
  let state;
  try {
    state = await loadSession(host, store, transcript);
  } catch (error) {
    if (error instanceof TranscriptGone) return { error: "transcript not found" };
    throw error;
  }
  const session = baseName(transcript).replace(/\.[^.]*$/u, "");
  const stamp = stampOf(state, session, limit);
  // Outside the stamp: git, the clock and the limits move while the transcript stands still.
  const facts = await readFacts(host, store, state, session);
  const body = request.known === stamp ? { unchanged: true } : present(state, limit, host.home);
  return { session, status, stamp, facts, ...body };
}
