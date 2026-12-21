// Which buttons show on the toolbar and in what order, and how a person's changes to that are kept.
//
// The arrangement is saved in Herdr's shared state, per layout, by button id, so adding, renaming or
// removing a button in the layout never corrupts it and the layout file is never edited:
//
//   shared("tsukimori-toolbar.arrangement") = { "<layout name>": { "order": ["files", "changes"], "hidden": ["issues"] } }
//
// `order` ranks buttons (one not in it follows those that are, in the layout's own order) and `hidden`
// holds the ones dropped on the ⋮. An id nobody defines any more is ignored, and kept in the file until
// the arrangement is next written, so a button that comes back finds its place. Everything here is pure:
// each function returns new data and the caller saves it.

import { isRecord, uniqueStrings } from "./json.js";

/** @import { Button } from "./buttons.js" */

/** The shared-state key the arrangements of every layout are kept under. */
export const ARRANGEMENT_KEY = "tsukimori-toolbar.arrangement";

/** @typedef {Readonly<{ order: readonly string[], hidden: readonly string[] }>} Preferences */

/**
 * @param {unknown} value a layout's saved entry, whatever the shared state holds
 * @returns {Preferences} the entry with anything that is not a list of ids dropped
 */
export function normalisePreferences(value) {
  const entry = isRecord(value) ? value : {};
  return { order: uniqueStrings(entry.order), hidden: uniqueStrings(entry.hidden) };
}

/**
 * @param {unknown} saved the shared state under ARRANGEMENT_KEY
 * @param {string} layout
 * @returns {Preferences}
 */
export function preferencesOf(saved, layout) {
  return normalisePreferences(isRecord(saved) ? saved[layout] : undefined);
}

/**
 * @param {unknown} saved the shared state under ARRANGEMENT_KEY
 * @param {string} layout
 * @param {Preferences} preferences
 * @returns {Record<string, unknown>} a new value for the key: every other layout's entry as it was
 */
export function withPreferences(saved, layout, preferences) {
  return {
    ...(isRecord(saved) ? saved : {}),
    [layout]: { order: [...preferences.order], hidden: [...preferences.hidden] },
  };
}

/**
 * @param {readonly Button[]} buttons
 * @param {Preferences} preferences
 * @returns {Button[]} the buttons in the saved order; the unranked ones last, as the layout wrote them
 */
export function arranged(buttons, preferences) {
  const rank = new Map(preferences.order.map((id, index) => [id, index]));
  return buttons
    .map((button, index) => ({ button, index }))
    .sort((a, b) => (rank.get(a.button.id) ?? Infinity) - (rank.get(b.button.id) ?? Infinity) || a.index - b.index)
    .map(({ button }) => button);
}

/**
 * @param {Button} a
 * @param {Button} b
 * @returns {number} alphabetical by label, ignoring case, then by id; the overflow menu's order
 */
function byLabel(a, b) {
  const left = a.label.toLowerCase();
  const right = b.label.toLowerCase();
  if (left !== right) return left < right ? -1 : 1;
  return a.id < b.id ? -1 : a.id > b.id ? 1 : 0;
}

/**
 * Splits the buttons into what the toolbar shows and what the ⋮ holds. The overflow is everything the
 * toolbar does not show, whether the person hid it or there is no room for it, so no button is ever
 * out of reach.
 * @param {readonly Button[]} buttons
 * @param {Preferences} preferences
 * @param {number} capacity how many the toolbar has room for
 * @returns {{ visible: Button[], overflow: Button[] }}
 */
export function partition(buttons, preferences, capacity) {
  const wanted = arranged(buttons, preferences).filter((button) => !preferences.hidden.includes(button.id));
  const visible = wanted.slice(0, Math.max(0, Math.floor(capacity)));
  const shown = new Set(visible.map((button) => button.id));
  return { visible, overflow: buttons.filter((button) => !shown.has(button.id)).sort(byLabel) };
}

/**
 * @param {Preferences} preferences
 * @param {string} id
 * @returns {Preferences} with the button dropped on the ⋮
 */
export function hide(preferences, id) {
  return { order: preferences.order, hidden: [...new Set([...preferences.hidden, id])] };
}

/**
 * Moves a button to a slot among the buttons now on show, and shows it. `slot` counts gaps: 0 is before
 * the first visible button, `visibleIds.length` after the last. A slot beside the button itself changes
 * nothing. `order` is written for every defined button, so the new order is a whole one.
 * @param {readonly Button[]} buttons every button the layout defines, shown or not
 * @param {Preferences} preferences
 * @param {string} id the button that moves
 * @param {readonly string[]} visibleIds the ids on the toolbar now, in order
 * @param {number} slot
 * @returns {Preferences}
 */
export function place(buttons, preferences, id, visibleIds, slot) {
  const others = visibleIds.filter((other) => other !== id);
  const from = visibleIds.indexOf(id);
  const into = Math.max(0, Math.min(others.length, slot - (from >= 0 && from < slot ? 1 : 0)));
  const order = arranged(buttons, preferences)
    .map((button) => button.id)
    .filter((other) => other !== id);
  const before = others[into];
  const at = before === undefined ? -1 : order.indexOf(before);
  if (at >= 0) order.splice(at, 0, id);
  else {
    const last = others[others.length - 1];
    const after = last === undefined ? -1 : order.indexOf(last);
    order.splice(after + 1, 0, id);
  }
  return { order, hidden: preferences.hidden.filter((other) => other !== id) };
}

/**
 * The pin on a button in the ⋮ menu: the button goes to the front and is shown. The front is the one
 * place that works whether it was hidden or only squeezed out for want of room, since the toolbar is
 * cut from its end.
 * @param {readonly Button[]} buttons
 * @param {Preferences} preferences
 * @param {string} id
 * @returns {Preferences}
 */
export function pin(buttons, preferences, id) {
  return place(buttons, preferences, id, [], 0);
}
