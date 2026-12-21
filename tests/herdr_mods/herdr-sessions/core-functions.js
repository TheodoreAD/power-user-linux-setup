// The pure functions of the herdr-sessions core, under the names the golden files call them by. A
// golden argument is plain JSON, so a few functions get a small adapter here: a process table arrives
// as a list of `[pid, parent]` pairs and the core takes a Map, a list of transcripts becomes the
// predicate the core takes, and a function that returns a Map or several values returns JSON.
//
// Nothing in this file imports from Node: the QuickJS runner loads it too.

import { parseIsoInstant } from "../../../config/herdr-app/mods/herdr-sessions/shared/iso-time.js";
import {
  candidates,
  cleanTitle,
  counted,
  due,
  question,
  recent,
  replaceable,
  screenDue,
  tidy,
} from "../../../config/herdr-app/mods/herdr-sessions/core/namer.js";
import {
  descendsFrom,
  liveSessions,
  parseProcessTable,
} from "../../../config/herdr-app/mods/herdr-sessions/shared/process-tree.js";
import { offeredThisBoot } from "../../../config/herdr-app/mods/herdr-sessions/core/restore-plan.js";
import {
  paneLaunch,
  pendingWork,
  resumeArgv,
  resumeLine,
  resumesInPlace,
} from "../../../config/herdr-app/mods/herdr-sessions/core/resume.js";
import {
  buildSnapshot,
  comparable,
  paneEntries,
  summary,
} from "../../../config/herdr-app/mods/herdr-sessions/core/snapshot.js";
import {
  answered,
  moment,
  oneLine,
  parseLines,
  typed,
} from "../../../config/herdr-app/mods/herdr-sessions/core/transcript.js";
import { sameJson } from "../../../config/herdr-app/mods/herdr-sessions/shared/json.js";

/** @import { FunctionTable } from "../golden-runner.js" */

/**
 * @param {readonly (readonly [number, number])[]} pairs
 * @returns {Map<number, number>}
 */
export function tableOf(pairs) {
  return new Map(pairs);
}

/**
 * @param {readonly string[]} sessions the sessions that have a transcript
 * @returns {(session: string) => boolean}
 */
function hasTranscriptIn(sessions) {
  const known = new Set(sessions);
  return (session) => known.has(session);
}

/** @type {FunctionTable} */
export const coreFunctions = {
  // iso-time
  parseIsoMs: (/** @type {string} */ text) => {
    try {
      return parseIsoInstant(text);
    } catch (error) {
      if (error instanceof RangeError) return null; // the golden says the Python refused it too
      throw error;
    }
  },

  // namer
  cleanTitle,
  counted,
  due,
  screenDue,
  recent,
  replaceable,
  tidy,
  question,
  candidates: (
    /** @type {Parameters<typeof candidates>[0]} */ doc,
    /** @type {Parameters<typeof candidates>[1]} */ terminals,
    /** @type {Parameters<typeof candidates>[2]} */ claude,
    /** @type {[number, number][]} */ parents,
  ) => candidates(doc, terminals, claude, tableOf(parents)),

  // transcript
  oneLine,
  typed,
  moment,
  answered,
  parseLines: (/** @type {string[]} */ lines) => {
    const { turns, recap } = parseLines(lines);
    return [turns, recap];
  },

  // snapshot
  paneEntries,
  buildSnapshot: (
    /** @type {Parameters<typeof buildSnapshot>[0]} */ doc,
    /** @type {Parameters<typeof buildSnapshot>[1]} */ terminals,
    /** @type {Parameters<typeof buildSnapshot>[2]} */ claude,
    /** @type {[number, number][]} */ parents,
    /** @type {string} */ taken,
  ) => buildSnapshot(doc, terminals, claude, tableOf(parents), taken),
  comparable,
  sameForSaving: (
    /** @type {Parameters<typeof comparable>[0]} */ a,
    /** @type {Parameters<typeof comparable>[0]} */ b,
  ) => sameJson(comparable(a), comparable(b)),
  summary,

  // process-tree
  descendsFrom: (/** @type {number} */ pid, /** @type {number} */ ancestor, /** @type {[number, number][]} */ parents) =>
    descendsFrom(pid, ancestor, tableOf(parents)),
  parseProcessTable: (/** @type {string} */ text) => [...parseProcessTable(text).parents],
  liveSessions: (
    /** @type {string[]} */ texts,
    /** @type {number[]} */ running,
    /** @type {number} */ bootMs,
  ) =>
    // The folder's order is the operating system's, so both sides are put in the order of the ids.
    liveSessions(texts, new Set(running), bootMs).sort((a, b) => String(a.sessionId).localeCompare(String(b.sessionId))),

  // resume
  resumeArgv,
  resumeLine,
  resumesInPlace: (
    /** @type {Parameters<typeof resumesInPlace>[0]} */ space,
    /** @type {Parameters<typeof resumesInPlace>[1]} */ terminals,
    /** @type {Parameters<typeof resumesInPlace>[2]} */ claude,
    /** @type {[number, number][]} */ parents,
    /** @type {string[]} */ transcripts,
    /** @type {Parameters<typeof resumesInPlace>[5]} */ env,
  ) => resumesInPlace(space, terminals, claude, tableOf(parents), hasTranscriptIn(transcripts), env),
  paneLaunch: (
    /** @type {Parameters<typeof paneLaunch>[0]} */ pane,
    /** @type {string[]} */ running,
    /** @type {string[]} */ transcripts,
    /** @type {Parameters<typeof paneLaunch>[3]} */ env,
  ) => paneLaunch(pane, new Set(running), hasTranscriptIn(transcripts), env),
  pendingWork: (
    /** @type {Parameters<typeof pendingWork>[0]} */ snap,
    /** @type {Parameters<typeof pendingWork>[1]} */ doc,
    /** @type {Parameters<typeof pendingWork>[2]} */ terminals,
    /** @type {Parameters<typeof pendingWork>[3]} */ claude,
    /** @type {[number, number][]} */ parents,
    /** @type {string[]} */ transcripts,
    /** @type {Parameters<typeof pendingWork>[6]} */ env,
  ) => pendingWork(snap, doc, terminals, claude, tableOf(parents), hasTranscriptIn(transcripts), env),

  // boot
  offeredThisBoot,
};
