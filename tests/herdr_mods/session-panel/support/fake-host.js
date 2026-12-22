// A Host (flows/host-type.js) for the session panel's tests: a folder of files in memory, which the
// flows read as they read the machine's, and a `run` that answers only what the test scripted and
// throws on anything else, so a flow that asks for something it should not fails loudly instead of
// getting something plausible. It is typed as `Host`, so a change to the contract fails the type check.

import { HostError } from "../../../../config/herdr-app/mods/session-panel/shared/errors.js";
import { memoryFileAccess } from "../../support/memory-files.js";

/** @import { Host } from "../../../../config/herdr-app/mods/session-panel/flows/host-type.js" */
/** @import { ExecResult } from "../../../../config/herdr-app/mods/session-panel/shared/os-types.js" */

export const HOME = "/home/tester";
export const CACHE = `${HOME}/.local/share/herdr/data/session-panel`;

/**
 * @typedef {object} FakeOptions
 * @property {Record<string, string>} [files] absolute path to text
 * @property {Record<string, number>} [mtimes] absolute path to modification time, in seconds
 * @property {Map<number, number>} [parents] the process table
 * @property {Map<number, string>} [attached] each claude attach process and the id it shows
 * @property {number} [bootMs]
 * @property {number} [now] epoch milliseconds
 * @property {number} [offsetMinutes]
 * @property {string} [platform]
 * @property {number} [bigAt] a file larger than this many bytes is one `hc file read` refuses
 * @property {number} [callBytes] the most text one `hc file read` returns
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

  const access = memoryFileAccess(files, {
    mtimes,
    bigAt: options.bigAt,
    callBytes: options.callBytes,
    record: (what) => reads.push(what),
    failure: (message) => new HostError(message),
  });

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
    readCache: async (name) => files.get(`${CACHE}/${name}`) ?? null,
    writeCache: async (name, text) => {
      files.set(`${CACHE}/${name}`, text);
    },
    ...access,
    processTable: async () => ({ parents: options.parents ?? new Map(), attached: options.attached ?? new Map(), bootMs: options.bootMs ?? 0 }),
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
