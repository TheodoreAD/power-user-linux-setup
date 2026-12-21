// The window's own buttons, for a layout that has no title bar (`"titlebar": "none"`). Herdr says whether
// the layout has to draw them (`window().buttons`): Windows and Linux do, macOS keeps its traffic lights
// and only needs room left for them.

import { isRecord } from "./json.js";
import { findNode } from "./layout-tree.js";

/**
 * @typedef {object} WindowInfo what `window()` says, less what a toolbar does not read
 * @property {"linux" | "macos" | "windows"} platform
 * @property {"system" | "none"} titlebar
 * @property {boolean} buttons whether the layout must draw the window's buttons
 * @property {boolean} maximized
 * @property {boolean} fullscreen
 */

/**
 * @typedef {object} Control
 * @property {"minimize" | "maximize" | "close"} id
 * @property {"minimize" | "maximize" | "restore" | "close"} icon a bundled icon
 * @property {string} label
 * @property {string} command the app command it runs
 */

/**
 * @param {WindowInfo | null} win null when there is no window (a check)
 * @returns {Control[]} the buttons to draw, left to right; none when the system draws them
 */
export function windowControls(win) {
  if (win === null || !win.buttons) return [];
  return [
    { id: "minimize", icon: "minimize", label: "Minimize", command: "window.minimize" },
    {
      id: "maximize",
      icon: win.maximized ? "restore" : "maximize",
      label: win.maximized ? "Restore" : "Maximize",
      command: "window.maximize",
    },
    { id: "close", icon: "close", label: "Close window", command: "window.close" },
  ];
}

/** The room macOS' traffic lights take right of their own offset, in px at zoom 1. */
const LIGHTS_WIDTH = 64;
/** The bar's own left padding. */
export const DEFAULT_INSET = 10;

/**
 * The left padding the bar needs: more than usual only on macOS with no title bar, when the sidebar does
 * not already clear the traffic lights, which sit over the window's top left.
 * @param {WindowInfo | null} win
 * @param {unknown} root the layout, whose `traffic_lights` is `[x, y]` and whose `sidebar` node may be hidden
 * @param {number} zoom
 * @returns {number} px
 */
export function leftInset(win, root, zoom) {
  if (win === null || win.platform !== "macos" || win.titlebar !== "none" || win.fullscreen) return DEFAULT_INSET;
  const lights = isRecord(root) ? root.traffic_lights : undefined;
  if (!Array.isArray(lights) || typeof lights[0] !== "number") return DEFAULT_INSET;
  const sidebar = findNode(root, "sidebar");
  const sidebarWidth = sidebar === undefined || sidebar.hidden === true ? 0 : sidebarPx(sidebar);
  return Math.max(DEFAULT_INSET, (lights[0] + LIGHTS_WIDTH) / (zoom || 1) - sidebarWidth);
}

/**
 * @param {import("./layout-tree.js").LayoutNode} sidebar
 * @returns {number} its width in px at zoom 1, when the layout gives one
 */
function sidebarPx(sidebar) {
  const size = /** @type {Record<string, unknown>} */ (sidebar).size;
  const px = isRecord(size) ? size.px : undefined;
  return typeof px === "number" ? px : 0;
}
