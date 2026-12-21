// The open plans of the repo a folder is in, and the plans finished most recently, retired ones
// included. plan-conveyor's `plans.py` says which plans there are, so that skill has to be installed,
// and so does a Python to run it: it is the one program this mod still starts for its own sake. The
// times of day come from git: the first and last commit of a plan's file, shown where they fall on the
// plan's own dates.

import {
  choosePlans,
  commitTimes,
  FINISHED_SHOWN,
  finishedEntries,
  finishedPlans,
  HEAD_BYTES,
  PLAN_BYTES,
  planEntry,
  RETIRED_SECONDS,
  retiredKey,
  retiredPlan,
} from "../core/plans.js";
import { truthy } from "../core/python.js";
import { HostError, ModError } from "../shared/errors.js";
import { isRecord } from "../shared/json.js";
import { baseName } from "../shared/text.js";
import { git } from "./facts.js";
import { remembered } from "./store.js";

/** @import { Json } from "../core/types.js" */
/** @import { PlanInfo } from "../core/plans.js" */
/** @import { Host } from "./host-type.js" */
/** @import { Store } from "./store.js" */

/** plans.py could not say which plans a folder has. */
export class PlansError extends ModError {}

const PLANS_TIMEOUT_MS = 30_000;
const SKILL = ".agents/skills/plan-conveyor/scripts/plans.py";
// What a shell answers for a program that is not there.
const NOT_FOUND = new Set([126, 127, 9009]);

/**
 * @param {string} platform
 * @returns {string[][]} the programs that may run a Python script, best first, each with its leading arguments
 */
function pythons(platform) {
  return platform === "win32" || platform === "windows" ? [["python"], ["py", "-3"]] : [["python3"], ["python"]];
}

/**
 * @param {Host} host
 * @returns {string}
 */
export function plansScript(host) {
  return `${host.home}/${SKILL}`;
}

/**
 * Whether the Plans tab can work here: plan-conveyor's script is installed and a Python can run it.
 * @param {Host} host
 * @returns {Promise<boolean>}
 */
export async function plansAvailable(host) {
  if (!(await host.exists(plansScript(host)))) return false;
  for (const [command = "", ...leading] of pythons(host.platform)) {
    try {
      const done = await host.run(command, [...leading, "--version"], { timeout: 10_000 });
      if (!NOT_FOUND.has(done.code)) return true;
    } catch (error) {
      if (!(error instanceof HostError)) throw error;
    }
  }
  return false;
}

/**
 * A plan-conveyor listing as rows.
 * @param {Host} host
 * @param {...string} args
 * @returns {Promise<Json[]>}
 * @throws {PlansError}
 */
async function askPlansPy(host, ...args) {
  const script = plansScript(host);
  if (!(await host.exists(script))) throw new PlansError("plan-conveyor is not installed");
  let started = false;
  /** @type {string} */
  let stdout = "";
  for (const [command = "", ...leading] of pythons(host.platform)) {
    try {
      const done = await host.run(command, [...leading, script, ...args, "--json"], { timeout: PLANS_TIMEOUT_MS });
      if (NOT_FOUND.has(done.code)) continue;
      started = true;
      stdout = done.stdout;
      break;
    } catch (error) {
      if (!(error instanceof HostError)) throw error;
    }
  }
  if (!started) throw new PlansError("python3 is not installed, which plan-conveyor needs");
  let rows;
  try {
    rows = JSON.parse(stdout);
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    throw new PlansError("no plans for this folder"); // plans.py answers in words when the folder is no repo, or needs a decision
  }
  if (!Array.isArray(rows)) throw new PlansError("no plans for this folder");
  return rows.filter(isRecord);
}

/**
 * @param {string} path
 * @returns {string} the folder a file is in
 */
function folderOf(path) {
  return path.slice(0, Math.max(path.lastIndexOf("/"), path.lastIndexOf("\\"), 0));
}

/**
 * When each plan file was first and last committed, asking git once for each folder.
 * @param {Host} host
 * @param {readonly string[]} paths
 * @returns {Promise<Record<string, [number, number]>>}
 */
async function timesOf(host, paths) {
  /** @type {Map<string, Map<string, [number, number]>>} */
  const known = new Map();
  /** @type {Record<string, [number, number]>} */
  const times = {};
  for (const path of paths) {
    const folder = folderOf(path);
    let inFolder = known.get(folder);
    if (inFolder === undefined) {
      inFolder = commitTimes(
        await git(host, folder, "log", "-M", "--relative", "--name-status", "--format=%x01%at", "--", "."),
      );
      known.set(folder, inFolder);
    }
    const pair = inFolder.get(baseName(path));
    if (pair !== undefined) times[path] = pair;
  }
  return times;
}

/**
 * The text of a plan file up to the size a plan is read to, or nothing when it cannot be read.
 * @param {Host} host
 * @param {string} path
 * @returns {Promise<string | null>}
 */
async function readPlan(host, path) {
  const text = await host.readText(path);
  if (text !== null) return text;
  try {
    return await host.readFrom(path, 0, PLAN_BYTES); // longer than a text file may be, or not there
  } catch (error) {
    if (!(error instanceof HostError)) throw error;
    return null;
  }
}

/**
 * The plans this repo retired last, read out of git history and remembered for a minute.
 * @param {Host} host
 * @param {Store} store
 * @param {string} cwd
 * @returns {Promise<Json[]>}
 */
async function retiredPlans(host, store, cwd) {
  const offset = (/** @type {number} */ instant) => host.utcOffsetMinutes(instant);
  return remembered(store, host.now(), `retired:${cwd}`, RETIRED_SECONDS * 1000, async () => {
    let entries;
    try {
      entries = await askPlansPy(host, "archive", "--path", cwd, "--limit", String(FINISHED_SHOWN));
    } catch (error) {
      if (error instanceof PlansError) return [];
      throw error;
    }
    const gone = finishedEntries(entries);
    const times = await timesOf(host, gone.map(retiredKey));
    /** @type {Json[]} */
    const plans = [];
    for (const entry of gone) {
      const shown = await git(host, String(entry.root), "show", `${String(entry.sha)}^:${String(entry.path)}`);
      plans.push(retiredPlan(entry, { times, shown }, offset));
    }
    return plans;
  });
}

/**
 * What the plan files hold that the list shows: the open questions of those listed, and a title for
 * those that have none.
 * @param {Host} host
 * @param {Json[]} listed the plans that are shown
 * @param {Json[]} others the finished ones
 * @returns {Promise<{ texts: Record<string, string>, heads: Record<string, string> }>}
 */
async function readPlans(host, listed, others) {
  /** @type {Record<string, string>} */
  const texts = {};
  /** @type {Record<string, string>} */
  const heads = {};
  for (const row of [...listed, ...others]) {
    const path = String(row.path);
    const wantsQuestions = listed.includes(row);
    if (!wantsQuestions && truthy(row.title)) continue;
    const text = await readPlan(host, path);
    if (text === null) continue;
    if (wantsQuestions) texts[path] = text;
    if (!truthy(row.title)) heads[path] = text.slice(0, HEAD_BYTES);
  }
  return { texts, heads };
}

/**
 * The open plans of the repo `cwd` is in, and the plans finished last.
 * @param {Host} host
 * @param {Store} store
 * @param {{ cwd: string, limit?: number }} request
 * @returns {Promise<Json>} what the panel draws, or `{ error }`
 */
export async function plansFlow(host, store, request) {
  const { cwd, limit = 8 } = request;
  const offset = (/** @type {number} */ instant) => host.utcOffsetMinutes(instant);
  try {
    const rows = await askPlansPy(host, "list", "--all", "--limit", "0", "--scope", "repo", "--path", cwd);
    const retired = await retiredPlans(host, store, cwd);
    const inRepo = rows.filter((row) => typeof row.path === "string" && row.where !== "unscoped");
    const times = await timesOf(
      host,
      inRepo.map((row) => String(row.path)),
    );
    const { counts, shown } = choosePlans(rows, limit, times, offset);
    const done = inRepo.filter((row) =>
      ["landed", "abandoned", "superseded"].some((word) => String(row.status).startsWith(word)),
    );
    const { texts, heads } = await readPlans(
      host,
      shown.map((one) => one.row),
      done,
    );
    /** @type {PlanInfo} */
    const info = { times, texts, heads };
    const plans = shown.map(({ row, updated }) => planEntry(row, updated, info, offset));
    return { cwd, counts, plans, finished: finishedPlans(rows, retired, info, offset) };
  } catch (error) {
    if (error instanceof PlansError) return { error: error.message };
    throw error;
  }
}
