// Running a real program for the integration tests: what the app's `exec` and `hc` are, as node's own
// `execFile`. Both mods' real hosts use it, so a program is started the same way for either.
import { execFile } from "node:child_process";

/** The same deadline the mods give every program they start. */
export const DEADLINE_MS = 30_000;

/**
 * @param {string} command
 * @param {string[]} args
 * @param {{ cwd?: string, timeout?: number }} [options]
 * @returns {Promise<{ code: number, stdout: string, stderr: string }>} code -1 when it could not start
 */
export function execute(command, args, options = {}) {
  return new Promise((resolve) => {
    execFile(
      command,
      args,
      { cwd: options.cwd, timeout: options.timeout ?? DEADLINE_MS, maxBuffer: 256 * 1024 * 1024, encoding: "utf8" },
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