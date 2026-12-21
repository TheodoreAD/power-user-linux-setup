// What the toolbar draws, decided from what Herdr shows now: which buttons are on the bar, which have
// gone to the ⋮, the window's buttons, and how far the bar is inset. The view only draws it.

import { arranged, partition } from "../core/arrangement.js";
import { shownButtons } from "../core/buttons.js";
import { fitCount, toolbarSpace } from "../core/overflow.js";
import { leftInset, windowControls } from "../core/window-controls.js";
import { currentPreferences } from "./arrange.js";

/** @import { Button } from "../core/buttons.js" */
/** @import { Control } from "../core/window-controls.js" */
/** @import { Host } from "./host-type.js" */

/**
 * @typedef {object} ToolbarModel
 * @property {Button[]} visible the buttons on the bar, left to right
 * @property {Button[]} overflow the buttons in the ⋮, alphabetically: hidden ones and ones with no room
 * @property {Button[]} reachable every button whose `when` holds, in the toolbar's order, hidden ones too
 * @property {Control[]} controls the window's buttons to draw
 * @property {number} inset the bar's left padding
 */

/**
 * @param {Host} host
 * @param {readonly Button[]} buttons every button the layout defines
 * @param {number} barWidth the bar's width in the px a mod writes, which is the window's px divided by the zoom
 * @returns {ToolbarModel}
 */
export function toolbarModel(host, buttons, barWidth) {
  const root = host.layout();
  const win = host.window();
  const controls = windowControls(win);
  const inset = leftInset(win, root, host.zoom());
  const shown = shownButtons(buttons, root);
  const preferences = currentPreferences(host);
  const wanted = arranged(shown, preferences).filter((button) => !preferences.hidden.includes(button.id));
  const capacity = fitCount(wanted, toolbarSpace(barWidth, { windowControls: controls.length, inset }));
  const { visible, overflow } = partition(shown, preferences, capacity);
  return { visible, overflow, reachable: arranged(shown, preferences), controls, inset };
}
