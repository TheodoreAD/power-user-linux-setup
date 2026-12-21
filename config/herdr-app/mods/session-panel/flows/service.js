// What the panel asks for, as one object over a Host. Each method answers with the JSON the view reads:
// what the Python helper printed for the same command, or `{ error }` with the reason. A method never
// rejects, because the one thing the view can do with a failure is say what it was.

import { callFlow } from "./calls.js";
import { historyFlow } from "./history.js";
import { plansAvailable, plansFlow } from "./plans.js";
import { sessionFlow } from "./sessions.js";
import { createStore } from "./store.js";

/** @import { Json } from "../core/types.js" */
/** @import { Host } from "./host-type.js" */
/** @import { SessionRequest } from "./sessions.js" */

/**
 * @param {unknown} error
 * @returns {Json}
 */
function failed(error) {
  return { error: error instanceof Error ? error.message : String(error) };
}

/**
 * @param {Host} host
 * @param {{ persistEveryMs?: number, loadBytes?: number }} [options]
 */
export function createPanelService(host, options = {}) {
  const store = createStore(options);
  return {
    store,

    /**
     * The prompt timeline of one session.
     * @param {SessionRequest} request
     * @returns {Promise<Json>}
     */
    async session(request) {
      try {
        return await sessionFlow(host, store, request);
      } catch (error) {
        return failed(error);
      }
    },

    /**
     * Tool calls in full.
     * @param {{ id: string, call: readonly string[], full?: boolean }} request
     * @returns {Promise<Json>}
     */
    async call(request) {
      try {
        return await callFlow(host, store, request);
      } catch (error) {
        return failed(error);
      }
    },

    /**
     * The sessions Claude Code kept for a folder, newest first.
     * @param {{ cwd: string, limit?: number }} request
     * @returns {Promise<Json>}
     */
    async history(request) {
      try {
        return { cwd: request.cwd, sessions: await historyFlow(host, request) };
      } catch (error) {
        return failed(error);
      }
    },

    /**
     * The open plans of the repo a folder is in.
     * @param {{ cwd: string, limit?: number }} request
     * @returns {Promise<Json>}
     */
    async plans(request) {
      try {
        return await plansFlow(host, store, request);
      } catch (error) {
        return failed(error);
      }
    },

    /**
     * Which of the skills the panel draws from can be used on this machine.
     * @returns {Promise<Json>}
     */
    async installed() {
      try {
        return { plans: await plansAvailable(host) };
      } catch (error) {
        return failed(error);
      }
    },
  };
}
