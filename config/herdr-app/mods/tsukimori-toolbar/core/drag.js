// Dragging a toolbar button, as data. GPUI gives a mod pointer events and no drag payload, so a drag is
// kept by the view: the button stays in its slot, a copy follows the pointer, a line shows where it
// would land, and nothing changes until the release. Everything that decides is here and pure:
//
//   - a press only becomes a drag after it has lasted `delayMs` AND moved `distance` px, so a click that
//     slips is still a click;
//   - the pointer over a button, and which half of it, is a slot between two buttons;
//   - a release is a click, a drop on the ⋮, a drop in a slot, or nothing.

/**
 * @typedef {{ x: number, y: number }} Point
 * @typedef {{ x: number, y: number, width: number, height: number }} Bounds
 */

/**
 * @typedef {{ kind: "slot", slot: number } | { kind: "overflow" }} Target
 *   where a release would put the button: a gap between two toolbar buttons (0 is before the first), or the ⋮
 */

/**
 * @typedef {object} Drag
 * @property {string} id the button pressed
 * @property {string} label
 * @property {string | undefined} icon
 * @property {Point} start where the press began, window pixels
 * @property {Point} point where the pointer is now
 * @property {number} pressedAt epoch ms
 * @property {boolean} active the press has become a drag, and stays one until it ends
 * @property {Target | undefined} target
 */

/** A press that slips this far is still a click, in px. */
export const DRAG_DISTANCE = 12;
/** A press must last this long before it can drag, in ms. */
export const DRAG_DELAY_MS = 400;
/** After a drag, the click that follows the release is not a click, for this long, in ms. */
export const CLICK_GUARD_MS = 300;

/**
 * @param {{ id: string, label: string, icon: string | undefined }} button
 * @param {Point} point
 * @param {number} now epoch ms
 * @returns {Drag} a press, which is not yet a drag
 */
export function pressButton(button, point, now) {
  return {
    id: button.id,
    label: button.label,
    icon: button.icon,
    start: point,
    point,
    pressedAt: now,
    active: false,
    target: undefined,
  };
}

/**
 * @param {Drag} drag
 * @param {Point} point
 * @param {number} now
 * @param {number} delayMs
 * @param {number} [distance]
 * @returns {boolean} whether this press has lasted and moved enough to be a drag
 */
export function dragReady(drag, point, now, delayMs, distance = DRAG_DISTANCE) {
  return now - drag.pressedAt >= delayMs && Math.hypot(point.x - drag.start.x, point.y - drag.start.y) >= distance;
}

/**
 * Follows the pointer. The press turns into a drag the first time it is ready, and stays one.
 * @param {Drag} drag
 * @param {Point} point
 * @param {number} now
 * @param {number} delayMs
 * @returns {Drag}
 */
export function moveDrag(drag, point, now, delayMs) {
  return { ...drag, point, active: drag.active || dragReady(drag, point, now, delayMs) };
}

/**
 * @param {Drag} drag
 * @param {Target | undefined} target
 * @returns {Drag} aimed at `target`; a press that is not a drag yet aims at nothing
 */
export function aim(drag, target) {
  return drag.active ? { ...drag, target } : drag;
}

/**
 * The slot the pointer is at over the button at `index` of the toolbar: before it in its left half, after
 * it in its right.
 * @param {number} index the button's place among the visible buttons
 * @param {Bounds} bounds the button's rectangle, window pixels
 * @param {number} pointerX window pixels
 * @returns {number}
 */
export function slotAt(index, bounds, pointerX) {
  return pointerX - bounds.x > bounds.width / 2 ? index + 1 : index;
}

/** @typedef {{ kind: "click" } | { kind: "hide" } | { kind: "place", slot: number } | { kind: "cancel" }} Drop what a release does */

/**
 * @param {Drag} drag
 * @returns {Drop} a press that never became a drag is a click; a drag with no target is nothing
 */
export function dropOf(drag) {
  if (!drag.active) return { kind: "click" };
  if (drag.target === undefined) return { kind: "cancel" };
  return drag.target.kind === "overflow" ? { kind: "hide" } : { kind: "place", slot: drag.target.slot };
}

/**
 * Where the copy of the dragged button is drawn: a little right of the pointer, or left of it when that
 * would run off the bar.
 * @param {number} pointerX window pixels
 * @param {number} barX the bar's left edge, window pixels
 * @param {number} barWidth
 * @param {number} previewWidth
 * @returns {number} the preview's left edge, relative to the bar
 */
export function previewLeft(pointerX, barX, barWidth, previewWidth) {
  const x = pointerX - barX;
  return x + previewWidth + 12 < barWidth ? x + 12 : Math.max(0, x - previewWidth - 12);
}

/**
 * @param {string} label
 * @param {boolean} hasIcon
 * @returns {number} the width of the dragged copy: its label's, within 90 and 200
 */
export function previewWidth(label, hasIcon) {
  return Math.min(200, Math.max(90, label.length * 8 + (hasIcon ? 52 : 32)));
}
