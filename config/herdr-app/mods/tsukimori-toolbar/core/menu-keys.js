// Keys in the ⋮ menu, so every button that has gone there can be reached without the mouse: the arrows
// move through the list, Enter runs the highlighted button and Escape closes the menu.

/** @typedef {{ index: number, act: "none" | "choose" | "close" }} MenuKey */

/**
 * @param {string} key a key's name as GPUI spells it: `up`, `down`, `home`, `end`, `enter`, `escape`
 * @param {number} index the highlighted row; -1 before any
 * @param {number} rows how many rows the menu has
 * @returns {MenuKey | undefined} undefined for a key the menu leaves to the window
 */
export function menuKey(key, index, rows) {
  if (key === "escape") return { index, act: "close" };
  if (rows === 0) return key === "enter" || key === "up" || key === "down" ? { index: -1, act: "none" } : undefined;
  if (key === "down") return { index: index < 0 ? 0 : (index + 1) % rows, act: "none" };
  if (key === "up") return { index: index <= 0 ? rows - 1 : index - 1, act: "none" };
  if (key === "home") return { index: 0, act: "none" };
  if (key === "end") return { index: rows - 1, act: "none" };
  if (key === "enter") return { index, act: index >= 0 && index < rows ? "choose" : "none" };
  return undefined;
}
