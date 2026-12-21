// Reading a transcript. One can be hundreds of megabytes, the mod may read a text file of 1 MiB at most,
// and one `exec` returns 8 MiB at most, silently cut. So a file is read in pieces from byte offsets,
// each cut back to a line end, and what is wanted of it is kept as it goes: the parse of what was read
// is remembered in memory and now and then written under the app's data folder, with the byte offset it
// reached, so that a run reads only what was appended since.

import { or, pyStr } from "../core/python.js";
import { agentMeta, feedAgent, isRunning, newAgent } from "../core/subagents.js";
import { CACHE_VERSION, emptyState, feed } from "../core/turns.js";
import { DataError, HostError } from "../shared/errors.js";
import { isRecord } from "../shared/json.js";
import { READ_LIMIT_BYTES } from "../shared/os-access.js";
import { baseName, utf8Length } from "../shared/text.js";
import { keepState } from "./store.js";

/** @import { Host } from "./host-type.js" */
/** @import { SessionState } from "../core/types.js" */
/** @import { Store } from "./store.js" */

export const CHUNK_BYTES = 4 * 1024 * 1024;

/**
 * Characters of a read parsed before the clock is looked at again. A piece of this size parses in a few
 * tens of milliseconds in Herdr's engine, so the slice cannot pass SLICE_MS by much.
 */
export const PIECE_CHARS = 64 * 1024;

/**
 * How long the script runs before it pauses. Herdr's engine stops a script that runs for about half a
 * second without handing control back, with no error and no way to catch it: the task simply never
 * finishes (probed 2026-12-21: 300 ms went through, 600 ms did not). So no stretch of work here may
 * come near that, and a long job is a series of short ones with `host.pause()` between them.
 */
export const SLICE_MS = 60;

/** The transcript is not there. */
export class TranscriptGone extends DataError {}

/**
 * The complete lines written to a file after `offset`, in pieces, and where the last of them ends. A
 * last line that has no line break yet is not read: it may still be being written. Parsing a read in
 * one go could outrun the engine's time limit, so it is cut into pieces, with a pause whenever a
 * slice has used up SLICE_MS.
 * @param {Host} host
 * @param {string} path
 * @param {number} offset
 * @param {number} size the file's size when it was last measured
 * @param {(lines: string[]) => void} onLines
 * @param {number} [budget] bytes to read at most, rounded up to whole pieces
 * @returns {Promise<number>}
 */
export async function readAppended(host, path, offset, size, onLines, budget = Number.POSITIVE_INFINITY) {
  let at = offset;
  let want = CHUNK_BYTES;
  let sliceStart = host.now();
  while (at < size && at - offset < budget) {
    const text = await host.readFrom(path, at, want);
    sliceStart = host.now();
    if (text.length === 0) break;
    const lastBreak = text.lastIndexOf("\n");
    if (lastBreak < 0) {
      if (at + utf8Length(text) >= size) break; // the end of the file, and its line is not finished
      if (want >= READ_LIMIT_BYTES) throw new DataError(`a line of ${path} is longer than ${READ_LIMIT_BYTES} bytes`);
      want = Math.min(want * 2, READ_LIMIT_BYTES);
      continue;
    }
    want = CHUNK_BYTES;
    let from = 0;
    while (from <= lastBreak) {
      const target = from + PIECE_CHARS;
      const end = target >= lastBreak ? lastBreak : text.indexOf("\n", target);
      const piece = text.slice(from, end + 1);
      // Not splitlines(): that also splits on characters that can sit inside a JSON string.
      const lines = piece.split("\n");
      lines.pop(); // the piece ends with a break, so what follows it is nothing
      onLines(lines);
      at += utf8Length(piece);
      from = end + 1;
      if (host.now() - sliceStart >= SLICE_MS) {
        await host.pause();
        sliceStart = host.now();
      }
    }
  }
  return at;
}

/**
 * @param {string} a
 * @param {string} b
 * @returns {number} the order of two paths by their parts, as Python orders `Path`s
 */
function byParts(a, b) {
  const left = a.split("/");
  const right = b.split("/");
  for (let i = 0; i < Math.min(left.length, right.length); i++) {
    const x = left[i] ?? "";
    const y = right[i] ?? "";
    if (x !== y) return x < y ? -1 : 1;
  }
  return left.length - right.length;
}

/**
 * @param {string} transcript
 * @returns {string} the folder of the subagents' transcripts that sits beside it
 */
export function subagentFolder(transcript) {
  return `${transcript.replace(/\.[^./\\]*$/u, "")}/subagents`;
}

/**
 * @param {Host} host
 * @param {string} transcript
 * @returns {Promise<{ name: string, path: string, meta: string, size: number }[]>} its subagents'
 *   transcripts, in order, with the files that say what each is
 */
export async function subagentFiles(host, transcript) {
  const folder = subagentFolder(transcript);
  const listed = await host.listTree(folder);
  return listed
    .map((file) => ({
      name: file.name,
      path: `${folder}/${file.name}`,
      meta: `${folder}/${file.name.replace(/\.[^./]*$/u, "")}.meta.json`,
      size: file.size,
    }))
    .sort((a, b) => byParts(a.name, b.name));
}

/**
 * Counts what the session's subagents have used since the last run.
 * @param {Host} host
 * @param {SessionState} state
 * @param {string} transcript
 * @returns {Promise<boolean>} true when one had more
 */
async function readAgents(host, state, transcript) {
  let grew = false;
  for (const file of await subagentFiles(host, transcript)) {
    const seen = Object.hasOwn(state.agents, file.name) ? state.agents[file.name] : undefined;
    const agent = seen ?? newAgent();
    state.agents[file.name] = agent;
    // One that has ended, whose file stopped growing and whose meta file was read, has nothing more to say.
    if (agent.call !== null && agent.ended && !agent.running && file.size <= agent.offset) continue;
    const meta = agentMeta(await host.readText(file.meta));
    agent.call = or(agent.call, meta.toolUseId === undefined ? null : pyStr(meta.toolUseId));
    agent.type = pyStr(or(meta.agentType, ""));
    if (file.size > agent.offset) {
      try {
        const offset = await readAppended(host, file.path, agent.offset, file.size, (lines) =>
          feedAgent(state, agent, lines),
        );
        grew = grew || offset !== agent.offset;
        agent.offset = offset;
      } catch (error) {
        if (!(error instanceof HostError || error instanceof DataError)) throw error; // gone since it was listed
      }
    }
    const running = isRunning(meta, agent);
    grew = grew || running !== agent.running;
    agent.running = running;
  }
  return grew;
}

/**
 * @param {unknown} found
 * @returns {found is SessionState}
 */
function isState(found) {
  return (
    isRecord(found) &&
    found.version === CACHE_VERSION &&
    typeof found.offset === "number" &&
    Array.isArray(found.turns) &&
    isRecord(found.tool_index) &&
    isRecord(found.titles) &&
    isRecord(found.counted) &&
    isRecord(found.agent_calls) &&
    isRecord(found.agents)
  );
}

/**
 * What an earlier run wrote down about a session, when it can still be used.
 * @param {Host} host
 * @param {string} id
 * @returns {Promise<SessionState | null>}
 */
async function readCached(host, id) {
  try {
    const text = await host.readCache(`${id}.json`);
    const found = text === null ? null : JSON.parse(text);
    return isState(found) ? found : null;
  } catch (error) {
    if (error instanceof SyntaxError || error instanceof HostError) return null;
    throw error;
  }
}

/**
 * @param {Host} host
 * @param {Store} store
 * @param {string} id
 * @param {SessionState} state
 */
async function persist(host, store, id, state) {
  const now = host.now();
  if (now - (store.saved.get(id) ?? Number.NEGATIVE_INFINITY) < store.persistEveryMs) return;
  store.saved.set(id, now);
  try {
    await host.writeCache(`${id}.json`, JSON.stringify(state));
  } catch (error) {
    if (!(error instanceof HostError)) throw error; // a cache that cannot be written only costs the next run a longer read
  }
}

/**
 * The parsed transcript, reading only what was appended since the last look.
 * @param {Host} host
 * @param {Store} store
 * @param {string} transcript
 * @returns {Promise<SessionState>}
 * @throws {DataError} when the transcript is gone, or has a line past the read limit
 */
export async function loadSession(host, store, transcript) {
  const id = baseName(transcript).replace(/\.[^.]*$/u, "");
  const stat = await host.statFile(transcript);
  if (stat === undefined) {
    store.states.delete(id);
    throw new TranscriptGone(`${transcript} is gone`);
  }
  let state = store.states.get(id) ?? (await readCached(host, id)) ?? emptyState();
  if (state.version !== CACHE_VERSION || state.offset > stat.size) state = emptyState(); // a new format, or a rewritten transcript
  const offset = await readAppended(
    host,
    transcript,
    state.offset,
    stat.size,
    (lines) => feed(state, lines),
    store.loadBytes,
  );
  const grew = (await readAgents(host, state, transcript)) || offset !== state.offset;
  state.offset = offset;
  keepState(store, id, state);
  if (grew) await persist(host, store, id, state);
  return state;
}
