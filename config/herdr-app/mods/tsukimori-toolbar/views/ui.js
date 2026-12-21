// The look, as tokens and two small components: Herdr's own conventions, with only what this mod uses.
// Components return ordinary elements, so a caller can chain on them. The sizes are plain px: Herdr
// scales a mod's sizes by the zoom itself. They are the ones core/overflow.js estimates widths from.

import { div, svg } from "gpui-kit";
import { iconPath } from "../core/buttons.js";

/** @import { Element } from "gpui-kit" */
/** @import { Theme } from "../flows/host-type.js" */
/** @import { Bounds } from "../core/drag.js" */

export const TEXT = { button: 12, menu: 12.8 };
/** The height of a toolbar button, and of the square controls beside it. */
export const BUTTON_HEIGHT = 26;
/** The height of a row of the ⋮ menu. */
export const ROW_HEIGHT = 32;
/** The gap between neighbours on the bar. */
export const GAP = 6;

/**
 * @param {string} name a bundled icon's name, or an svg path under the app's folder
 * @param {number} [size]
 * @returns {Element}
 */
export function icon(name, size = 14) {
  return svg(iconPath(name)).size(size).flex_none();
}

/**
 * @typedef {object} SquareButton
 * @property {string} id
 * @property {Element} content
 * @property {string} label its tooltip and its accessibility label
 * @property {Theme} theme
 * @property {(cx: import("gpui-kit").Context) => void} onClick
 * @property {number} [size]
 */

/**
 * A square control: the +, the ⋮, a window button, a pin. A press on it does not start a window drag.
 * @param {SquareButton} input
 * @returns {Element}
 */
export function squareButton({ id, content, label, theme, onClick, size = BUTTON_HEIGHT }) {
  return div()
    .id(id)
    .size(size)
    .flex_none()
    .flex()
    .items_center()
    .justify_center()
    .rounded(6)
    .cursor_pointer()
    .text_color(theme.dim)
    .tooltip(label)
    .accessibility_label(label)
    .hover((s) => s.bg(theme.hover).text_color(theme.foreground))
    .on_mouse_down("left", (_event, cx) => cx.stop_propagation())
    .on_click((_event, cx) => {
      cx.stop_propagation();
      onClick(cx);
    })
    .child(content);
}

/**
 * Where a dragged button would land: a line in the gap beside a button, clear of both neighbours.
 * @param {Theme} theme
 * @param {"before" | "after"} side the side of the button the line stands on
 * @returns {Element}
 */
export function dropLine(theme, side) {
  return div()
    .id(`drop-line-${side}`)
    .absolute()
    .top(2)
    .bottom(2)
    .w(2)
    .rounded(1)
    .bg(theme.accent)
    .when(side === "after", (el) => el.right(-4))
    .when(side === "before", (el) => el.left(-4));
}

/**
 * What an event reports of an element's rectangle, in window pixels. Herdr's type for it (ElementBounds)
 * extends a Point that does not resolve under this repo's check, so it reads as `{ width, height }`
 * though the app sends `x` and `y` as well, which this reads.
 * @param {{ width: number, height: number } | undefined} bounds
 * @returns {Bounds | undefined}
 */
export function boundsOf(bounds) {
  return /** @type {Bounds | undefined} */ (/** @type {unknown} */ (bounds));
}
