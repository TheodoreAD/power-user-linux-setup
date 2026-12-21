// The flows of the session panel, under the names the golden files call them by: each is run over a
// folder of invented files held by the fake Host, and answers what the Python's `load`, `cmd_call`,
// `cmd_session`, `history` and `cmd_plans` answered over the same files in a temporary folder.
// The programs the Python ran (git, plans.py) are scripted by what the golden file says they printed.

import { callFlow } from "../../../config/herdr-app/mods/session-panel/flows/calls.js";
import { historyFlow } from "../../../config/herdr-app/mods/session-panel/flows/history.js";
import { plansFlow } from "../../../config/herdr-app/mods/session-panel/flows/plans.js";
import { sessionFlow } from "../../../config/herdr-app/mods/session-panel/flows/sessions.js";
import { createStore } from "../../../config/herdr-app/mods/session-panel/flows/store.js";
import { loadSession } from "../../../config/herdr-app/mods/session-panel/flows/transcripts.js";
import { CACHE, HOME, answer, createFakeHost } from "./support/fake-host.js";
import { asPython, portStamp, pythonStamp } from "./support/python-shape.js";

/** @import { FunctionTable } from "../golden-runner.js" */
/** @import { FakeOptions } from "./support/fake-host.js" */

/**
 * @param {Record<string, string>} files names under the home folder
 * @returns {Record<string, string>} absolute paths
 */
function underHome(files) {
  return Object.fromEntries(Object.entries(files).map(([name, text]) => [`${HOME}/${name}`, text]));
}

/**
 * @template T
 * @param {T} value
 * @returns {T}
 */
const copy = (value) => JSON.parse(JSON.stringify(value));

/**
 * `load` over a folder and a script of steps, once with a store that is new at each load (what a new
 * run of the Python was: nothing but the cache file) and once with one kept.
 * @param {Record<string, string>} files
 * @param {{ load?: string, write?: [string, string], append?: [string, string], cache?: [string, string] }[]} steps
 * @param {boolean} kept
 */
async function loads(files, steps, kept) {
  const { host, files: fs } = createFakeHost({ files: underHome(files) });
  const options = { persistEveryMs: 0 };
  let store = createStore(options);
  const states = [];
  for (const step of steps) {
    if (step.write) fs.set(`${HOME}/${step.write[0]}`, step.write[1]);
    else if (step.append) fs.set(`${HOME}/${step.append[0]}`, (fs.get(`${HOME}/${step.append[0]}`) ?? "") + step.append[1]);
    else if (step.cache) {
      const [stem, how] = step.cache;
      const path = `${CACHE}/${stem}.json`;
      if (how === "drop") fs.delete(path);
      else if (how === "garbage") fs.set(path, "{ not json");
      else if (how === "no-version") fs.set(path, "{}");
      else if (how === "old-version") fs.set(path, JSON.stringify({ ...JSON.parse(fs.get(path) ?? "{}"), version: 12 }));
    } else if (step.load) {
      if (!kept) store = createStore(options);
      states.push(asPython(copy(await loadSession(host, store, `${HOME}/${step.load}`))));
    }
  }
  return states;
}

/**
 * @param {Record<string, string>} files
 * @param {Record<string, unknown>} env what the session flow's Python was given: the running sessions, the
 *   process table, git's answers and the clock
 * @returns {FakeOptions}
 */
function sessionWorld(files, env) {
  /** @type {Record<string, string>} */
  const all = underHome(files);
  const sessions = /** @type {{ pid: number }[]} */ (env.sessions ?? []);
  for (const record of sessions) all[`${HOME}/.claude/sessions/${record.pid}.json`] = JSON.stringify(record);
  const git = /** @type {{ status?: string, diff?: string }} */ (env.git ?? {});
  return {
    files: all,
    parents: new Map(Object.entries(/** @type {Record<string, number>} */ (env.parents ?? {})).map(([pid, parent]) => [Number(pid), parent])),
    bootMs: Number(env.bootSeconds ?? 0) * 1000,
    now: Number(env.now ?? 1_766_138_400) * 1000,
    run: (command, args) => {
      if (command !== "git") return undefined;
      const rest = args.slice(args.indexOf("-C") + 2);
      return answer((rest[0] === "status" ? git.status : git.diff) ?? "");
    },
  };
}

/** @type {FunctionTable} */
export const flowFunctions = {
  loadFlow: (/** @type {Record<string, string>} */ files, /** @type {Parameters<typeof loads>[1]} */ steps) =>
    loads(files, steps, false),
  loadFlowKept: (/** @type {Record<string, string>} */ files, /** @type {Parameters<typeof loads>[1]} */ steps) =>
    loads(files, steps, true),

  callFlow: async (
    /** @type {Record<string, string>} */ files,
    /** @type {string} */ id,
    /** @type {string[]} */ call,
    /** @type {boolean} */ full,
  ) => {
    const { host } = createFakeHost({ files: underHome(files) });
    return callFlow(host, createStore(), { id, call, full });
  },

  sessionFlow: async (
    /** @type {Record<string, string>} */ files,
    /** @type {{ pid?: number, id?: string, transcript?: string, limit?: number, known?: string }} */ request,
    /** @type {Record<string, unknown>} */ env,
  ) => {
    const { host } = createFakeHost(sessionWorld(files, env));
    const known = request.known === undefined ? {} : { known: portStamp(request.known) };
    const asked = { ...request, ...known, ...(request.transcript ? { transcript: `${HOME}/${request.transcript}` } : {}) };
    const reply = await sessionFlow(host, createStore(), asked);
    return typeof reply.stamp === "string" ? { ...reply, stamp: pythonStamp(reply.stamp) } : reply;
  },

  historyFlow: async (
    /** @type {Record<string, string>} */ files,
    /** @type {Record<string, number>} */ mtimes,
    /** @type {string} */ cwd,
    /** @type {number} */ limit,
    /** @type {string[]} */ running,
  ) => {
    const sessions = running.map((id, n) => ({ pid: 900 + n, sessionId: id }));
    const world = sessionWorld(files, { sessions, parents: Object.fromEntries(sessions.map((one) => [one.pid, 1])) });
    const { host } = createFakeHost({
      ...world,
      mtimes: Object.fromEntries(Object.entries(mtimes).map(([name, seconds]) => [`${HOME}/${name}`, seconds])),
    });
    return historyFlow(host, { cwd, limit, sampleBytes: 400 });
  },

  plansFlow: async (
    /** @type {Record<string, string>} */ files,
    /** @type {{ plans?: Record<string, string>, git?: Record<string, string> }} */ script,
    /** @type {{ cwd: string, limit?: number, texts?: Record<string, string>, zone?: number, now?: number }} */ request,
  ) => {
    const plansPy = `${HOME}/.agents/skills/plan-conveyor/scripts/plans.py`;
    const { host } = createFakeHost({
      files: { ...underHome(files), ...request.texts },
      offsetMinutes: request.zone ?? 0,
      now: (request.now ?? 1_766_138_400) * 1000,
      run: (command, args) => {
        if (command === "python3" && args[0] === plansPy) return answer(script.plans?.[args.slice(1).join(" ")] ?? "");
        if (command !== "git") return undefined;
        const at = args.indexOf("-C");
        return answer(script.git?.[`${args[at + 1]}|${args.slice(at + 2).join(" ")}`] ?? "");
      },
    });
    return plansFlow(host, createStore(), { cwd: request.cwd, limit: request.limit ?? 8 });
  },
};
