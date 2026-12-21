// What a toolbar button does. A panel button shows or hides its panel, a command button runs an app
// command or another mod's. A failure is shown to the person as a notification, once, naming the button;
// a bug in this mod (anything that is not a ToolbarError) is not caught here.

import { ToolbarError } from "../core/errors.js";
import { planPanel } from "../core/layout-tree.js";

/** @import { Button, Action } from "../core/buttons.js" */
/** @import { Host } from "./host-type.js" */

/**
 * @param {Host} host
 * @param {Action} action
 * @param {"toggle" | "show"} mode "show" never hides a panel that is already shown
 * @throws {ToolbarError} when the action cannot run
 */
export function runAction(host, action, mode) {
  if (action.type === "panel") {
    for (const step of planPanel(action, host.layout(), mode)) host.run(step.name, step.args);
    return;
  }
  host.run(action.name, { ...action.args });
}

/**
 * Runs a button's action, and tells the person when it fails.
 * @param {Host} host
 * @param {Button} button
 * @param {"toggle" | "show"} [mode]
 * @returns {boolean} whether it ran
 */
export function runButton(host, button, mode = "toggle") {
  try {
    runAction(host, button.action, mode);
    return true;
  } catch (error) {
    if (!(error instanceof ToolbarError)) throw error;
    host.notify({ title: "Toolbar", body: `${button.label}: ${error.message}`, level: "error" });
    return false;
  }
}

/**
 * Runs one app command for a control that is not a button of the layout (a window button), and tells the
 * person when Herdr refuses it.
 * @param {Host} host
 * @param {string} label what the control is called
 * @param {string} command
 * @returns {boolean} whether it ran
 */
export function runCommand(host, label, command) {
  return runButton(host, {
    id: command,
    label,
    icon: undefined,
    tooltip: undefined,
    group: undefined,
    whenNode: undefined,
    action: { type: "command", name: command, args: {} },
  });
}
