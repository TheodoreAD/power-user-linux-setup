// The pure functions of the toolbar's core, under the names the case tables call them by. A case's
// arguments are plain JSON, so a function that takes or returns a Map, a class or a long record gets a
// small adapter here that returns what is worth comparing (the ids of the buttons, not the buttons).
//
// Nothing in this file imports from Node: the QuickJS runner loads it too.

import { arranged, hide, normalisePreferences, partition, pin, place, preferencesOf, withPreferences } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/arrangement.js";
import { iconPath, parseButtons, shownButtons } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/buttons.js";
import { panelAfter, parseCommand } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/commands.js";
import { aim, dragReady, dropOf, moveDrag, pressButton, previewLeft, previewWidth, slotAt } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/drag.js";
import { ActionError, ConfigurationError } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/errors.js";
import { uniqueStrings } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/json.js";
import { childIds, findNode, isPanelShown, planPanel } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/layout-tree.js";
import { menuKey } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/menu-keys.js";
import { buttonWidth, fitCount, menuAnchor, menuHeight, toolbarSpace } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/overflow.js";
import { newMemory, parsePanels, parseRememberPanels, placeKeyOf, spaceKeyOf, stepMemory } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/panel-memory.js";
import { loadSettings, parseDuration } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/settings.js";
import { leftInset, windowControls } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/window-controls.js";

/** @import { FunctionTable } from "../golden-runner.js" */
/** @import { Button } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/buttons.js" */
/** @import { Preferences } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/arrangement.js" */
/** @import { Sight, MemoryState } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/panel-memory.js" */
/** @import { Step } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/layout-tree.js" */

/**
 * @param {readonly Button[]} buttons
 * @returns {string[]}
 */
const ids = (buttons) => buttons.map((button) => button.id);

/**
 * @param {readonly Step[]} steps
 * @returns {string[]} each step as `name {args}`
 */
const describeSteps = (steps) => steps.map((step) => `${step.name} ${JSON.stringify(step.args)}`);

/**
 * @param {Button[]} buttons
 * @param {Preferences} prefs
 * @param {number} capacity
 */
function partitionIds(buttons, prefs, capacity) {
  const { visible, overflow } = partition(buttons, prefs, capacity);
  return { visible: ids(visible), overflow: ids(overflow) };
}

/**
 * Presses a button, moves the pointer through `moves`, and says what a release would do.
 * @param {{ id: string, label: string }} button
 * @param {{ point: { x: number, y: number }, now: number }} press
 * @param {readonly { point: { x: number, y: number }, now: number, target?: import("../../../config/herdr-app/mods/tsukimori-toolbar/core/drag.js").Target | null }[]} moves
 *   a target of null aims at nothing
 * @param {number} delayMs
 */
function dragRun(button, press, moves, delayMs) {
  let drag = pressButton({ id: button.id, label: button.label, icon: undefined }, press.point, press.now);
  for (const move of moves) {
    drag = moveDrag(drag, move.point, move.now, delayMs);
    if (move.target !== undefined) drag = aim(drag, move.target === null ? undefined : move.target);
  }
  return { active: drag.active, drop: dropOf(drag) };
}

/**
 * @param {unknown} raw
 * @returns {{ dragDelayMs: number, menuWidth: number } | { issues: readonly string[] }}
 */
function settingsOrIssues(raw) {
  try {
    const { dragDelayMs, menuWidth } = loadSettings(raw);
    return { dragDelayMs, menuWidth };
  } catch (error) {
    if (error instanceof ConfigurationError) return { issues: error.issues };
    throw error;
  }
}

/**
 * Looks at the layout once per entry of `looks`, as the mod's timer does.
 * @param {Record<string, string | null>} panels what was remembered before
 * @param {readonly { now: number, sight: Sight }[]} looks
 */
function memoryRun(panels, looks) {
  /** @type {MemoryState} */
  let state = { ...newMemory(), panels };
  /** @type {{ steps: string[], changed: boolean }[]} */
  const ticks = [];
  for (const look of looks) {
    const outcome = stepMemory(state, look.sight, look.now);
    state = outcome.state;
    ticks.push({ steps: describeSteps(outcome.steps), changed: outcome.changed });
  }
  return { ticks, panels: state.panels };
}

/** @type {FunctionTable} */
export const coreFunctions = {
  uniqueStrings,

  // layout-tree.js
  findNodeId: (/** @type {unknown} */ root, /** @type {string} */ id) => findNode(root, id)?.id ?? null,
  childIds: (/** @type {unknown} */ root, /** @type {string} */ id) => childIds(findNode(root, id)),
  isPanelShown,
  planPanel: (
    /** @type {import("../../../config/herdr-app/mods/tsukimori-toolbar/core/layout-tree.js").PanelAction} */ action,
    /** @type {unknown} */ root,
    /** @type {"toggle" | "show"} */ mode,
  ) => {
    try {
      return describeSteps(planPanel(action, root, mode));
    } catch (error) {
      if (error instanceof ActionError) return { error: error.message };
      throw error;
    }
  },

  // buttons.js
  parseButtons,
  shownButtonIds: (/** @type {Button[]} */ buttons, /** @type {unknown} */ root) => ids(shownButtons(buttons, root)),
  iconPath,

  // arrangement.js
  normalisePreferences,
  preferencesOf,
  withPreferences,
  arrangedIds: (/** @type {Button[]} */ buttons, /** @type {Preferences} */ prefs) => ids(arranged(buttons, prefs)),
  partitionIds,
  hide,
  place,
  pin,

  // overflow.js
  buttonWidth,
  fitCount,
  toolbarSpace,
  menuHeight,
  // JSON has no undefined, so a null stands for "not known".
  menuAnchor: (
    /** @type {import("../../../config/herdr-app/mods/tsukimori-toolbar/core/overflow.js").Bounds | null} */ more,
    /** @type {import("../../../config/herdr-app/mods/tsukimori-toolbar/core/overflow.js").Bounds | null} */ bar,
    /** @type {number} */ menuWidth,
  ) => menuAnchor(more ?? undefined, bar ?? undefined, menuWidth),

  // drag.js
  dragReady: (
    /** @type {{ start: { x: number, y: number }, pressedAt: number }} */ drag,
    /** @type {{ x: number, y: number }} */ point,
    /** @type {number} */ now,
    /** @type {number} */ delayMs,
  ) => dragReady({ ...pressButton({ id: "x", label: "x", icon: undefined }, drag.start, drag.pressedAt) }, point, now, delayMs),
  dragRun,
  slotAt,
  previewLeft,
  previewWidth,

  // settings.js
  parseDuration,
  loadSettings: settingsOrIssues,

  // panel-memory.js
  parsePanels,
  parseRememberPanels,
  spaceKeyOf,
  placeKeyOf,
  memoryRun,

  // commands.js and menu-keys.js and window-controls.js
  parseCommand,
  panelAfterId: (/** @type {Button[]} */ buttons, /** @type {unknown} */ root, /** @type {1 | -1} */ delta) =>
    panelAfter(buttons, root, delta)?.id ?? null,
  menuKey,
  windowControls,
  leftInset,
};
