// The look, as tokens and a few small components: Herdr's own conventions, with only what this mod uses.
// Components return ordinary elements, so a caller can chain on them. The sizes are plain px: Herdr
// scales a mod's sizes by the zoom itself.

import { h_flex } from "gpui-base";
import { div, svg } from "gpui-kit";
import { creature } from "./creature.js";

/** @import { Element } from "gpui-kit" */
/** @import { Theme } from "../flows/host-type.js" */

export const TEXT = { body: 12.5, label: 11.5, caption: 10.5 };
/** The height of every row of a list, so the tree lines of a column of rows meet. */
export const ROW_HEIGHT = 26;
/** The width of one column of tree line. */
export const RAIL_WIDTH = 14;
/** The widest a name may be before it is cut short, in px. */
export const NAME_WIDTH = 190;

/**
 * @param {string} name a file under this mod's icons/, without `.svg`
 * @param {number} [size]
 * @returns {Element}
 */
export function icon(name, size = 14) {
  return svg(`mods/tsukimori-sidebar/icons/${name}.svg`).size(size).flex_none();
}

/**
 * @typedef {object} IconButtonInput
 * @property {string} id
 * @property {string} icon an icon's name
 * @property {string} label its tooltip and accessibility label
 * @property {Theme} theme
 * @property {(cx: import("gpui-kit").Context) => void} onClick
 * @property {boolean} [muted] drawn dimmer, for a state that is off
 * @property {number} [size] the icon's size
 */

/**
 * A square icon that does something on a click. A press on it starts no drag of the row it sits on.
 * @param {IconButtonInput} input
 * @returns {Element}
 */
export function iconButton({ id, icon: name, label, theme, onClick, muted = false, size = 14 }) {
  return div()
    .id(id)
    .size(ROW_HEIGHT - 4)
    .flex_none()
    .flex()
    .items_center()
    .justify_center()
    .rounded(6)
    .cursor_pointer()
    .text_color(muted ? theme.dim : theme.muted)
    .tooltip(label)
    .accessibility_label(label)
    .hover((s) => s.bg(theme.hover).text_color(theme.foreground))
    .on_mouse_down("left", (_event, cx) => cx.stop_propagation())
    .on_click((_event, cx) => {
      cx.stop_propagation();
      onClick(cx);
    })
    .child(icon(name, size));
}

/**
 * @param {number} count
 * @param {Theme} theme
 * @returns {Element} the small count a heading carries
 */
export function badge(count, theme) {
  return div()
    .px(5)
    .h(15)
    .rounded(8)
    .flex()
    .items_center()
    .bg(theme.hover)
    .text_size(TEXT.caption)
    .text_color(theme.muted)
    .child(String(count));
}

/**
 * One column of a tree: a vertical line, with a branch to the right where the row hangs from it.
 * @param {"├" | "└" | "│" | ""} kind
 * @param {Theme} theme
 * @returns {Element}
 */
export function rail(kind, theme) {
  const middle = RAIL_WIDTH / 2;
  return div()
    .relative()
    .w(RAIL_WIDTH)
    .h(ROW_HEIGHT)
    .flex_none()
    .when(kind !== "", (el) =>
      el.child(
        div()
          .absolute()
          .left(middle)
          .top(0)
          .w(1)
          .h(kind === "└" ? ROW_HEIGHT / 2 : ROW_HEIGHT)
          .bg(theme.border),
      ),
    )
    .when(kind === "├" || kind === "└", (el) =>
      el.child(
        div()
          .absolute()
          .left(middle)
          .top(ROW_HEIGHT / 2)
          .w(middle - 1)
          .h(1)
          .bg(theme.border),
      ),
    );
}

/**
 * @param {readonly ("├" | "└" | "│" | "")[]} lines
 * @param {Element} row
 * @param {Theme} theme
 * @returns {Element} the row with its tree lines in front
 */
export function nested(lines, row, theme) {
  return h_flex()
    .children(lines.map((kind) => rail(kind, theme)))
    .child(row.flex_1().min_w(0));
}

/**
 * The spirit of an agent in a state: its colour and its pose say what the state is. A state with no
 * spirit leaves an empty mark, so rows still line up.
 * @param {string} who the agent's address, which keeps its spirit the same everywhere
 * @param {string | null} status
 * @returns {Element}
 */
export function statusMark(who, status) {
  return (status === null ? null : creature(who, status)) ?? div().size(7).mx(3).flex_none();
}

/**
 * @param {string} text
 * @param {Theme} theme
 * @returns {Element} a heading above a group of rows
 */
export function groupLabel(text, theme) {
  return div().text_size(TEXT.caption).font_medium().text_color(theme.dim).child(text);
}

/**
 * A name on the faint wash of its space's colour, cut short when it is long.
 * @param {string} name
 * @param {`#${string}` | null} wash
 * @param {`#${string}`} colour
 * @returns {Element}
 */
export function nameChip(name, wash, colour) {
  return div()
    .px(7)
    .py(1)
    .rounded(5)
    .max_w(NAME_WIDTH)
    .min_w(0)
    .truncate()
    .text_color(colour)
    .when(wash !== null, (el) => (wash === null ? el : el.bg(wash)))
    .child(name);
}
