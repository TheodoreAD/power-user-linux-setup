// Reading a session's transcript and its subagents'. One can be hundreds of megabytes and the mod has no
// stat and no ranged read of its own, so a file is read as it grows, from a cursor (shared/append-reader.js,
// which also says how a file herdr-core refuses is read), and what is wanted of it is kept as it goes: the
// parse of what was read is remembered in memory and now and then written under the app's data folder,
// with the cursor it reached, so that a run reads only what was appended since.
import { or, pyStr } from "../core/python.js";
import { agentMeta, feedAgent, isRunning, newAgent } from "../core/subagents.js";
import { CACHE_VERSION, emptyState, feed } from "../core/turns.js";
import { readAppended, TranscriptGone, TranscriptRewritten } from "../shared/append-reader.js";
import { DataError, HostError } from "../shared/errors.js";
import { isRecord } from "../shared/json.js";
import { baseName } from "../shared/text.js";
import { keepState } from "./store.js";

/** @import { Host } from "./host-type.js" */
/** @import { SessionState } from "../core/types.js" */
/** @import { Store } from "./store.js" */

/** A finished subagent is looked at again every this many polls, in case it was resumed. */
export const FINISHED_RECHECK = 20;
/** A subagent that has not changed for this many reads is looked at less often. */
const QUIET_READS = 3;
/** How many folders deep under `subagents/` a transcript is looked for (`workflows/<id>/agent-….jsonl` is two). */
const SUBAGENT_DEPTH = 3;
const QUIET_RECHECK = 8;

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
 * The parsed transcript, reading only what was appended since the last look. A load changes the kept parse
 * as it goes, so there is one at a time for a session: opening a row while the panel polls waits for the
 * poll's load instead of adding the same lines a second time.
 * @param {Host} host
 * @param {Store} store
 * @param {string} transcript
 * @returns {Promise<SessionState>}
 * @throws {DataError} when the transcript is gone
 * @throws {HostError} when it could not be read, or the load was given up (abandonLoads)
 */
export async function loadSession(host, store, transcript) {
  const id = baseName(transcript).replace(/\.[^.]*$/u, "");
  const underWay = store.loads.get(id);
  if (underWay !== undefined) return underWay.state;
  let abandon = () => {};
  /** @type {Promise<never>} */
  const givenUp = new Promise((_resolve, reject) => {
    abandon = () => reject(new HostError("the read of the session was given up"));
  });
  const load = { state: Promise.race([readSession(host, store, transcript, id), givenUp]), abandon };
  store.loads.set(id, load);
  try {
    return await load.state;
  } finally {
    if (store.loads.get(id) === load) store.loads.delete(id);
  }
}

/**
 * Give up every load under way. The engine can end one without a word, and then it never settles and
 * whoever waits for it waits for good. What it had half added to the parse goes too: the next load starts
 * from the last parse that was written out.
 * @param {Store} store
 */
export function abandonLoads(store) {
  for (const [id, load] of store.loads) {
    store.states.delete(id);
    load.abandon();
  }
  store.loads.clear();
}

/**
 * @param {Host} host
 * @param {Store} store
 * @param {string} transcript
 * @param {string} id
 * @returns {Promise<SessionState>}
 */
async function readSession(host, store, transcript, id) {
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
