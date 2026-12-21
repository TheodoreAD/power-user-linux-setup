// A folder made and files removed, by the engine's own file functions: no program is started, which is
// what `mkdir -p` and `Remove-Item` were, a PowerShell launch of 121 ms each on Windows. The functions
// come in as an argument because only host.js may import Herdr's modules; a test hands in Node's
// `fs/promises` over a real temporary folder, which has the same names and the same answers for what is
// used here.

import { HostError } from "../shared/errors.js";

/**
 * The part of `fs/promises` this file uses, as both Herdr's engine and Node have it. `exists` is Herdr's;
 * Node has none, so a test adds one.
 * @typedef {object} FileFunctions
 * @property {(path: string, options?: { recursive?: boolean }) => Promise<unknown>} mkdir
 * @property {(path: string) => Promise<void>} unlink
 * @property {(path: string) => Promise<boolean>} exists
 */

/**
 * @param {unknown} error
 * @returns {string}
 */
const messageOf = (error) => (error instanceof Error ? error.message : String(error));

/**
 * @param {FileFunctions} fs
 * @returns {{ makeDir: (dir: string) => Promise<void>, removeFiles: (paths: readonly string[]) => Promise<void> }}
 */
export function createFileActions(fs) {
  return {
    /**
     * Creates a folder and its parents; one that exists is left as it is.
     * @param {string} dir
     */
    async makeDir(dir) {
      try {
        await fs.mkdir(dir, { recursive: true });
      } catch (error) {
        throw new HostError(`making ${dir}: ${messageOf(error)}`, { cause: error });
      }
    },

    /**
     * Deletes files, and says nothing about one that is already gone. Every file is tried, and the first
     * that could not be removed is the error, so one stuck file does not leave the rest behind.
     * @param {readonly string[]} paths
     */
    async removeFiles(paths) {
      /** @type {HostError | undefined} */
      let failed;
      for (const path of paths) {
        try {
          if (await fs.exists(path)) await fs.unlink(path);
        } catch (error) {
          failed ??= new HostError(`removing ${path}: ${messageOf(error)}`, { cause: error });
        }
      }
      if (failed !== undefined) throw failed;
    },
  };
}
