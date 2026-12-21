// Copy of shared/claude-files.js: edit the source, then run `inv herdr.sync-shared`

// Claude Code's own files under `~/.claude`: its record of each session that runs, and the transcripts.

import { liveSessions } from "./process-tree.js";

/** @import { ProcessTable } from "./os-types.js" */
/** @import { ClaudeSession } from "./process-tree.js" */

/**
 * What reading Claude Code's files asks of a mod's Host: the home folder, text files, folders and the
 * process table. Both mods' Hosts have all of it.
 * @typedef {object} ClaudeHost
 * @property {string} home the user's home directory, with `/` separators
 * @property {(path: string) => Promise<string | null>} readText a text file of at most 1 MiB, or null if absent
 * @property {(path: string) => Promise<string[]>} listDir the names in a folder; none when it is absent
 * @property {(path: string) => Promise<boolean>} exists
 * @property {() => Promise<ProcessTable>} processTable
 */

/**
 * @param {ClaudeHost} host
 * @returns {{ sessions: string, projects: string }} the two folders of Claude Code this mod reads
 */
export function claudeFolders(host) {
  return { sessions: `${host.home}/.claude/sessions`, projects: `${host.home}/.claude/projects` };
}

/**
 * Claude Code's records of its sessions, without the ones a reboot or a crash left behind, and the
 * process table and boot time they were judged against.
 * @param {ClaudeHost} host
 * @param {ProcessTable} [known] a process table already read, so it is not read twice
 * @returns {Promise<{ sessions: ClaudeSession[], parents: Map<number, number>, bootMs: number }>}
 */
export async function runningClaudeSessions(host, known) {
  const { parents, bootMs } = known ?? (await host.processTable());
  const folder = claudeFolders(host).sessions;
  const names = (await host.listDir(folder)).filter((name) => name.endsWith(".json"));
  /** @type {string[]} */
  const texts = [];
  for (const name of names) {
    const text = await host.readText(`${folder}/${name}`);
    if (text !== null) texts.push(text);
  }
  return { sessions: liveSessions(texts, new Set(parents.keys()), bootMs), parents, bootMs };
}

/**
 * Where a session's transcript is: `~/.claude/projects/<folder>/<session id>.jsonl`.
 * @param {ClaudeHost} host
 * @param {string} sessionId
 * @returns {Promise<string | undefined>}
 */
export async function findTranscript(host, sessionId) {
  const folder = claudeFolders(host).projects;
  for (const project of await host.listDir(folder)) {
    const path = `${folder}/${project}/${sessionId}.jsonl`;
    if (await host.exists(path)) return path;
  }
  return undefined;
}

/**
 * Which of these sessions have a transcript.
 * @param {ClaudeHost} host
 * @param {Iterable<string>} sessionIds
 * @returns {Promise<Set<string>>}
 */
export async function sessionsWithTranscript(host, sessionIds) {
  const found = new Set();
  for (const id of new Set(sessionIds)) {
    if ((await findTranscript(host, id)) !== undefined) found.add(id);
  }
  return found;
}
