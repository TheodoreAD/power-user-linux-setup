// Which panel each space had open, kept and brought back (core/panel-memory.js decides; this reads
// Herdr, runs the commands it asks for and saves what it keeps). It is called on a timer, never from
// render, because bringing a panel back issues layout commands, which a render must not.

import { ToolbarError } from "../core/errors.js";
import { childIds, findNode } from "../core/layout-tree.js";
import { newMemory, parsePanels, stepMemory } from "../core/panel-memory.js";

/** @import { Host } from "./host-type.js" */

/** The key under which the choices are kept on this machine, for this mod. */
export const PANELS_KEY = "panels";

/**
 * @typedef {object} MemoryTarget
 * @property {string} container the node that is shown or hidden
 * @property {string} stack the stack of panels inside it
 */

/**
 * @param {Host} host
 * @param {MemoryTarget} target
 * @returns {{ tick: () => void }} `tick` looks at the layout once, and is meant to be called every few hundred ms
 */
export function createPanelMemory(host, target) {
  let state = { ...newMemory(), panels: parsePanels(host.recall(PANELS_KEY)) };
  return {
    tick() {
      const space = host.spaces().find((each) => each.active);
      const root = host.layout();
      const container = findNode(root, target.container);
      const stack = findNode(root, target.stack);
      if (space === undefined || container === undefined || stack === undefined) return;
      const outcome = stepMemory(
        state,
        {
          container: target.container,
          stack: target.stack,
          spaceId: space.id,
          machine: space.machine,
          folder: space.folder,
          panes: host.panes(),
          tabIds: space.tabs.map((tab) => tab.id),
          hidden: container.hidden === true,
          active: stack.active,
          children: childIds(stack),
        },
        host.now(),
      );
      state = outcome.state;
      try {
        for (const step of outcome.steps) host.run(step.name, step.args);
      } catch (error) {
        // The restore is waited for and given up after a second, so one refused command is not retried.
        if (!(error instanceof ToolbarError)) throw error;
        host.warn(`panel memory: ${error.message}`);
      }
      if (outcome.changed) host.keep(PANELS_KEY, JSON.stringify(state.panels));
    },
  };
}
