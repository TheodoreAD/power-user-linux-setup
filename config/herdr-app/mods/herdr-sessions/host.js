// The one file of this mod that imports Herdr's own modules. It turns them into the plain functions of
// the Host contract (flows/host-type.js); everything else is handed a Host, so everything else runs
// under Node in a test on a fake. Nothing here runs at load: `createHost` is called by the mod when
// it starts.

// Herdr's engine names its built-in modules without the `node:` prefix (types/gpui-kit.d.ts declares them so).
// biome-ignore lint/style/useNodejsImportProtocol: see above
import { exists, mkdir, readdir, unlink } from "fs/promises";
import { exec, hc, home, readTextFile, writeTextFile } from "herdr";
// biome-ignore lint/style/useNodejsImportProtocol: see above
import process from "process";
import { createFileActions } from "./flows/file-actions.js";
import { createOsActions } from "./flows/os-actions.js";
import { HostError } from "./shared/errors.js";
import { isRecord } from "./shared/json.js";
import { COMMAND_TIMEOUT_MS, createOsAccess } from "./shared/os-access.js";

/** @import { Host } from "./flows/host-type.js" */

/** `herdr-app do` starts terminals, which can take a while on a slow machine. */
const APP_DO_TIMEOUT_MS = 60_000;

/**
 * @param {(ms: number) => Promise<void>} sleep waits; Herdr's mod engine has no `setTimeout`, so the
 *   view passes one built on its own timer
 * @returns {Host}
 */
export function createHost(sleep) {
  const platform = process.platform;

  /** @type {Host["run"]} */
  const run = async (command, args, options = {}) => {
    try {
      return await exec(command, args, { cwd: options.cwd, timeout: options.timeout ?? COMMAND_TIMEOUT_MS });
    } catch (error) {
      throw new HostError(`${command}: ${error instanceof Error ? error.message : String(error)}`, { cause: error });
    }
  };

  /** @type {Host["appDo"]} */
  const appDo = async (command, params) => {
    const done = await run("herdr-app", ["do", command, JSON.stringify(params)], { timeout: APP_DO_TIMEOUT_MS });
    /** @type {unknown} */
    let reply;
    try {
      reply = JSON.parse(done.stdout);
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
      reply = { error: (done.stdout + done.stderr).trim() || `exit code ${done.code}` }; // its JSON carries the error
    }
    if (!isRecord(reply)) throw new HostError(`herdr-app do ${command}: answered ${JSON.stringify(reply)}`);
    if ("error" in reply) throw new HostError(`herdr-app do ${command}: ${String(reply.error)}`);
    return reply;
  };

  /** @type {Host["hcSend"]} */
  const hcSend = async (terminal, text) => {
    const done = await hc(["send", terminal, text]);
    if (done.code !== 0) {
      throw new HostError((done.stderr || done.stdout).trim() || `hc send exit code ${done.code}`);
    }
  };

  return {
    platform,
    home: home().replaceAll("\\", "/"),
    now: () => Date.now(),
    utcOffsetMinutes: (instant) => -new Date(instant).getTimezoneOffset(),
    sleep,
    run,
    appDo,
    hcSend,
    readText: (path) => readTextFile(path),
    writeText: async (path, text, expected) => {
      await writeTextFile(path, text, expected);
    },
    listDir: async (path) => ((await exists(path)) ? readdir(path) : []),
    exists: (path) => exists(path),
    ...createOsAccess(run, platform, hc),
    ...createOsActions(run, platform),
    ...createFileActions({ mkdir, unlink, exists }),
  };
}
