// The parts of the Host that only this mod asks of the operating system: a request to herdr-core, a
// folder made and files removed. What both mods ask (a file's size, a read from an offset, the process
// table) is shared/os-access.js.

import { makeDirCommand, parseRpcReplies, removeFilesCommand, rpcCommand } from "../core/action-commands.js";
import { HostError } from "../shared/errors.js";
import { COMMAND_TIMEOUT_MS, succeeded } from "../shared/os-access.js";

/** @import { Run } from "../shared/os-types.js" */

/**
 * @param {Run} run
 * @param {string} platform
 */
export function createOsActions(run, platform) {
  return {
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
