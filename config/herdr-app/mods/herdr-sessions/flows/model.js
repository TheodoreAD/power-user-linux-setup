// Asks a model what to call a tab. Claude Code sessions are named by Claude Code's small model run as
// `claude -p` with no tools, settings or saved session, on the same account; `namer_command` in the
// mod's settings replaces that for every session, so a local model works too.

import { modelCommand } from "../core/model-command.js";
import { question, tidy } from "../core/namer.js";
import { HostError } from "../shared/errors.js";
import { stateFolder } from "./snapshots.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */
/** @import { NamingSession } from "../core/namer.js" */

/** A model call that has not answered in this long is given up on. */
export const MODEL_TIMEOUT_MS = 90_000;

/**
 * @param {Host} host
 * @param {Settings} settings
 * @param {string} current the tab's name now, or an empty string
 * @param {NamingSession} session
 * @returns {Promise<string | undefined>} undefined when the model's reply is not a name
 * @throws {HostError} when the model cannot be run or fails
 */
export async function askModel(host, settings, current, session) {
  const folder = stateFolder(host, settings);
  if (!(await host.exists(folder))) await host.makeDir(folder);
  const { command, args } = modelCommand(settings, question(current, session));
  const done = await host.run(command, args, { cwd: folder, timeout: MODEL_TIMEOUT_MS });
  if (done.code !== 0) {
    throw new HostError(`the naming model failed: ${(done.stderr || done.stdout).trim().slice(0, 200)}`);
  }
  return tidy(done.stdout);
}
