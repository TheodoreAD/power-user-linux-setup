// The commands the mod answers to (core/commands.js names them): a button by id, the ⋮ menu, and the
// next and previous panel. This is the keyboard's way in, so a command that cannot do what it says
// tells the person rather than doing nothing.

import { panelAfter, parseCommand } from "../core/commands.js";
import { runButton } from "./actions.js";
import { toolbarModel } from "./toolbar-model.js";

/** @import { Button } from "../core/buttons.js" */
/** @import { Host } from "./host-type.js" */

/**
 * @typedef {object} HandlerInput
 * @property {Host} host
 * @property {() => readonly Button[]} buttons every button the layout defines
 * @property {() => void} openMenu opens the ⋮ menu
 */

/**
 * @param {HandlerInput} input
 * @returns {(text: string) => void} handles one delivered command
 */
export function createCommandHandler({ host, buttons, openMenu }) {
  return (text) => {
    const command = parseCommand(text);
    if (command === undefined) {
      host.warn(`unknown command "${text}"`);
      return;
    }
    if (command.kind === "overflow") {
      openMenu();
      return;
    }
    // A width of nothing is fine here: only the order and the `when` filter are used, not what fits.
    const { reachable } = toolbarModel(host, buttons(), 0);
    if (command.kind === "button") {
      const button = reachable.find((each) => each.id === command.id);
      if (button === undefined) {
        host.notify({ title: "Toolbar", body: `There is no button "${command.id}" in this layout`, level: "warning" });
        return;
      }
      runButton(host, button);
      return;
    }
    const next = panelAfter(reachable, host.layout(), command.delta);
    if (next === undefined) {
      host.notify({ title: "Toolbar", body: "No button opens a panel", level: "warning" });
      return;
    }
    runButton(host, next, "show");
  };
}
