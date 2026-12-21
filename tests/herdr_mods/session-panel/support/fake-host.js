// A Host (flows/host-type.js) for the session panel's tests: a folder of files in memory, which the
// flows read as they read the machine's, and a `run` that answers only what the test scripted and
// throws on anything else, so a flow that asks for something it should not fails loudly instead of
// getting something plausible. It is typed as `Host`, so a change to the contract fails the type check.

import { Buffer } from "node:buffer";
import { HostError } from "../../../../config/herdr-app/mods/session-panel/shared/errors.js";

/** @import { Host } from "../../../../config/herdr-app/mods/session-panel/flows/host-type.js" */
/** @import { ExecResult } from "../../../../config/herdr-app/mods/session-panel/shared/os-types.js" */

export const HOME = "/home/tester";
export const CACHE = `${HOME}/.local/share/herdr/data/session-panel`;

/**
 * @typedef {object} FakeOptions
 * @property {Record<string, string>} [files] absolute path to text
 * @property {Record<string, number>} [mtimes] absolute path to modification time, in seconds
 * @property {Map<number, number>} [parents] the process table
 * @property {number} [bootMs]
 * @property {number} [now] epoch milliseconds
 * @property {number} [offsetMinutes]
 * @property {string} [platform]
 * @property {(command: string, args: string[], options: { cwd?: string, timeout?: number } | undefined) => ExecResult | undefined} [run]
 *   answers a program, or returns nothing to say it cannot start
 */

/**
 * @param {FakeOptions} [options]
 * @returns {{ host: Host, files: Map<string, string>, mtimes: Map<string, number>, reads: string[], runs: string[][], clock: { now: number }, pauses: number[] }}
 */
export function createFakeHost(options = {}) {
  /** @type {Map<string, string>} */
  const files = new Map(Object.entries(options.files ?? {}));
  /** @type {Map<string, number>} */
  const mtimes = new Map(Object.entries(options.mtimes ?? {}));
  /** @type {string[]} */
  const reads = [];
  /** @type {string[][]} */
  const runs = [];
  const clock = { now: options.now ?? 1_766_138_400_000 };
  /** The clock at each pause, so a test can see how long the script ran between two. */
  /** @type {number[]} */
  const pauses = [];

  /** @param {string} path */
  const bytes = (path) => Buffer.from(files.get(path) ?? "", "utf8");
  /** @param {string} path */
  const modified = (path) => (mtimes.get(path) ?? 1_766_000_000) * 1000;
  /**
   * @param {string} dir
   * @returns {string[]} the paths of every file below it
   */
  const below = (dir) => [...files.keys()].filter((path) => path.startsWith(`${dir.replace(/\/$/u, "")}/`));

  /** @type {Host["run"]} */
  const run = async (command, args, runOptions) => {
    runs.push([command, ...args]);
    const answered = options.run?.(command, args, runOptions);
    if (answered === undefined) throw new HostError(`${command}: cannot start in this test`);
    return answered;
  };

  /** @type {Host} */
  const host = {
    platform: options.platform ?? "linux",
    home: HOME,
    now: () => clock.now,
    utcOffsetMinutes: () => options.offsetMinutes ?? 0,
    pause: async () => {
      pauses.push(clock.now);
    },
    run,
    readText: async (path) => files.get(path) ?? null,
    listDir: async (path) => [...new Set(below(path).map((file) => file.slice(path.replace(/\/$/u, "").length + 1).split("/")[0] ?? ""))].sort(),
    exists: async (path) => files.has(path) || below(path).length > 0,
    readCache: async (name) => files.get(`${CACHE}/${name}`) ?? null,
    writeCache: async (name, text) => {
      files.set(`${CACHE}/${name}`, text);
    },
    statFile: async (path) => (files.has(path) ? { mtimeMs: modified(path), size: bytes(path).length } : undefined),
    readFrom: async (path, offset, count) => {
      if (!files.has(path)) throw new HostError(`reading ${path} failed (exit 2)`);
      reads.push(`${path} ${offset} ${count}`);
      return bytes(path).subarray(offset, offset + count).toString("utf8");
    },
    listJsonl: async (dir, extension = "jsonl") => {
      const prefix = `${dir.replace(/\/$/u, "")}/`;
      return below(dir)
        .filter((path) => !path.slice(prefix.length).includes("/") && path.endsWith(`.${extension}`))
        .map((path) => ({ mtimeMs: modified(path), size: bytes(path).length, name: path.slice(prefix.length) }))
        .sort((a, b) => b.mtimeMs - a.mtimeMs);
    },
    listTree: async (dir) => {
      const prefix = `${dir.replace(/\/$/u, "")}/`;
      return below(dir)
        .filter((path) => path.endsWith(".jsonl"))
        .map((path) => ({ mtimeMs: modified(path), size: bytes(path).length, name: path.slice(prefix.length) }));
    },
    processTable: async () => ({ parents: options.parents ?? new Map(), bootMs: options.bootMs ?? 0 }),
  };
  return { host, files, mtimes, reads, runs, clock, pauses };
}

/**
 * @param {string} stdout
 * @param {number} [code]
 * @returns {ExecResult}
 */
export function answer(stdout, code = 0) {
  return { code, stdout, stderr: "" };
}
