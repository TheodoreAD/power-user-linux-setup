// The command lines this mod asks the operating system to run that the session panel does not: a request
// to herdr-core piped to `hc connect`, a folder made and files removed. The ones both mods need (a file's
// size and time, a read from an offset, the process table) are in shared/os-commands.js, with the
// rules every Windows script here follows. Each builder returns `{ command, args }` for the host's
// `exec`; each parser reads what it printed. They are pure, so the lines are tested as strings.

import { isRecord } from "../shared/json.js";
import { osFamily, powershell, psQuote, UTF8_OUT, winPath } from "../shared/os-commands.js";

/** @import { CommandLine } from "../shared/os-commands.js" */

/**
 * `hc connect --json` fed one JSON-RPC request per line. `exec` has no standard input, so a shell
 * pipes the requests in. Non-ASCII is escaped, because Windows PowerShell 5.1 pipes text to a program
 * in the OEM code page.
 * @param {string} platform
 * @param {readonly { method: string, params: Record<string, unknown> }[]} requests
 * @returns {CommandLine}
 */
export function rpcCommand(platform, requests) {
  const lines = requests.map((request, id) =>
    asciiJson({ jsonrpc: "2.0", id, method: request.method, params: request.params }),
  );
  if (osFamily(platform) === "windows") {
    // Windows PowerShell 5.1 starts what it pipes with a UTF-8 byte order mark whatever `$OutputEncoding`
    // says (measured on this machine), and `hc` answers a first line that begins with one with a parse
    // error. A first, empty line takes that mark; its reply has no id, and parseRpcReplies skips it.
    return powershell(`${UTF8_OUT}@(${["", ...lines].map(psQuote).join(",")}) | hc connect --json`);
  }
  return { command: "sh", args: ["-c", `printf '%s\\n' "$@" | hc connect --json`, "sh", ...lines] };
}

/**
 * JSON with every character above U+007E written as an escape.
 * @param {unknown} value
 * @returns {string}
 */
export function asciiJson(value) {
  // Without the `u` flag, so an emoji is matched as the two UTF-16 units JSON escapes it as.
  return JSON.stringify(value).replace(
    /[^\u0020-\u007e]/g,
    (ch) => `\\u${ch.charCodeAt(0).toString(16).padStart(4, "0")}`,
  );
}

/**
 * The replies `hc connect` printed, matched to the requests by id.
 * @param {string} text
 * @param {readonly { method: string }[]} requests
 * @returns {unknown[]} each request's result, in order
 * @throws {Error} when a reply is missing or carries an error
 */
export function parseRpcReplies(text, requests) {
  /** @type {Map<number, { error?: unknown, result?: unknown }>} */
  const replies = new Map();
  for (const line of text.split(/\r?\n/u)) {
    if (line.trim() === "") continue;
    /** @type {unknown} */
    let reply;
    try {
      reply = JSON.parse(line);
    } catch (error) {
      if (error instanceof SyntaxError) continue; // a line that is not a reply
      throw error;
    }
    if (isRecord(reply) && typeof reply.id === "number") {
      replies.set(reply.id, { error: reply.error, result: reply.result });
    }
  }
  return requests.map((request, id) => {
    const reply = replies.get(id);
    if (reply === undefined || reply.error !== undefined) {
      throw new Error(`hc ${request.method} failed: ${JSON.stringify(reply?.error ?? null)}`);
    }
    return reply.result;
  });
}

/**
 * Creates a folder and its parents.
 * @param {string} platform
 * @param {string} dir
 * @returns {CommandLine}
 */
export function makeDirCommand(platform, dir) {
  if (osFamily(platform) === "windows") {
    return powershell(`New-Item -ItemType Directory -Force -Path ${psQuote(winPath(dir))} | Out-Null`);
  }
  return { command: "mkdir", args: ["-p", "--", dir] };
}

/**
 * Deletes files, and says nothing about one that is already gone.
 * @param {string} platform
 * @param {readonly string[]} paths
 * @returns {CommandLine}
 */
export function removeFilesCommand(platform, paths) {
  if (osFamily(platform) === "windows") {
    return powershell(
      `Remove-Item -LiteralPath ${paths.map((p) => psQuote(winPath(p))).join(",")} -Force -ErrorAction SilentlyContinue`,
    );
  }
  return { command: "rm", args: ["-f", "--", ...paths] };
}
