// Copy of shared/os-access.js: edit the source, then run `inv herdr.sync-shared`

// The parts of a Host that are an operating-system command and the reading of its answer: a file's size
// and time, a folder's transcripts newest first, a read from an offset and the process table. They need
// only a way to run a program, which is handed in, so a test hands in a fake that answers with what the
// real command printed.

import { HostError } from "./errors.js";
import { hcFileArgs, parseHcFile } from "./hc-file.js";
import {
  listFilesCommand,
  listTreeCommand,
  parseListing,
  parseStat,
  parseTree,
  processTableCommand,
  readFromCommand,
  statCommand,
} from "./os-commands.js";
import { parseProcessTable } from "./process-tree.js";

/** @import { HcFileAnswer } from "./hc-file.js" */
/** @import { ExecResult, FileStat, ListedFile, OsHost, ProcessTable, Run } from "./os-types.js" */

/** Every program started here has this long, because a call with no deadline can hold the mod forever. */
export const COMMAND_TIMEOUT_MS = 30_000;
/** A read stays well under the 8 MiB at which `exec` cuts output without saying so. */
export const READ_LIMIT_BYTES = 6 * 1024 * 1024;

/**
 * @param {ExecResult} result
 * @param {string} what
 * @returns {string} stdout
 * @throws {HostError} when the program failed
 */
export function succeeded(result, what) {
  if (result.code !== 0) {
    throw new HostError(`${what} failed (exit ${result.code}): ${result.stderr.trim() || result.stdout.trim()}`);
  }
  return result.stdout;
}

/**
 * @param {Run} run
 * @param {string} platform
 * @param {(args: string[]) => Promise<ExecResult>} hc herdr-core's CLI, which the app runs for a mod
 * @returns {OsHost}
 */
export function createOsAccess(run, platform, hc) {
  return {
    /**
     * @param {string} path
     * @param {number} fromLine from 1
     * @returns {Promise<HcFileAnswer>}
     */
    async readLines(path, fromLine) {
      return parseHcFile(await hc(hcFileArgs(path, fromLine)));
    },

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

    /**
     * @param {string} dir
     * @param {string} [extension] without the dot
     * @returns {Promise<ListedFile[]>} the files with that extension (`jsonl` by default), newest first
     */
    async listJsonl(dir, extension = "jsonl") {
      const { command, args } = listFilesCommand(platform, dir, extension);
      const result = await run(command, args, { timeout: COMMAND_TIMEOUT_MS });
      return result.code === 0 ? parseListing(result.stdout) : [];
    },

    /**
     * @param {string} dir
     * @returns {Promise<ListedFile[]>} every `*.jsonl` below it, with its path relative to it
     */
    async listTree(dir) {
      const { command, args } = listTreeCommand(platform, dir);
      const result = await run(command, args, { timeout: COMMAND_TIMEOUT_MS });
      return result.code === 0 ? parseTree(result.stdout) : [];
    },

    /** @returns {Promise<ProcessTable>} */
    async processTable() {
      const { command, args } = processTableCommand(platform);
      const text = succeeded(await run(command, args, { timeout: COMMAND_TIMEOUT_MS }), "listing processes");
      const { parents, bootMs } = parseProcessTable(text);
      if (bootMs === undefined) throw new HostError("the machine's boot time could not be read");
      return { parents, bootMs };
    },
  };
}
