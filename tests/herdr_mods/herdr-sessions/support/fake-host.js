// A Host (flows/host-type.js) for tests: every function answers only what the test scripted and throws
// on anything else, so a flow that asks for something it should not fails loudly instead of getting
// something plausible. It is typed as `Host`, so a change to the contract fails the type check here.

import { Buffer } from "node:buffer";

/** @import { Host } from "../../../../config/herdr-app/mods/herdr-sessions/flows/host-type.js" */

/**
 * @param {string} name
 * @returns {(...args: unknown[]) => Promise<never>}
 */
function unscripted(name) {
  return async (...args) => {
    throw new Error(`unscripted host.${name}(${args.map((a) => JSON.stringify(a)).join(", ")})`);
  };
}

/**
 * A folder of text files in memory, with the compare-and-swap write of Herdr's `writeTextFile`.
 * @param {Record<string, string>} [initial] path to text
 */
export function createMemoryFiles(initial = {}) {
  /** @type {Map<string, string>} */
  const files = new Map(Object.entries(initial));
  return {
    files,
    /** @param {string} path */
    readText: async (path) => files.get(path) ?? null,
    /**
     * @param {string} path
     * @param {string} text
     * @param {string | null} expected
     */
    writeText: async (path, text, expected) => {
      const current = files.get(path) ?? null;
      if (current !== expected) throw new Error(`stale write to ${path}`);
      files.set(path, text);
    },
    /** @param {string} dir */
    listDir: async (dir) => {
      const prefix = `${dir.replace(/\/$/u, "")}/`;
      const names = [...files.keys()].filter((path) => path.startsWith(prefix)).map((path) => path.slice(prefix.length).split("/")[0] ?? "");
      return [...new Set(names)];
    },
    /** @param {string} path */
    exists: async (path) => files.has(path) || [...files.keys()].some((p) => p.startsWith(`${path}/`)),
    /** @param {readonly string[]} paths */
    removeFiles: async (paths) => {
      for (const path of paths) files.delete(path);
    },
  };
}

/**
 * A file's bytes as `readFrom` serves them: at most `count` bytes from `offset`, decoded as UTF-8.
 * @param {string} text
 * @param {number} offset
 * @param {number} count
 * @returns {string}
 */
export function sliceBytes(text, offset, count) {
  return Buffer.from(text, "utf8").subarray(offset, offset + count).toString("utf8");
}

/**
 * @param {Partial<Host>} [overrides] what the test scripts; the rest throws when called
 * @returns {{ host: Host, calls: unknown[][] }} the host, and every call that was made to a function
 *   that records (`sleep`)
 */
export function createFakeHost(overrides = {}) {
  /** @type {unknown[][]} */
  const calls = [];
  /** @type {Host} */
  const host = {
    platform: "linux",
    home: "/home/test",
    now: () => 0,
    utcOffsetMinutes: () => 0,
    sleep: async (ms) => {
      calls.push(["sleep", ms]);
    },
    run: unscripted("run"),
    hcCall: unscripted("hcCall"),
    hcSend: unscripted("hcSend"),
    appDo: unscripted("appDo"),
    readText: unscripted("readText"),
    writeText: unscripted("writeText"),
    listDir: unscripted("listDir"),
    exists: unscripted("exists"),
    statFile: unscripted("statFile"),
    listJsonl: unscripted("listJsonl"),
    listTree: unscripted("listTree"),
    readFrom: unscripted("readFrom"),
    readLines: unscripted("readLines"),
    processTable: unscripted("processTable"),
    makeDir: unscripted("makeDir"),
    removeFiles: unscripted("removeFiles"),
    ...overrides,
  };
  return { host, calls };
}
