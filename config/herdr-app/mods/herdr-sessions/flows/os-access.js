// The parts of the Host that are an operating-system command and the reading of its answer: a file's
// size and time, a read from an offset, the process table, a request to herdr-core, a folder made
// and files removed. They need only a way to run a program, which is handed in, so a test hands in
// a fake that answers with what the real command printed.

import { HostError } from "../core/errors.js";
import {
  makeDirCommand,
  parseRpcReplies,
  parseStat,
  processTableCommand,
  readFromCommand,
  removeFilesCommand,
  rpcCommand,
  statCommand,
} from "../core/os-commands.js";
import { parseProcessTable } from "../core/process-tree.js";

/** @import { ExecResult, FileStat, ProcessTable } from "./host-type.js" */

/** Every program started here has this long, because a call with no deadline can hold the mod forever. */
export const COMMAND_TIMEOUT_MS = 30_000;
/** A read stays well under the 8 MiB at which `exec` cuts output without saying so. */
export const READ_LIMIT_BYTES = 6 * 1024 * 1024;

/**
 * @typedef {(command: string, args: string[], options?: { cwd?: string, timeout?: number }) => Promise<ExecResult>} Run
 */

/**
 * @param {ExecResult} result
 * @param {string} what
 * @returns {string} stdout
 * @throws {HostError} when the program failed
 */
function succeeded(result, what) {
  if (result.code !== 0) {
    throw new HostError(`${what} failed (exit ${result.code}): ${result.stderr.trim() || result.stdout.trim()}`);
  }
  return result.stdout;
}

/**
 * @param {Run} run
 * @param {string} platform
 */
export function createOsAccess(run, platform) {
  return {
    /**
     * @param {string} path
     * @returns {Promise<FileStat | undefined>} undefined when the file is missing
     */
    async statFile(path) {
      const { command, args } = statCommand(platform, path);
      const result = await run(command, args, { timeout: COMMAND_TIMEOUT_MS });
      return result.code === 0 ? parseStat(result.stdout.trim()) : undefined;
    },

    /**
     * @param {string} path
     * @param {number} offset
     * @param {number} count at most READ_LIMIT_BYTES
     * @returns {Promise<string>}
     */
    async readFrom(path, offset, count) {
      if (count > READ_LIMIT_BYTES) throw new RangeError(`a read of ${count} bytes is more than ${READ_LIMIT_BYTES}`);
      const { command, args } = readFromCommand(platform, path, offset, count);
      return succeeded(await run(command, args, { timeout: COMMAND_TIMEOUT_MS }), `reading ${path}`);
    },

    /** @returns {Promise<ProcessTable>} */
    async processTable() {
      const { command, args } = processTableCommand(platform);
      const text = succeeded(await run(command, args, { timeout: COMMAND_TIMEOUT_MS }), "listing processes");
      const { parents, bootMs } = parseProcessTable(text);
      if (bootMs === undefined) throw new HostError("the machine's boot time could not be read");
      return { parents, bootMs };
    },

    /**
     * @param {readonly { method: string, params: Record<string, unknown> }[]} requests
     * @returns {Promise<unknown[]>}
     */
    async hcCall(requests) {
      const { command, args } = rpcCommand(platform, requests);
      const text = succeeded(await run(command, args, { timeout: COMMAND_TIMEOUT_MS }), "hc connect");
      try {
        return parseRpcReplies(text, requests);
      } catch (error) {
        throw new HostError(error instanceof Error ? error.message : String(error), { cause: error });
      }
    },

    /** @param {string} dir */
    async makeDir(dir) {
      const { command, args } = makeDirCommand(platform, dir);
      succeeded(await run(command, args, { timeout: COMMAND_TIMEOUT_MS }), `making ${dir}`);
    },

    /** @param {readonly string[]} paths */
    async removeFiles(paths) {
      if (paths.length === 0) return;
      const { command, args } = removeFilesCommand(platform, paths);
      succeeded(await run(command, args, { timeout: COMMAND_TIMEOUT_MS }), "removing files");
    },
  };
}
