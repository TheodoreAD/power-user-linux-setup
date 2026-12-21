// The plans of the repo a folder is in, as the panel lists them: what is moving first, then the most
// recently updated ideas, each with its title, status, when it was created and last updated, and the
// open questions it holds; and the plans finished most recently. plan-conveyor's `plans.py` says which
// plans there are; everything here is a function of what it answered and of what git and the plan
// files said, which the flow reads and hands in.

import { formatIso } from "../shared/iso-time.js";
import {
  baseName,
  SPACE_CLASS,
  splitTextLines,
  splitTextLinesKeepEnds,
  splitWords,
  squeeze,
  stripSpace,
} from "../shared/text.js";
import { truthy } from "./python.js";

/** @import { Json } from "./types.js" */

/**
 * Commit times of the files of a folder: when each was first and last committed.
 * @typedef {Map<string, [number, number]>} CommitTimes
 */
/**
 * The zone of the machine: minutes east of UTC, or what they are at an instant (milliseconds), since
 * they change with summer time.
 * @typedef {number | ((instant: number) => number)} Offset
 */
/**
 * What the flow read for the plans: the commit times of each file by its path, the text of each plan
 * file (for its open questions) and the first bytes of each (for a title).
 * @typedef {object} PlanInfo
 * @property {Record<string, [number, number]>} times
 * @property {Record<string, string>} texts
 * @property {Record<string, string>} heads
 */

export const PLAN_BYTES = 512 * 1024; // a plan is read for its questions up to this size
export const HEAD_BYTES = 4096;
export const FINISHED_SHOWN = 8;
export const RETIRED_SECONDS = 60; // how long the retired plans are kept: reading them out of history takes a second
const OPEN_QUESTION = "NEEDS CLARIFICATION";
const PLAN_DATE = /^([0-9]{4}-[0-9]{2}-[0-9]{2})-/u;
const SPACE = `[${SPACE_CLASS}]`;
const QUESTION_RE = new RegExp(
  `^${SPACE}*(?:>${SPACE}*)*(?:(?:[-*+]|[0-9]+[.)])${SPACE}*(?:\\[[ xX]\\]${SPACE}+)?)?\\[${OPEN_QUESTION}:`,
  "u",
);
const FENCE_RE = new RegExp(`^${SPACE}*(\`\`\`|~~~)`, "u");
const GROUP_ORDER = ["in-progress", "planned", "blocked", "idea"];
const DONE = ["landed", "abandoned", "superseded"];

/**
 * The group a plan's status belongs to: a status that starts `blocked on ...` is one group.
 * @param {string} status
 * @returns {string}
 */
export function planGroup(status) {
  return status.startsWith("blocked") ? "blocked" : status;
}

/**
 * @param {unknown} status
 * @returns {boolean} whether the plan is finished: its status starts with a word that says so
 */
function isDone(status) {
  return typeof status === "string" && DONE.some((word) => status.startsWith(word));
}

/**
 * A plan's first heading, or its file name without the date when it has none.
 * @param {string} text
 * @param {string} path
 * @returns {string}
 */
export function heading(text, path) {
  for (const line of splitTextLines(text)) if (line.startsWith("# ")) return stripSpace(line.slice(2));
  const name = baseName(path);
  const dot = name.lastIndexOf(".");
  const stem = dot > 0 && dot < name.length - 1 ? name.slice(0, dot) : name;
  return stem.replace(PLAN_DATE, "").replaceAll("-", " ");
}

/**
 * Where each open question's `[` is, by plan-conveyor's rule (`TAG_RE` in its plans.py): the tag opens
 * its own line, after an optional quote, list marker or task box, outside a code fence. Anywhere else
 * it is a mention of the syntax.
 * @param {string} text
 * @returns {number[]}
 */
export function questionStarts(text) {
  /** @type {number[]} */
  const starts = [];
  /** @type {string | null} */
  let fence = null;
  let offset = 0;
  for (const line of splitTextLinesKeepEnds(text)) {
    const opened = FENCE_RE.exec(line);
    const question = opened ? null : QUESTION_RE.exec(line);
    if (opened) {
      const mark = opened[1] ?? "";
      fence = fence === mark ? null : (fence ?? mark);
    } else if (fence === null && question) {
      starts.push(offset + question[0].length - `[${OPEN_QUESTION}:`.length);
    }
    offset += line.length;
  }
  return starts;
}

/**
 * The `[NEEDS CLARIFICATION: ...]` blocks of a plan, each on one line. A block can span lines and hold
 * brackets of its own, such as a link or a code span, so its end is found by counting brackets, not by
 * the first `]`. One that never closes is ignored.
 * @param {string} text
 * @returns {string[]}
 */
export function openQuestions(text) {
  const marker = `[${OPEN_QUESTION}:`;
  /** @type {string[]} */
  const found = [];
  for (const begin of questionStarts(text)) {
    let depth = 0;
    for (let end = begin; end < text.length; end++) {
      depth += (text[end] === "[" ? 1 : 0) - (text[end] === "]" ? 1 : 0);
      if (depth === 0) {
        found.push(squeeze(text.slice(begin + marker.length, end)));
        break;
      }
    }
  }
  return found;
}

/**
 * From `git log --name-status --format=%x01%at`, newest first: when each file was first and last
 * committed, under the name it has now.
 * @param {string} log
 * @returns {CommitTimes}
 */
export function commitTimes(log) {
  /** @type {Map<string, string>} */
  const names = new Map();
  /** @type {CommitTimes} */
  const times = new Map();
  let stamp = 0;
  for (const line of log.split("\n")) {
    if (line.startsWith("\u0001")) {
      stamp = Number(line.slice(1));
      continue;
    }
    const [kind = "", ...paths] = line.split("\t");
    const last = paths[paths.length - 1];
    if (last === undefined) continue;
    const now = names.get(last) ?? last;
    if (kind.startsWith("R")) names.set(paths[0] ?? last, now);
    times.set(now, [stamp, times.get(now)?.[1] ?? stamp]);
  }
  return times;
}

/**
 * The time of day an instant has on this machine's clock: `2026-12-21 04:05`.
 * @param {number} stamp seconds since 1970
 * @param {Offset} offset
 * @returns {string}
 */
export function clockTime(stamp, offset) {
  const instant = Math.floor(stamp * 1000);
  const minutes = typeof offset === "number" ? offset : offset(instant);
  return formatIso(instant, minutes).slice(0, 16).replace("T", " ");
}

/**
 * `day` with the time of day, when the first commit was made that day. A plan committed here later
 * than it was written keeps its date alone.
 * @param {string | null} day
 * @param {[number, number] | null | undefined} times
 * @param {Offset} offset
 * @returns {string | null}
 */
export function createdAt(day, times, offset) {
  if (!times) return day;
  const first = clockTime(times[0], offset);
  return day === null || first.startsWith(day) ? first : day;
}

/**
 * The last commit, unless the plan says it was updated after that: an edit not committed yet.
 * @param {string | null} day
 * @param {[number, number] | null | undefined} times
 * @param {Offset} offset
 * @returns {string | null}
 */
export function updatedAt(day, times, offset) {
  if (!times) return day;
  const last = clockTime(times[1], offset);
  return day === null || last.slice(0, 10) >= day ? last : day;
}

/**
 * @param {string | null | undefined} first
 * @param {string | null | undefined} second
 * @returns {number} descending by text, as `sorted(key=str, reverse=True)` does
 */
function newestFirst(first, second) {
  const a = first ?? "";
  const b = second ?? "";
  return a < b ? 1 : a > b ? -1 : 0;
}

/**
 * @param {Json[]} rows
 * @returns {Json[]} the rows the panel may show: of a repo, with a status, not finished
 */
function openRows(rows) {
  return rows.filter(
    (row) =>
      typeof row.path === "string" &&
      row.where !== "unscoped" &&
      typeof row.status === "string" &&
      row.status !== "" &&
      !isDone(row.status),
  );
}

/**
 * The plans worth showing from plans.py's listing, in the order they are shown: everything that is
 * moving, then `limit` ideas. Unscoped plans belong to no repo, so they are left out. Within a group
 * the most recently updated comes first.
 * @param {Json[]} rows
 * @param {number} limit ideas to show besides plans that are moving; 0 for all
 * @param {Record<string, [number, number]>} times
 * @param {Offset} offset
 * @returns {{ counts: Record<string, number>, shown: { row: Json, updated: string | null }[] }}
 */
export function choosePlans(rows, limit, times, offset) {
  const mine = openRows(rows);
  /** @type {Record<string, number>} */
  const counts = {};
  for (const row of mine) {
    const group = planGroup(String(row.status));
    counts[group] = (counts[group] ?? 0) + 1;
  }
  /** @type {Map<string, string | null>} */
  const updated = new Map();
  for (const row of mine) {
    const path = String(row.path);
    updated.set(path, updatedAt(truthy(row.updated) ? String(row.updated) : null, times[path], offset));
  }
  const rank = (/** @type {Json} */ row) => {
    const at = GROUP_ORDER.indexOf(planGroup(String(row.status)));
    return at < 0 ? GROUP_ORDER.length : at;
  };
  const byRecent = [...mine].sort((a, b) => newestFirst(updated.get(String(a.path)), updated.get(String(b.path))));
  const ordered = byRecent.sort((a, b) => rank(a) - rank(b));
  /** @type {{ row: Json, updated: string | null }[]} */
  const shown = [];
  let ideas = 0;
  for (const row of ordered) {
    if (planGroup(String(row.status)) === "idea") {
      ideas += 1;
      if (limit && ideas > limit) continue;
    }
    shown.push({ row, updated: updated.get(String(row.path)) ?? null });
  }
  return { counts, shown };
}

/**
 * One plan of the list, with what was read of its file.
 * @param {Json} row
 * @param {string | null} updated
 * @param {PlanInfo} info
 * @param {Offset} offset
 * @returns {Json}
 */
export function planEntry(row, updated, info, offset) {
  const path = String(row.path);
  const name = baseName(path);
  const created = PLAN_DATE.exec(name);
  const questions = path in info.texts ? openQuestions(info.texts[path] ?? "") : [];
  return {
    path,
    file: name,
    title: truthy(row.title) ? row.title : heading(info.heads[path] ?? "", path),
    status: row.status,
    created: createdAt(created ? (created[1] ?? null) : null, info.times[path], offset),
    updated,
    where: row.where ?? null,
    questions: questions.length,
    open_questions: questions,
  };
}

/**
 * The plans worth showing from plans.py's listing.
 * @param {Json[]} rows
 * @param {number} limit
 * @param {PlanInfo} info
 * @param {Offset} offset
 * @returns {Json}
 */
export function planRows(rows, limit, info, offset) {
  const { counts, shown } = choosePlans(rows, limit, info.times, offset);
  return { counts, plans: shown.map(({ row, updated }) => planEntry(row, updated, info, offset)) };
}

/**
 * The plans finished last: those marked done and still there, and those already retired.
 * @param {Json[]} rows
 * @param {Json[]} retired
 * @param {PlanInfo} info
 * @param {Offset} offset
 * @returns {Json[]}
 */
export function finishedPlans(rows, retired, info, offset) {
  /** @type {Json[]} */
  const present = rows
    .filter(
      (row) => typeof row.path === "string" && row.where !== "unscoped" && isDone(truthy(row.status) ? row.status : ""),
    )
    .map((row) => {
      const path = String(row.path);
      return {
        file: baseName(path),
        title: truthy(row.title) ? row.title : heading(info.heads[path] ?? "", path),
        status: splitWords(String(row.status))[0],
        finished: updatedAt(truthy(row.updated) ? String(row.updated) : null, info.times[path], offset),
      };
    });
  const key = (/** @type {Json} */ plan) => (truthy(plan.finished) ? String(plan.finished) : "");
  const newest = [...present, ...retired].sort((a, b) => newestFirst(key(a), key(b)));
  return newest.slice(0, FINISHED_SHOWN);
}

/**
 * One of `plans.py archive`'s entries, with its title and when it was retired.
 * @param {Json} entry
 * @param {{ times: Record<string, [number, number]>, shown: string }} info the commit times by path, and
 *   what `git show` printed of the file before it was deleted
 * @param {Offset} offset
 * @returns {Json}
 */
export function retiredPlan(entry, info, offset) {
  const path = String(entry.path);
  const times = info.times[retiredKey(entry)];
  const status = truthy(entry.status) ? String(entry.status) : "";
  return {
    file: baseName(path),
    title: heading(info.shown, path),
    // A plan can be retired with its status never moved on.
    status: isDone(status) ? (splitWords(status)[0] ?? "") : "retired",
    finished: times ? clockTime(times[1], offset) : (entry.deleted ?? null),
  };
}

/**
 * @param {Json} entry
 * @returns {string} where an archive entry's file was: its root and its path under it
 */
export function retiredKey(entry) {
  return `${String(entry.root).replace(/[\\/]+$/u, "")}/${String(entry.path)}`;
}

/**
 * @param {Json[]} entries `plans.py archive`'s entries
 * @returns {Json[]} those that finished: a file that left one folder for another moved, it did not finish
 */
export function finishedEntries(entries) {
  return entries.filter(
    (entry) => truthy(entry.sha) && truthy(entry.root) && truthy(entry.path) && !truthy(entry.live),
  );
}
