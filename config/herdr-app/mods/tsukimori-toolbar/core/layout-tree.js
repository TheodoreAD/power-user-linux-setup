// Reading the layout tree Herdr hands a mod (`layout()`), and planning what a panel button does to it.
// Nothing here runs a command: a plan is a list of steps the caller runs, so the plan is testable
// without a window.

import { ActionError } from "./errors.js";
import { isRecord } from "./json.js";

/**
 * @typedef {object} LayoutNode
 * @property {string} id
 * @property {boolean} [hidden] set while the node is hidden (`layout.hide`)
 * @property {string} [active] a stack's selected child
 * @property {unknown[]} [children]
 */

/**
 * @typedef {object} PanelAction
 * @property {"panel"} type
 * @property {string} container the node that is shown or hidden (`layout.show`, `layout.hide`)
 * @property {string} stack the stack inside it that holds the panels
 * @property {string} target the stack's child this action selects
 */

/**
 * @typedef {object} Step
 * @property {string} name an app command
 * @property {Record<string, unknown>} args
 */

/**
 * @param {unknown} root the layout, or one node of it
 * @param {string} id
 * @returns {LayoutNode | undefined} the first node with that id, depth first
 */
export function findNode(root, id) {
  if (!isRecord(root)) return undefined;
  if (root.id === id) return /** @type {LayoutNode} */ (root);
  if (Array.isArray(root.children)) {
    for (const child of root.children) {
      const found = findNode(child, id);
      if (found !== undefined) return found;
    }
  }
  return undefined;
}

/**
 * @param {LayoutNode | undefined} node
 * @returns {string[]} the ids of a node's children
 */
export function childIds(node) {
  /** @type {string[]} */
  const ids = [];
  for (const child of node?.children ?? []) {
    if (isRecord(child) && typeof child.id === "string") ids.push(child.id);
  }
  return ids;
}

/**
 * Whether a panel action's panel is the one on show: its container is not hidden and its stack has it
 * selected.
 * @param {PanelAction} action
 * @param {unknown} root
 * @returns {boolean}
 */
export function isPanelShown(action, root) {
  const container = findNode(root, action.container);
  const stack = findNode(root, action.stack);
  return container !== undefined && container.hidden !== true && stack?.active === action.target;
}

/**
 * What a panel button does: hide its panel when that is the one on show, else select it and show the
 * container. `mode` "show" never hides, which is what stepping to the next panel wants.
 * @param {PanelAction} action
 * @param {unknown} root
 * @param {"toggle" | "show"} mode
 * @returns {Step[]}
 * @throws {ActionError} when the container, the stack or the target is not in the layout
 */
export function planPanel(action, root, mode) {
  const container = findNode(root, action.container);
  const stack = findNode(root, action.stack);
  if (container === undefined || stack === undefined || !childIds(stack).includes(action.target)) {
    throw new ActionError(`the layout has no "${action.target}" in "${action.stack}" inside "${action.container}"`);
  }
  if (mode === "toggle" && isPanelShown(action, root)) return [{ name: "layout.hide", args: { id: action.container } }];
  return [
    { name: "layout.select", args: { stack: action.stack, child: action.target } },
    { name: "layout.show", args: { id: action.container } },
  ];
}
