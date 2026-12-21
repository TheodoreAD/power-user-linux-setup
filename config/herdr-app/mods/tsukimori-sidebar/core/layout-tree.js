// Finding a node in the shown layout's tree: the panel the toggle button hides and shows.

import { isRecord } from "./json.js";

/** @typedef {{ id: string, hidden: boolean }} PanelNode what the toggle reads of a layout node */

/**
 * @param {unknown} node a layout node, or the whole tree
 * @param {string} id
 * @returns {PanelNode | undefined} the node with that id, depth first
 */
export function findPanel(node, id) {
  if (!isRecord(node)) return undefined;
  if (node.id === id) return { id, hidden: node.hidden === true };
  if (!Array.isArray(node.children)) return undefined;
  for (const child of node.children) {
    const found = findPanel(child, id);
    if (found !== undefined) return found;
  }
  return undefined;
}

/**
 * @param {unknown} root the layout tree
 * @param {string} id
 * @returns {number | undefined} the node's `size.px`, when it has one
 */
export function pixelSize(root, id) {
  if (!isRecord(root)) return undefined;
  if (root.id === id) return isRecord(root.size) && typeof root.size.px === "number" ? root.size.px : undefined;
  if (!Array.isArray(root.children)) return undefined;
  for (const child of root.children) {
    const found = pixelSize(child, id);
    if (found !== undefined) return found;
  }
  return undefined;
}
