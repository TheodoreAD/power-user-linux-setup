// Copy of shared/process-tree.js: edit the source, then run `inv herdr.sync-shared`

// The process tree, and what it says about which Claude Code sessions are running. The mod itself has
// no pid and no process table, so the table arrives as text from a per-OS command (os-commands.js)
// and is parsed here.

import { isRecord } from "./json.js";

/**
 * @typedef {object} ClaudeSession one of Claude Code's own records of a running session
 * @property {number | string} pid
 * @property {string} sessionId
 * @property {string | null} [cwd]
 * @property {string | null} [name]
 * @property {number | null} [updatedAt]
 * @property {number} [startedAt] epoch milliseconds
 * @property {string} [jobId] of a session in the background: the id `claude attach` takes
 */

/** Slack for a boot time derived from an uptime counter, which moves if the clock is set. */
export const BOOT_SLACK_MS = 60_000;

/**
 * Whether `pid` is `ancestor` or has it somewhere above it in the process tree.
 * @param {number} pid
 * @param {number} ancestor
 * @param {ReadonlyMap<number, number>} parents each process id and its parent's
 * @returns {boolean}
 */
export function descendsFrom(pid, ancestor, parents) {
  const seen = new Set();
  let current = pid;
  while (current && !seen.has(current)) {
    if (current === ancestor) return true;
    seen.add(current);
    current = parents.get(current) ?? 0;
  }
  return false;
}

/**
 * The process table a per-OS command printed: `pid ppid` rows, optionally a `boot <ms>` row with the
 * machine's boot time as epoch milliseconds, and an `attach <pid> <id>` row for each `claude attach`.
 * Anything else in the text is skipped.
 * @param {string} text
 * @returns {{ parents: Map<number, number>, attached: Map<number, string>, bootMs: number | undefined }}
 */
export function parseProcessTable(text) {
  /** @type {Map<number, number>} */
  const parents = new Map();
  /** @type {Map<number, string>} */
  const attached = new Map();
  /** @type {number | undefined} */
  let bootMs;
  for (const line of text.split(/\r?\n/u)) {
    const row = /^\s*(\d+)\s+(\d+)\s*$/u.exec(line);
    if (row) {
      parents.set(Number(row[1]), Number(row[2]));
      continue;
    }
    const attach = /^\s*attach\s+(\d+)\s+([\w-]+)\s*$/u.exec(line);
    if (attach) attached.set(Number(attach[1]), attach[2] ?? "");
    const boot = /^\s*boot\s+(\d+)\s*$/u.exec(line);
    if (boot) bootMs = Number(boot[1]);
  }
  return { parents, attached, bootMs };
}

/**
 * Claude Code's records of its sessions, without the ones a reboot or a crash left behind.
 *
 * A record outlives a process that did not exit cleanly, and counting it as running makes restore
 * skip the very session it should resume. So its pid has to be running, and the session has to have
 * started since this boot: a live pid alone may belong to an unrelated process by now.
 * @param {readonly string[]} texts the contents of each `~/.claude/sessions/*.json`
 * @param {ReadonlySet<number>} running the ids of the processes that are running
 * @param {number} bootMs when the machine started, epoch milliseconds
 * @returns {ClaudeSession[]}
 */
export function liveSessions(texts, running, bootMs) {
  const earliest = bootMs - BOOT_SLACK_MS;
  /** @type {ClaudeSession[]} */
  const sessions = [];
  for (const text of texts) {
    /** @type {unknown} */
    let record;
    try {
      record = JSON.parse(text);
    } catch (error) {
      if (error instanceof SyntaxError) continue; // damaged or half written: not a session
      throw error;
    }
    if (!isRecord(record) || !record.sessionId || !record.pid) continue;
    const started = typeof record.startedAt === "number" ? record.startedAt : 0; // milliseconds since the epoch
    if (running.has(Number(record.pid)) && (!started || started >= earliest)) {
      sessions.push(/** @type {ClaudeSession} */ (record));
    }
  }
  return sessions;
}
