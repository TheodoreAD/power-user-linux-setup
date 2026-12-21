// Pending: how many things restore would do now. With `once`, only the first time since this boot, so
// the mod offers a restore by itself once per boot and not on every reload.

import { offeredThisBoot } from "../core/restore-plan.js";
import { pendingWork } from "../core/resume.js";
import { savedSessionIds } from "../core/snapshot.js";
import { runningClaudeSessions, sessionsWithTranscript } from "../shared/claude-files.js";
import { readLayoutAndTerminals } from "./herdr-core.js";
import { newestBefore, readSnapshot, snapshotNames, snapshotsFolder, stateFolder, takenAt } from "./snapshots.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */

/** The boot the mod last offered a restore for. */
const OFFERED_FILE = "offered-boot";

/**
 * @param {Host} host
 * @param {Pick<Settings, "stateDir">} settings
 * @param {{ once: boolean }} options
 * @returns {Promise<number>} how many things restore would do; 0 after the first offer of a boot when `once`
 */
export async function pendingRestore(host, settings, { once }) {
  const table = await host.processTable();
  const marker = `${stateFolder(host, settings)}/${OFFERED_FILE}`;
  const markerText = await host.readText(marker);
  if (once && offeredThisBoot(markerText, table.bootMs)) return 0;
  const folder = snapshotsFolder(host, settings);
  const name = await newestBefore(
    await snapshotNames(host, folder),
    async (candidate) => takenAt(await readSnapshot(host, `${folder}/${candidate}`)),
    table.bootMs,
  );
  if (name === undefined) return 0;
  const snap = await readSnapshot(host, `${folder}/${name}`);
  const { doc, terminals } = await readLayoutAndTerminals(host);
  const { sessions } = await runningClaudeSessions(host, table);
  const transcripts = await sessionsWithTranscript(host, savedSessionIds(snap));
  const n = pendingWork(
    /** @type {Parameters<typeof pendingWork>[0]} */ (/** @type {unknown} */ (snap)),
    doc,
    terminals,
    sessions,
    table.parents,
    (session) => transcripts.has(session),
    { platform: host.platform, shell: null },
  );
  if (once && n > 0) {
    if (!(await host.exists(stateFolder(host, settings)))) await host.makeDir(stateFolder(host, settings));
    await host.writeText(marker, String(table.bootMs), markerText);
  }
  return n;
}
