// Keeping the arrangement: reading it from Herdr's shared state for the shown layout, and writing what a
// drop, a hide or a pin changes. Every write replaces only the shown layout's entry.

import { ARRANGEMENT_KEY, hide, pin, place, preferencesOf, withPreferences } from "../core/arrangement.js";

/** @import { Button } from "../core/buttons.js" */
/** @import { Preferences } from "../core/arrangement.js" */
/** @import { Host } from "./host-type.js" */

/**
 * @param {Host} host
 * @returns {Preferences} the shown layout's arrangement
 */
export function currentPreferences(host) {
  return preferencesOf(host.shared(ARRANGEMENT_KEY), host.layoutName());
}

/**
 * @param {Host} host
 * @param {Preferences} preferences
 */
function save(host, preferences) {
  host.setShared(ARRANGEMENT_KEY, withPreferences(host.shared(ARRANGEMENT_KEY), host.layoutName(), preferences));
}

/**
 * A button dropped on the ⋮.
 * @param {Host} host
 * @param {string} id
 */
export function hideButton(host, id) {
  save(host, hide(currentPreferences(host), id));
}

/**
 * A button dropped between two others.
 * @param {Host} host
 * @param {readonly Button[]} buttons every button the layout defines
 * @param {string} id
 * @param {readonly string[]} visibleIds the ids on the toolbar when it was dropped, in order
 * @param {number} slot
 */
export function placeButton(host, buttons, id, visibleIds, slot) {
  save(host, place(buttons, currentPreferences(host), id, visibleIds, slot));
}

/**
 * The pin on a button in the ⋮ menu.
 * @param {Host} host
 * @param {readonly Button[]} buttons every button the layout defines
 * @param {string} id
 */
export function pinButton(host, buttons, id) {
  save(host, pin(buttons, currentPreferences(host), id));
}
