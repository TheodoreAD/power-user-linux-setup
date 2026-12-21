// The pure functions of the session panel's core, under the names the golden files call them by (the
// files `golden/generate_session_data.py` wrote). A golden argument is plain JSON, so a few functions
// get a small adapter here: a function that changes its argument returns it, one that returns a Map
// returns an object, and what the Python read from the machine (git's answer, a project file) arrives
// as an argument.
//
// Nothing in this file imports from Node: the QuickJS runner loads it too.

import { addAgentRecord, newAgent } from "../../../config/herdr-app/mods/session-panel/core/subagents.js";
import {
  buildFacts,
  gitFacts,
  limitsOf,
  parseSnapshot,
  runtimeVersions,
} from "../../../config/herdr-app/mods/session-panel/core/facts.js";
import {
  capped,
  diffLines,
  inputText,
  plain,
  readCalls,
  reportOf,
  resultText,
} from "../../../config/herdr-app/mods/session-panel/core/call-details.js";
import { describeTranscript, projectName } from "../../../config/herdr-app/mods/session-panel/core/history.js";
import { lineCounts, opcodes, unifiedDiff } from "../../../config/herdr-app/mods/session-panel/core/line-diff.js";
import {
  clockTime,
  commitTimes,
  createdAt,
  finishedPlans,
  heading,
  openQuestions,
  planGroup,
  planRows,
  questionStarts,
  retiredPlan,
  updatedAt,
} from "../../../config/herdr-app/mods/session-panel/core/plans.js";
import {
  changedFiles,
  present,
  shorten,
  shownCall,
  stampOf,
  tokenCounts,
} from "../../../config/herdr-app/mods/session-panel/core/present.js";
import {
  bestTitle,
  epochSeconds,
  excerpt,
  firstLine,
  noteTitle,
  parseRecord,
  promptText,
  queuedPrompt,
  turnStart,
} from "../../../config/herdr-app/mods/session-panel/core/records.js";
import {
  callLabel,
  commandLabel,
  commandProgram,
  fileChange,
  kindOf,
  newCall,
} from "../../../config/herdr-app/mods/session-panel/core/tool-calls.js";
import { lengthOf } from "../../../config/herdr-app/mods/session-panel/shared/text.js";
import { emptyState, feed, markResults } from "../../../config/herdr-app/mods/session-panel/core/turns.js";
import { asPython, pythonStamp } from "./support/python-shape.js";
import {
  addTokens,
  countUsage,
  counts,
  listPrice,
  noTokens,
} from "../../../config/herdr-app/mods/session-panel/core/usage.js";

/** @import { FunctionTable } from "../golden-runner.js" */
/** @import { Json, SessionState } from "../../../config/herdr-app/mods/session-panel/core/types.js" */

/**
 * @param {Map<string, [number, number]>} times
 * @returns {Record<string, [number, number]>}
 */
function timesObject(times) {
  return Object.fromEntries(times);
}

/** @type {FunctionTable} */
export const coreFunctions = {
  // records
  firstLine,
  excerpt,
  epochSeconds,
  promptText,
  queuedPrompt,
  turnStart,
  parseRecord,
  noteTitle: (/** @type {Record<string, string>} */ titles, /** @type {Json} */ record) => {
    noteTitle(titles, record);
    return titles;
  },
  bestTitle,

  // line-diff
  opcodes: (/** @type {string[]} */ a, /** @type {string[]} */ b) => opcodes(a, b),
  lineCounts,
  unifiedDiff,

  // usage
  noTokens,
  addTokens,
  counts,
  listPrice,
  countUsage: (
    /** @type {Record<string, number>} */ counted,
    /** @type {Parameters<typeof countUsage>[1]} */ into,
    /** @type {Json} */ record,
  ) => {
    countUsage(counted, into, record);
    return [counted, into];
  },

  // tool-calls
  commandLabel,
  commandProgram,
  kindOf,
  callLabel,
  fileChange,
  newCall,

  // turns
  emptyState: () => asPython(emptyState()),
  feed: (/** @type {string[]} */ lines) => {
    const state = emptyState();
    feed(state, lines);
    return asPython(state);
  },
  feedMore: (/** @type {SessionState} */ state, /** @type {string[]} */ lines) => {
    feed(state, lines);
    return asPython(state);
  },
  markResults: (/** @type {SessionState} */ state, /** @type {Json} */ record) => {
    markResults(state, record);
    return asPython(state);
  },

  // subagents
  newAgent: () => asPython(newAgent()),
  addAgentRecord: (
    /** @type {SessionState} */ state,
    /** @type {Parameters<typeof addAgentRecord>[1]} */ seen,
    /** @type {Json} */ record,
  ) => {
    addAgentRecord(state, seen, record);
    return [state.counted, asPython(seen)];
  },

  // present
  shorten,
  present,
  tokenCounts,
  stampOf: (/** @type {SessionState} */ state, /** @type {string} */ session, /** @type {number} */ limit) =>
    pythonStamp(stampOf(state, session, limit)),
  changedFiles,
  shownCall,

  // facts
  gitFacts,
  runtimeVersions: (
    /** @type {string | null} */ pyvenv,
    /** @type {string[]} */ markers,
    /** @type {Record<string, string>} */ outputs,
  ) =>
    // `ERR` and `TIMEOUT` stand for a version command that could not run.
    runtimeVersions(
      pyvenv,
      Object.fromEntries(
        markers.map((name) => [name, outputs[name] === "ERR" || outputs[name] === "TIMEOUT" ? null : (outputs[name] ?? "")]),
      ),
    ),
  parseSnapshot,
  limitsOf,
  buildFacts,

  // call-details
  plain,
  capped,
  diffLines,
  inputText,
  resultText,
  readCalls: (/** @type {string[]} */ lines, /** @type {string[]} */ wanted, /** @type {boolean} */ full) =>
    readCalls(lines, wanted, full),
  reportOf,

  // history
  // The Python took the `.name` of the folder, which for no folder at all is the one above it.
  projectName: (/** @type {string} */ cwd) => projectName(cwd) || "projects",
  describeTranscript,

  // plans
  heading,
  planGroup,
  // The Python counted characters; the offsets here are in UTF-16 units, which only the flow uses.
  questionStarts: (/** @type {string} */ text) => questionStarts(text).map((at) => lengthOf(text.slice(0, at))),
  openQuestions,
  commitTimes: (/** @type {string} */ log) => timesObject(commitTimes(log)),
  clockTime,
  createdAt,
  updatedAt,
  planRows,
  finishedPlans,
  retiredPlan,
};
