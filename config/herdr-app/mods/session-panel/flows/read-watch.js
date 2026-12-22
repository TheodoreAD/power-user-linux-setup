// What a slow or lost read of the session was doing. Herdr's engine ends a script that runs too long
// without a pause and says nothing, so a read can stop without an answer or an error (main.js gives up on
// it after a minute, core/polling.js). This notes each call a read makes of the Host as it starts and
// ends, and keeps a line about a read that was slow or lost in `read-log.json`, beside the panel's caches.
// A lost read with a call still open was waiting for that program or file; one with none open was ended
// in our own code after the call it names as the last.
//
// The log holds call names, times and sizes. Never a path, an argument or any text of a session.

import { isRecord } from "../shared/json.js";

/** @import { Host } from "./host-type.js" */

/** A read that takes this long is worth a line. */
export const SLOW_LOG_MS = 3000;
/** How many lines are kept, the newest. */
export const LOG_LINES = 50;
export const LOG_NAME = "read-log.json";

/**
 * @typedef {object} ReadLine
 * @property {string} at when it was written
 * @property {"slow" | "lost"} outcome
 * @property {number} ms how long the read had run
 * @property {number} calls how many Host calls it had finished
 * @property {string | null} waiting the call that had not answered, or null when none was open
 * @property {number} quietMs since the last call started or ended
 * @property {string | null} last the call that ended last
 * @property {{ call: string, ms: number } | null} slowest
 * @property {number} fileBytes the largest file whose size it asked for
 * @property {number} textRead characters of files it was given
 */

/**
 * A Host that notes what is asked of it, for one read.
 * @param {Host} host
 */
export function watchRead(host) {
  const began = host.now();
  let moved = began;
  let calls = 0;
  let fileBytes = 0;
  let textRead = 0;
  /** @type {string | null} */
  let last = null;
  /** @type {{ call: string, ms: number } | null} */
  let slowest = null;
  /** @type {Map<number, string>} */
  const open = new Map();
  let nextId = 0;

  /**
   * @template T
   * @param {string} call
   * @param {() => Promise<T>} ask
   * @returns {Promise<T>}
   */
  const noted = async (call, ask) => {
    const id = nextId++;
    const since = host.now();
    moved = since;
    open.set(id, call);
    try {
      return await ask();
    } finally {
      const now = host.now();
      open.delete(id);
      moved = now;
      calls += 1;
      last = call;
      if (slowest === null || now - since > slowest.ms) slowest = { call, ms: now - since };
    }
  };

  /** @type {Host} */
  const watched = {
    ...host,
    pause: () => noted("pause", () => host.pause()),
    run: (command, args, options) => noted(`run ${command}`, () => host.run(command, args, options)),
    readText: (path) => noted("readText", () => host.readText(path)),
    listDir: (path) => noted("listDir", () => host.listDir(path)),
    exists: (path) => noted("exists", () => host.exists(path)),
    readCache: (name) => noted("readCache", () => host.readCache(name)),
    writeCache: (name, text) => noted("writeCache", () => host.writeCache(name, text)),
    processTable: () => noted("processTable", () => host.processTable()),
    statFile: async (path) => {
      const found = await noted("statFile", () => host.statFile(path));
      fileBytes = Math.max(fileBytes, found?.size ?? 0);
      return found;
    },
    readFrom: async (path, offset, count) => {
      const text = await noted("readFrom", () => host.readFrom(path, offset, count));
      textRead += text.length;
      return text;
    },
    readLines: async (path, fromLine) => {
      const got = await noted("readLines", () => host.readLines(path, fromLine));
      if (got.kind === "lines") textRead += got.text.length;
      return got;
    },
  };

  return {
    host: watched,
    /** @returns {number} how long the read has run */
    elapsed: () => host.now() - began,
    /**
     * @param {"slow" | "lost"} outcome
     * @returns {ReadLine}
     */
    line(outcome) {
      const now = host.now();
      return {
        at: new Date(now).toISOString(),
        outcome,
        ms: now - began,
        calls,
        waiting: [...open.values()].at(-1) ?? null,
        quietMs: now - moved,
        last,
        slowest,
        fileBytes,
        textRead,
      };
    },
  };
}

/**
 * Add a line to the log. A log that cannot be read is started over, and one that cannot be written is
 * left: it is never a reason for the panel to show less.
 * @param {Host} host
 * @param {ReadLine} line
 * @returns {Promise<void>}
 */
export async function logRead(host, line) {
  try {
    /** @type {unknown} */
    let kept;
    try {
      kept = JSON.parse((await host.readCache(LOG_NAME)) ?? "[]");
    } catch {
      kept = [];
    }
    const lines = Array.isArray(kept) ? kept.filter((entry) => isRecord(entry)) : [];
    await host.writeCache(LOG_NAME, `${JSON.stringify([...lines, line].slice(-LOG_LINES), null, 1)}\n`);
  } catch {
    // Said in the comment above: nothing to do about it.
  }
}
