// Restore: rebuild what a snapshot had. A lost space is recreated, its Claude panes running
// `claude --resume <session id>` in the session's folder. A space that survived keeps its panes:
// `claude --resume` is typed into each pane whose terminal held a session and is now an idle shell.
// Sessions that are still running are skipped.

import { planRestore } from "../core/restore-plan.js";
import { hasOwnTerminal, paneLaunch } from "../core/resume.js";
import { paneEntries, savedSessionIds } from "../core/snapshot.js";
import { runningClaudeSessions, sessionsWithTranscript } from "../shared/claude-files.js";
import { DataError, HostError } from "../shared/errors.js";
import { baseName } from "../shared/text.js";
import { readLayout, readLayoutAndTerminals } from "./herdr-core.js";
import { newestBefore, readSnapshot, snapshotNames, snapshotsFolder, takenAt } from "./snapshots.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */
/** @import { MachineEnv } from "../core/resume.js" */
/** @import { SavedSpace, SavedTab } from "../core/restore-plan.js" */
/** @import { Snapshot } from "../core/snapshot.js" */

/**
 * Seconds between starting terminals: shells started in the same second can race on a file their
 * profile writes at start (seen on Windows with a PowerShell module that has since been removed).
 */
export const LAUNCH_GAP_MS = 2000;

/**
 * @param {Host} host
 * @param {Pick<Settings, "stateDir">} settings
 * @param {string | undefined} path a snapshot file to restore, instead of the newest from before this boot
 * @param {number} bootMs
 * @returns {Promise<{ name: string, snap: Snapshot }>}
 * @throws {DataError} when there is none from before this boot
 */
async function pickSnapshot(host, settings, path, bootMs) {
  if (path !== undefined) return { name: baseName(path), snap: await readSnapshot(host, path) };
  const folder = snapshotsFolder(host, settings);
  const name = await newestBefore(
    await snapshotNames(host, folder),
    async (candidate) => takenAt(await readSnapshot(host, `${folder}/${candidate}`)),
    bootMs,
  );
  if (name === undefined) throw new DataError("no snapshot from before this boot; pass a file from `list`");
  return { name, snap: await readSnapshot(host, `${folder}/${name}`) };
}

/**
 * Runs a `herdr-app do` command, and waits the launch gap so the next terminal starts a moment later.
 * @param {Host} host
 * @param {string} command
 * @param {Record<string, unknown>} params
 * @returns {Promise<Record<string, unknown>>}
 */
async function launch(host, command, params) {
  const reply = await host.appDo(command, params);
  await host.sleep(LAUNCH_GAP_MS);
  return reply;
}

/**
 * @param {Record<string, unknown>} reply
 * @returns {string} the terminal a command made
 * @throws {HostError}
 */
function terminalOf(reply) {
  if (typeof reply.terminal !== "string") throw new HostError(`herdr-app made no terminal: ${JSON.stringify(reply)}`);
  return reply.terminal;
}

/**
 * The layout's pane id for a terminal (`pane.split` takes pane ids, not terminal addresses).
 * @param {Host} host
 * @param {string} terminal
 * @returns {Promise<string>}
 * @throws {HostError} when no pane holds it
 */
async function paneOf(host, terminal) {
  const doc = await readLayout(host);
  const spaces = doc.value?.spaces;
  for (const space of Array.isArray(spaces) ? spaces : []) {
    for (const tab of Array.isArray(space?.tabs) ? space.tabs : []) {
      for (const pane of paneEntries(tab?.root ?? {})) {
        if (pane.content.terminal === terminal && pane.id !== null) return pane.id;
      }
    }
  }
  throw new HostError(`no pane holds ${terminal}`);
}

/**
 * Recreates one tab, and its space the first time.
 * @param {Host} host
 * @param {SavedSpace} space
 * @param {string | null} spaceId the space made for an earlier tab of this one, if any
 * @param {SavedTab} tab
 * @param {ReadonlySet<string>} running
 * @param {(session: string) => boolean} hasTranscript
 * @param {MachineEnv} env
 * @returns {Promise<string>} the space's id
 */
async function restoreTab(host, space, spaceId, tab, running, hasTranscript, env) {
  const [first, ...splits] = tab.panes.filter(hasOwnTerminal);
  if (!first) throw new DataError("a tab to restore has no terminal");
  const [folder, argv] = paneLaunch(first, running, hasTranscript, env);
  /** @type {Record<string, unknown>} */
  const params = { folder: folder || space.folder || null, focus: false };
  if (argv) params.argv = argv;
  /** @type {Record<string, unknown>} */
  let made;
  let id = spaceId;
  if (spaceId === null) {
    if (space.name) params.name = space.name;
    if (tab.name) params.tab = tab.name;
    made = await launch(host, "space.new", params);
    id = String(made.space);
  } else {
    params.space = spaceId;
    if (tab.name) params.name = tab.name;
    made = await launch(host, "tab.new", params);
  }
  let last = terminalOf(made);
  for (const pane of splits) {
    const [, splitArgv] = paneLaunch(pane, running, hasTranscript, env);
    /** @type {Record<string, unknown>} */
    const split = { direction: pane.direction, pane: await paneOf(host, last) };
    if (splitArgv) split.argv = splitArgv;
    const reply = await launch(host, "pane.split", split);
    last = typeof reply.terminal === "string" ? reply.terminal : last;
  }
  return String(id);
}

/**
 * @param {Host} host
 * @param {Pick<Settings, "stateDir">} settings
 * @param {{ snapshot?: string, dryRun: boolean }} options
 * @returns {Promise<string[]>} what was, or with `dryRun` would be, done, one line each
 * @throws {DataError} when there is no snapshot to restore
 */
export async function restoreSessions(host, settings, { snapshot, dryRun }) {
  const table = await host.processTable();
  const { name, snap } = await pickSnapshot(host, settings, snapshot, table.bootMs);
  const { doc, terminals } = await readLayoutAndTerminals(host);
  const { sessions } = await runningClaudeSessions(host, table);
  const transcripts = await sessionsWithTranscript(host, savedSessionIds(snap));
  /** @type {MachineEnv} */
  const env = { platform: host.platform, shell: null };
  const hasTranscript = (/** @type {string} */ session) => transcripts.has(session);
  const running = new Set(sessions.map((s) => s.sessionId));
  const plan = planRestore({
    snap: /** @type {{ spaces: SavedSpace[] }} */ (/** @type {unknown} */ (snap)),
    sourceName: name,
    dryRun,
    doc,
    terminals,
    claude: sessions,
    parents: table.parents,
    hasTranscript,
    env,
  });
  const lines = [plan.header];
  /** @type {SavedSpace | undefined} */
  let currentSpace;
  /** @type {string | null} */
  let spaceId = null;
  for (const step of plan.steps) {
    lines.push(...step.lines);
    if (dryRun) continue;
    try {
      if ("send" in step) {
        await host.hcSend(step.send.terminal, step.send.text);
        await host.sleep(LAUNCH_GAP_MS);
      } else if ("tab" in step) {
        if (step.tab.space !== currentSpace) {
          currentSpace = step.tab.space;
          spaceId = null;
        }
        spaceId = await restoreTab(host, step.tab.space, spaceId, step.tab.tab, running, hasTranscript, env);
      }
    } catch (error) {
      if (!(error instanceof HostError)) throw error;
      lines.push(`      failed: ${error.message}`);
    }
  }
  return lines;
}
