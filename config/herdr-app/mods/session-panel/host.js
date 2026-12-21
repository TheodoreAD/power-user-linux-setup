// The one file of this mod that imports Herdr's own modules. It turns them into the plain functions of
// the Host contract (flows/host-type.js); everything else is handed a Host, so everything else runs
// under Node in a test on a fake. Nothing here runs at load: `createHost` is called by the mod when it
// starts.

// Herdr's engine names its built-in modules without the `node:` prefix (types/gpui-kit.d.ts declares them so).
// biome-ignore lint/style/useNodejsImportProtocol: see above
import { exists, mkdir, readdir, readFile, writeFile } from "fs/promises";
import { appHome, exec, hc, home, readTextFile } from "herdr";
// biome-ignore lint/style/useNodejsImportProtocol: see above
import process from "process";
import { HostError } from "./shared/errors.js";
import { COMMAND_TIMEOUT_MS, createOsAccess } from "./shared/os-access.js";

/** @import { Host } from "./flows/host-type.js" */

/**
 * @returns {Host}
 */
export function createHost() {
  const platform = process.platform;
  // What a run keeps for the next: the app's own data folder, where a mod may write.
  const cacheFolder = `${appHome().replaceAll("\\", "/")}/data/session-panel`;

  /** @type {Host["run"]} */
  const run = async (command, args, options = {}) => {
    try {
      return await exec(command, args, { cwd: options.cwd, timeout: options.timeout ?? COMMAND_TIMEOUT_MS });
    } catch (error) {
      throw new HostError(`${command}: ${error instanceof Error ? error.message : String(error)}`, { cause: error });
    }
  };

  return {
    platform,
    home: home().replaceAll("\\", "/"),
    now: () => Date.now(),
    utcOffsetMinutes: (instant) => -new Date(instant).getTimezoneOffset(),
    // Any host call ends the slice of script time, and this one costs next to nothing.
    pause: async () => {
      await exists(cacheFolder);
    },
    run,
    // A file that cannot be read is, for what this mod reads, a file that is not there.
    readText: (path) => readTextFile(path).catch(/** @returns {null} */ () => null),
    listDir: async (path) => ((await exists(path)) ? readdir(path) : []),
    exists: (path) => exists(path),
    readCache: async (name) => {
      try {
        const path = `${cacheFolder}/${name}`;
        return (await exists(path)) ? await readFile(path, "utf8") : null;
      } catch (error) {
        throw new HostError(`reading ${name}: ${error instanceof Error ? error.message : String(error)}`, {
          cause: error,
        });
      }
    },
    writeCache: async (name, text) => {
      try {
        await mkdir(cacheFolder, { recursive: true });
        await writeFile(`${cacheFolder}/${name}`, text);
      } catch (error) {
        throw new HostError(`writing ${name}: ${error instanceof Error ? error.message : String(error)}`, {
          cause: error,
        });
      }
    },
    ...createOsAccess(run, platform, hc),
  };
}
