// What restoring a snapshot would do, as a list of steps each with the lines it says. The same list
// is what a dry run prints and what a real run walks, so the dialog and the action cannot disagree.

import { asMilliseconds } from "../shared/iso-time.js";
import { BOOT_SLACK_MS } from "../shared/process-tree.js";
import { baseName } from "../shared/text.js";
import { hasOwnTerminal, paneLaunch, resumesInPlace, spaceIds } from "./resume.js";
import { summary } from "./snapshot.js";

/** @import { LiveTerminal, MachineEnv, SavedPane } from "./resume.js" */

/**
 * @typedef {object} SavedTab
 * @property {string | null} [id]
 * @property {string} [name]
 * @property {SavedPane[]} panes
 */

/**
 * @typedef {object} SavedSpace
 * @property {string | null} [id]
 * @property {string} [name]
 * @property {string | null} [folder]
 * @property {SavedTab[]} tabs
 */

/**
 * @typedef {{ lines: string[] }} Say a step that only says something
 * @typedef {{ lines: string[], send: { terminal: string, text: string } }} Send a line to type into a surviving pane
 * @typedef {{ lines: string[], tab: { space: SavedSpace, tab: SavedTab } }} MakeTab a tab to recreate, with its space the first time
 * @typedef {Say | Send | MakeTab} Step
 */

/**
 * @typedef {object} RestoreInput
 * @property {{ spaces: SavedSpace[] }} snap
 * @property {string} sourceName the snapshot's file name
 * @property {boolean} dryRun
 * @property {{ value?: { spaces?: unknown } | null }} doc herdr-core's layout document now
 * @property {readonly LiveTerminal[]} terminals
 * @property {readonly { pid: number | string, sessionId: string }[]} claude the running sessions
 * @property {ReadonlyMap<number, number>} parents
 * @property {(session: string) => boolean} hasTranscript
 * @property {MachineEnv} env
 */

/**
 * @param {SavedSpace} space
 * @returns {string}
 */
function labelOf(space) {
  return space.name || baseName(space.folder || "~");
}

/**
 * @param {RestoreInput} input
 * @returns {{ header: string, steps: Step[] }}
 */
export function planRestore(input) {
  const { snap, doc, terminals, claude, parents, hasTranscript, env } = input;
  const existing = spaceIds(doc);
  const running = new Set(claude.map((s) => s.sessionId));
  const header = `${input.dryRun ? "would restore" : "restoring"} ${input.sourceName}: ${summary(snap)}`;
  /** @type {Step[]} */
  const steps = [];
  for (const space of snap.spaces) {
    const label = labelOf(space);
    if (existing.has(String(space.id))) {
      const resumes = resumesInPlace(space, terminals, claude, parents, hasTranscript, env);
      if (resumes.length === 0) {
        steps.push({ lines: [`- ${label}: still open, nothing to resume`] });
        continue;
      }
      steps.push({ lines: [`- ${label}: still open`] });
      for (const [terminal, text, what] of resumes) {
        steps.push({ lines: [`    resume in ${terminal}: ${what}`], send: { terminal, text } });
      }
      continue;
    }
    const tabs = space.tabs.filter((tab) => tab.panes.some(hasOwnTerminal));
    if (tabs.length === 0) continue;
    steps.push({ lines: [`- ${label}`] });
    for (const tab of tabs) {
      const panes = tab.panes.filter(hasOwnTerminal);
      const [first, ...splits] = panes;
      if (!first) continue;
      const lines = [`    ${tab.name || "(unnamed tab)"}: ${paneLaunch(first, running, hasTranscript, env)[2]}`];
      for (const pane of splits) {
        lines.push(`      split ${pane.direction}: ${paneLaunch(pane, running, hasTranscript, env)[2]}`);
      }
      steps.push({ lines, tab: { space, tab } });
    }
  }
  return { header, steps };
}

/**
 * Whether the offer to restore was already made since this boot. The boot time is derived from an
 * uptime counter on Windows, so two readings differ by milliseconds; a minute apart counts as one boot.
 * @param {string | null} marker the text of the marker file, or null when there is none
 * @param {number} bootMs
 * @returns {boolean}
 */
export function offeredThisBoot(marker, bootMs) {
  if (marker === null) return false;
  const value = marker.trim() === "" ? Number.NaN : Number(marker);
  return !Number.isNaN(value) && Math.abs(asMilliseconds(value) - bootMs) < BOOT_SLACK_MS;
}
