// The other computers Herdr is connected to: their profiles from `hc machine ls --json`, kept fresh while
// the window is in front, and the repair of one that was rebuilt (remove its profile, add it again under
// the same name). A repair is kept across restarts, because removing the profile and then losing the
// window must not leave a machine that cannot be reached and cannot be repaired from the list.

import { parseJson } from "../core/json.js";
import { isRebuilt, parseMachines, readRepairs, reconnectCommands } from "../core/machines.js";

/** @import { MachineProfile, Repair } from "../core/machines.js" */
/** @import { Host, Runner } from "./host-type.js" */

/** How often the profiles are asked for again while the window is in front, in ms. */
export const PROFILES_REFRESH_MS = 10_000;
/** How long `hc` may take, in ms. */
export const HC_TIMEOUT_MS = 30_000;
/** What the repairs are kept under, on this machine. */
export const REPAIRS_KEY = "machines-repairing";

/**
 * @param {Host} host
 */
export function createMachines(host) {
  /** @type {MachineProfile[]} */
  let profiles = [];
  /** @type {Record<string, Repair>} */
  let repairs = readRepairs(parseJson(host.recall(REPAIRS_KEY) ?? ""));
  let asked = -Infinity;
  let asking = false;

  function saveRepairs() {
    const kept = Object.fromEntries(
      Object.entries(repairs).map(([name, repair]) => [name, { ...repair, busy: false }]),
    );
    host.keep(REPAIRS_KEY, JSON.stringify(kept));
  }

  /**
   * @param {string} name
   * @param {Partial<Repair>} change
   * @param {Runner} runner
   */
  function setRepair(name, change, runner) {
    const was = repairs[name];
    if (was === undefined) return;
    repairs = { ...repairs, [name]: { ...was, ...change } };
    saveRepairs();
    runner.notify();
  }

  /**
   * @param {Runner} runner
   * @returns {Promise<void>}
   */
  async function refresh(runner) {
    asking = true;
    asked = host.now();
    try {
      const result = await host.hc(["machine", "ls", "--json"]);
      if (result.code !== 0) throw new Error(result.stderr.trim() || `hc exited ${result.code}`);
      profiles = parseMachines(result.stdout);
      // A repair that has done its work (the machine answers) is over.
      const open = Object.entries(repairs).filter(([name]) => {
        const profile = profiles.find((one) => one.name === name);
        return !(profile !== undefined && profile.state === "connected");
      });
      if (open.length !== Object.keys(repairs).length) {
        repairs = Object.fromEntries(open);
        saveRepairs();
      }
      runner.notify();
    } catch (error) {
      // `hc` is missing or the core is restarting: keep what was known and try again later.
      host.warn(`machines: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      asking = false;
    }
  }

  return {
    profiles: () => profiles,
    repairs: () => repairs,
    /**
     * @param {Runner} runner
     */
    tick(runner) {
      if (asking || host.window()?.active !== true || host.now() - asked < PROFILES_REFRESH_MS) return;
      runner.spawn(() => refresh(runner));
    },
    /**
     * Replaces the profile of a machine that was rebuilt with one for the core that answers there now.
     * @param {string} name
     * @param {Runner} runner
     */
    reconnect(name, runner) {
      const machine = profiles.find((one) => one.name === name) ?? repairs[name]?.machine;
      if (machine === undefined || repairs[name]?.busy === true) return;
      if (repairs[name] === undefined && !isRebuilt(machine)) return;
      repairs = { ...repairs, [name]: { machine, removed: repairs[name]?.removed === true, busy: true, error: null } };
      saveRepairs();
      runner.notify();
      runner.spawn(async () => {
        const [remove, add] = reconnectCommands(machine);
        try {
          if (repairs[name]?.removed !== true && remove !== undefined) {
            const removed = await host.hc(remove);
            if (removed.code !== 0) throw new Error(removed.stderr.trim() || `hc exited ${removed.code}`);
            setRepair(name, { removed: true }, runner);
          }
          if (add !== undefined) {
            const added = await host.hc(add);
            if (added.code !== 0) throw new Error(added.stderr.trim() || `hc exited ${added.code}`);
          }
          setRepair(name, { busy: false, error: null }, runner);
        } catch (error) {
          setRepair(name, { busy: false, error: error instanceof Error ? error.message : String(error) }, runner);
        }
        asked = -Infinity;
      });
    },
  };
}
