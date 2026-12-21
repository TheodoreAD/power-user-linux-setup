// The commands the mod answers to, which are how a panel button is reached from the keyboard. Herdr
// delivers `tsukimori-toolbar.<command>` (from keys.json, the command palette or `herdr-app do`) as the
// text after the dot, so `tsukimori-toolbar.button:files` arrives as "button:files".
//
//   button:<id>   what clicking that button does, for any button the layout defines
//   overflow      opens the ⋮ menu
//   next-panel    shows the next panel, in the toolbar's order, and previous-panel the one before
//
// None of them is bound to a key by this mod: a keys.json is the person's.

import { isPanelShown } from "./layout-tree.js";

/** @import { Button } from "./buttons.js" */

/** @typedef {{ kind: "button", id: string } | { kind: "overflow" } | { kind: "cycle", delta: 1 | -1 }} Command */

const BUTTON_PREFIX = "button:";

/**
 * @param {string} text what Herdr delivered
 * @returns {Command | undefined} undefined for a command this mod does not know
 */
export function parseCommand(text) {
  if (text.startsWith(BUTTON_PREFIX) && text.length > BUTTON_PREFIX.length) {
    return { kind: "button", id: text.slice(BUTTON_PREFIX.length) };
  }
  if (text === "overflow") return { kind: "overflow" };
  if (text === "next-panel") return { kind: "cycle", delta: 1 };
  if (text === "previous-panel") return { kind: "cycle", delta: -1 };
  return undefined;
}

/**
 * The panel button a step forward or back lands on, wrapping round. Only panel buttons count, in the
 * order given; when none is on show, forward lands on the first and back on the last.
 * @param {readonly Button[]} buttons the buttons in the order the toolbar shows them, hidden ones too
 * @param {unknown} root the layout
 * @param {1 | -1} delta
 * @returns {Button | undefined} undefined when no button opens a panel
 */
export function panelAfter(buttons, root, delta) {
  const panels = buttons.filter((button) => button.action.type === "panel");
  if (panels.length === 0) return undefined;
  const current = panels.findIndex((button) => button.action.type === "panel" && isPanelShown(button.action, root));
  if (current < 0) return delta > 0 ? panels[0] : panels[panels.length - 1];
  return panels[(current + delta + panels.length) % panels.length];
}
