// The sessions Claude Code kept for a folder, newest first, each described from the two ends of its
// transcript, and whether one is running now. Nothing in the panel asks for this yet; it is the part of
// the Python helper's `history` command that the port keeps, as `service.history`.

import { describeTranscript, projectName, SAMPLE_BYTES } from "../core/history.js";
import { runningClaudeSessions } from "../shared/claude-files.js";
import { HostError } from "../shared/errors.js";

/** @import { Json } from "../core/types.js" */
/** @import { Host } from "./host-type.js" */

/**
 * @param {Host} host
 * @param {{ cwd: string, limit?: number, sampleBytes?: number }} request
 * @returns {Promise<Json[]>}
 */
export async function historyFlow(host, request) {
  const { cwd, limit = 30, sampleBytes = SAMPLE_BYTES } = request;
  const running = new Set((await runningClaudeSessions(host)).sessions.map((session) => session.sessionId));
  const folder = `${host.home}/.claude/projects/${projectName(cwd)}`;
  const files = await host.listJsonl(folder);
  /** @type {Json[]} */
  const sessions = [];
  for (const file of limit ? files.slice(0, limit) : files) {
    const id = file.name.replace(/\.jsonl$/u, "");
    const path = `${folder}/${file.name}`;
    try {
      const empty = file.size === 0;
      const head = empty ? "" : await host.readFrom(path, 0, Math.min(sampleBytes, file.size));
      const from = Math.max(0, file.size - sampleBytes);
      const tail = empty ? "" : await host.readFrom(path, from, file.size - from);
      sessions.push({ id, updated: file.mtimeMs / 1000, running: running.has(id), ...describeTranscript(head, tail) });
    } catch (error) {
      if (!(error instanceof HostError)) throw error; // gone since it was listed
    }
  }
  return sessions;
}
