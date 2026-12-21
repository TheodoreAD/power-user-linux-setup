// A Host (flows/host-type.js) over the machine itself, for the integration tests: real files under a
// folder the test made, the real `hc` of herdr-core, and the real system shell for the byte-range reads.
// Nothing is faked except what the app's engine alone provides (`exec`, `hc`, `readTextFile` of the
// "herdr" module), which are node's own `execFile` and `fs` here. What the mod's own host.js adds on top
// (createOsAccess) is the code under test, so it is the shipped one.

import { execFile } from "node:child_process";
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { HostError } from "../../../../config/herdr-app/mods/session-panel/shared/errors.js";
import { COMMAND_TIMEOUT_MS, createOsAccess } from "../../../../config/herdr-app/mods/session-panel/shared/os-access.js";

/** @import { Host } from "../../../../config/herdr-app/mods/session-panel/flows/host-type.js" */
/** @import { ExecResult } from "../../../../config/herdr-app/mods/session-panel/shared/os-types.js" */

/**
 * @param {string} command
 * @param {string[]} args
 * @param {{ cwd?: string, timeout?: number }} [options]
 * @returns {Promise<ExecResult>}
 */
export function execute(command, args, options = {}) {
  return new Promise((resolve) => {
    execFile(
      command,
      args,
      { cwd: options.cwd, timeout: options.timeout ?? COMMAND_TIMEOUT_MS, maxBuffer: 256 * 1024 * 1024, encoding: "utf8" },
      (error, stdout, stderr) => {
        const code = error === null ? 0 : typeof error.code === "number" ? error.code : -1;
        resolve({ code, stdout, stderr: error !== null && typeof error.code !== "number" ? `${error.message}\n${stderr}` : stderr });
      },
    );
  });
}

/** @returns {Promise<boolean>} whether herdr-core's `hc` can be started here */
export async function hcAvailable() {
  return (await execute("hc", ["--version"], { timeout: 10_000 })).code === 0;
}

/**
 * @param {string} root a folder the test owns: it is the home folder, and the cache lives under it
 * @param {{ platform?: string }} [options]
 * @returns {{ host: Host, runs: string[][] }} the host, and every program it started
 */
export function createRealHost(root, options = {}) {
  const platform = options.platform ?? process.platform;
  const cache = `${root}/cache`;
  /** @type {string[][]} */
  const runs = [];

  /** @type {Host["run"]} */
  const run = async (command, args, runOptions) => {
    runs.push([command, ...args]);
    const result = await execute(command, args, runOptions);
    if (result.code === -1) throw new HostError(`${command}: ${result.stderr}`);
    return result;
  };
  /** The app's `hc`: herdr-core's command line, answering with what the program printed. */
  const hc = (/** @type {string[]} */ args) => {
    runs.push(["hc", ...args]);
    return execute("hc", args);
  };

  return {
    runs,
    host: {
      platform,
      home: root,
      now: () => Date.now(),
      utcOffsetMinutes: (instant) => -new Date(instant).getTimezoneOffset(),
      pause: async () => {},
      run,
      readText: async (path) => (existsSync(path) ? readFileSync(path, "utf8") : null),
      listDir: async (path) => (existsSync(path) ? readdirSync(path) : []),
      exists: async (path) => existsSync(path),
      readCache: async (name) => (existsSync(`${cache}/${name}`) ? readFileSync(`${cache}/${name}`, "utf8") : null),
      writeCache: async (name, text) => {
        mkdirSync(cache, { recursive: true });
        writeFileSync(`${cache}/${name}`, text);
      },
      ...createOsAccess(run, platform, hc),
    },
  };
}
