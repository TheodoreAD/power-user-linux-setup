// Reading a transcript. One can be hundreds of megabytes and the mod has no stat and no ranged read of
// its own, so a file is read as it grows, from a cursor, and what is wanted of it is kept as it goes:
// the parse of what was read is remembered in memory and now and then written under the app's data
// folder, with the cursor it reached, so that a run reads only what was appended since.
//
// The cursor counts lines and bytes. Lines are what herdr-core's own reader takes (`hc file read`, one
// call, no program of ours launched, which matters on Windows where every launch is a process creation:
// shared/hc-file.js). It refuses a file over 64 MB, and transcripts reach 516 MB, so a file it refuses
// is marked `big` and from then on read by byte range, which the system shell does (shared/os-access.js).
// Both ways keep both counts, so a file can change over from one to the other part way.

import { or, pyStr } from "../core/python.js";
import { agentMeta, feedAgent, isRunning, newAgent } from "../core/subagents.js";
import { CACHE_VERSION, emptyState, feed } from "../core/turns.js";
import { DataError, HostError } from "../shared/errors.js";
import { completeLines } from "../shared/hc-file.js";
import { isRecord } from "../shared/json.js";
import { READ_LIMIT_BYTES } from "../shared/os-access.js";
import { eachPiece } from "../shared/slices.js";
import { baseName, utf8Length } from "../shared/text.js";
import { keepState } from "./store.js";

/** @import { Host } from "./host-type.js" */
/** @import { SessionState } from "../core/types.js" */
/** @import { Store } from "./store.js" */

/**
 * Where a read of an append-only file stands. A session's parse and each subagent's both carry one.
 * @typedef {object} Cursor
 * @property {number} offset bytes consumed, up to the end of the last complete line
 * @property {number} lines complete lines consumed
 * @property {boolean} big herdr-core refused the file as too large, so it is read by byte range
 */

export const CHUNK_BYTES = 4 * 1024 * 1024;
/** A finished subagent is looked at again every this many polls, in case it was resumed. */
export const FINISHED_RECHECK = 20;
/** A subagent that has not changed for this many reads is looked at less often. */
const QUIET_READS = 3;
/** How many folders deep under `subagents/` a transcript is looked for (`workflows/<id>/agent-….jsonl` is two). */
const SUBAGENT_DEPTH = 3;
const QUIET_RECHECK = 8;

/** The transcript is not there. */
export class TranscriptGone extends DataError {}

/** The file has fewer lines than were read: it was replaced, and what was parsed of it is void. */
export class TranscriptRewritten extends DataError {}

/**
 * What is done with the lines of a read: they come with where they sit in the file, and a handler that has
 * what it was after answers `false`, which ends the read.
 * @typedef {(lines: string[], placed: import("../core/types.js").Placed) => void | false} OnLines
 */

/**
 * Hands the complete lines of `text` to `onLines`, in pieces, moving the cursor past each. A piece is
 * cut after a line break, so it is whole lines. Parsing a read in one go could outrun the engine's time
 * limit, so a pause comes whenever a slice has used up its share (shared/slices.js).
 * @param {Host} host
 * @param {Cursor} cursor changed in place
 * @param {string} text complete lines, each ending in a break
 * @param {OnLines} onLines
 * @param {{ stopped: boolean }} signal set when `onLines` has had enough
 */
async function consume(host, cursor, text, onLines, signal) {
  await eachPiece(host, text, (piece) => {
    if (signal.stopped) return;
    // Not splitlines(): that also splits on characters that can sit inside a JSON string.
    const lines = piece.split("\n");
    lines.pop(); // the piece ends with a break, so what follows it is nothing
    // Each line's start is the sum of the lengths before it, which also gives the piece's length.
    const offsets = [];
    let at = cursor.offset;
    for (const line of lines) {
      offsets.push(at);
      at += utf8Length(line) + 1;
    }
    const verdict = onLines(lines, { line: cursor.lines + 1, offsets });
    cursor.offset = at;
    cursor.lines += lines.length;
    if (verdict === false) signal.stopped = true;
  });
}

/**
 * Reads what was appended through herdr-core, from line `cursor.lines + 1`, until nothing more is there.
 * @param {Host} host
 * @param {string} path
 * @param {Cursor} cursor
 * @param {OnLines} onLines
 * @param {number} limit stop once the cursor has moved this many bytes
 * @param {{ stopped: boolean }} signal
 * @returns {Promise<void>}
 */
async function readByLines(host, path, cursor, onLines, limit, signal) {
  while (!cursor.big && cursor.offset < limit && !signal.stopped) {
    const answer = await host.readLines(path, cursor.lines + 1);
    if (answer.kind === "missing") throw new TranscriptGone(`${path} is gone`);
    if (answer.kind === "too-big") {
      cursor.big = true;
      return;
    }
    if (answer.kind === "failed") throw new HostError(`reading ${path}: ${answer.message}`);
    if (answer.kind === "past-end") {
      if (answer.total < cursor.lines) throw new TranscriptRewritten(`${path} has fewer lines than were read`);
      return; // as many lines as were read: nothing new
    }
    const { lines, consumed } = completeLines(answer.text);
    if (lines.length === 0) return;
    await consume(host, cursor, consumed, onLines, signal);
    if (answer.last >= answer.total) return; // the end, perhaps with a last line not finished yet
  }
}

/**
 * Reads what was appended by byte range, for a file herdr-core will not read. A last line with no
 * line break yet is not read: it may still be being written.
 * @param {Host} host
 * @param {string} path
 * @param {Cursor} cursor
 * @param {OnLines} onLines
 * @param {number} limit stop once the cursor has moved this many bytes
 * @param {{ stopped: boolean }} signal
 * @returns {Promise<void>}
 */
async function readByBytes(host, path, cursor, onLines, limit, signal) {
  const stat = await host.statFile(path);
  if (stat === undefined) throw new TranscriptGone(`${path} is gone`);
  if (stat.size < cursor.offset) throw new TranscriptRewritten(`${path} is shorter than what was read`);
  let want = CHUNK_BYTES;
  while (cursor.offset < stat.size && cursor.offset < limit && !signal.stopped) {
    const text = await host.readFrom(path, cursor.offset, want);
    if (text.length === 0) return;
    const lastBreak = text.lastIndexOf("\n");
    if (lastBreak < 0) {
      if (cursor.offset + utf8Length(text) >= stat.size) return; // the end of the file, and its line is not finished
      if (want >= READ_LIMIT_BYTES) throw new DataError(`a line of ${path} is longer than ${READ_LIMIT_BYTES} bytes`);
      want = Math.min(want * 2, READ_LIMIT_BYTES);
      continue;
    }
    want = CHUNK_BYTES;
    await consume(host, cursor, text.slice(0, lastBreak + 1), onLines, signal);
  }
}

/**
 * The complete lines written to a file since the cursor, in pieces, and the cursor moved past them. A
 * last line that has no line break yet is left for the next read.
 * @param {Host} host
 * @param {string} path
 * @param {Cursor} cursor changed in place; a file herdr-core refuses sets `big`
 * @param {OnLines} onLines say `false` to end the read once it has what it wanted
 * @param {number} [budget] bytes to read at most, rounded up to whole pieces
 * @returns {Promise<void>}
 * @throws {TranscriptGone} when the file is not there
 * @throws {TranscriptRewritten} when it has fewer lines (or bytes) than were already read
 */
export async function readAppended(host, path, cursor, onLines, budget = Number.POSITIVE_INFINITY) {
  const limit = cursor.offset + budget;
  const signal = { stopped: false };
  await readByLines(host, path, cursor, onLines, limit, signal);
  if (cursor.big) await readByBytes(host, path, cursor, onLines, limit, signal);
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
 * The subagents of a session, from the names in their folder, which needs no program and no size.
 * @param {Host} host
 * @param {string} transcript
 * @returns {Promise<{ name: string, path: string, meta: string }[]>} their transcripts, in order, with
 *   the files that say what each is
 */
export async function subagentFiles(host, transcript) {
  const folder = subagentFolder(transcript);
  /** @type {string[]} */
  const found = [];
  /**
   * The runtime lists names and cannot say which is a folder, so a name with no dot is tried as one.
   * @param {string} relative
   * @param {number} depth
   */
  const walk = async (relative, depth) => {
    const names = await host.listDir(relative === "" ? folder : `${folder}/${relative}`);
    for (const name of names) {
      const here = relative === "" ? name : `${relative}/${name}`;
      if (name.endsWith(".jsonl")) found.push(here);
      else if (!name.includes(".") && depth < SUBAGENT_DEPTH) await walk(here, depth + 1);
    }
  };
  await walk("", 0);
  return found
    .map((name) => ({
      name,
      path: `${folder}/${name}`,
      meta: `${folder}/${name.replace(/\.[^./]*$/u, "")}.meta.json`,
    }))
    .sort((a, b) => byParts(a.name, b.name));
}

/**
 * Whether a subagent is worth a call this poll. A running one always is. One that has ended is looked at
 * now and then in case it was resumed, and one that stopped changing is looked at less and less often,
 * because without a size there is no cheap way to ask a file whether it grew.
 * @param {import("../core/types.js").Agent} agent
 * @param {boolean} running
 * @param {number} poll which poll this is
 * @returns {boolean}
 */
export function dueForRead(agent, running, poll) {
  if (agent.call === null || agent.lines === 0) return true; // never read, or not known by its call yet
  if (running) return true;
  if (agent.ended) return poll % FINISHED_RECHECK === 0;
  return agent.quiet < QUIET_READS || poll % QUIET_RECHECK === 0;
}

/**
 * Counts what the session's subagents have used since the last run.
 * @param {Host} host
 * @param {SessionState} state
 * @param {string} transcript
 * @param {number} poll
 * @returns {Promise<boolean>} true when one had more
 */
async function readAgents(host, state, transcript, poll) {
  let grew = false;
  for (const file of await subagentFiles(host, transcript)) {
    const seen = Object.hasOwn(state.agents, file.name) ? state.agents[file.name] : undefined;
    const agent = seen ?? newAgent();
    state.agents[file.name] = agent;
    if (!dueForRead(agent, agent.running, poll)) continue;
    const meta = agentMeta(await host.readText(file.meta));
    agent.call = or(agent.call, meta.toolUseId === undefined ? null : pyStr(meta.toolUseId));
    agent.type = pyStr(or(meta.agentType, ""));
    const before = agent.offset;
    try {
      await readAppended(host, file.path, agent, (lines, placed) => feedAgent(state, agent, lines, placed));
    } catch (error) {
      if (error instanceof TranscriptRewritten)
        state.agents[file.name] = newAgent(); // read again from its start
      else if (!(error instanceof HostError || error instanceof DataError)) throw error; // gone since it was listed
    }
    agent.quiet = agent.offset === before ? agent.quiet + 1 : 0;
    const running = isRunning(meta, agent);
    grew = grew || agent.offset !== before || running !== agent.running;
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
    typeof found.lines === "number" &&
    isRecord(found.call_at) &&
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
  let state = store.states.get(id) ?? (await readCached(host, id)) ?? emptyState();
  if (state.version !== CACHE_VERSION) state = emptyState(); // a new format
  for (let attempt = 0; ; attempt++) {
    const before = state.offset;
    try {
      await readAppended(host, transcript, state, (lines, placed) => feed(state, lines, placed), store.loadBytes);
    } catch (error) {
      if (error instanceof TranscriptGone) store.states.delete(id);
      if (error instanceof TranscriptRewritten && attempt === 0) {
        state = emptyState(); // a replaced transcript: all of it again
        continue;
      }
      throw error;
    }
    store.polls += 1;
    const grew = (await readAgents(host, state, transcript, store.polls)) || state.offset !== before;
    keepState(store, id, state);
    if (grew) await persist(host, store, id, state);
    return state;
  }
}
