// A stand-in for Herdr's `gpui-kit` module, written into a copy of the mod's node_modules by
// support/load-mod.js. An element records what was called on it; nothing is drawn. The mod's own code
// then runs under Node, and a test reads the tree it built: ids, text, the styles that were set and the
// handlers that were registered, which a test calls the way the window would.
//
// It is not checked against the real declarations here: tsconfig.tests.json cannot load Herdr's own
// types next to Node's. The view files are checked against them by the other passes (`inv quality.js-check`),
// which is what keeps a method name here from being the only thing that vouches for it.

/**
 * @typedef {object} Node what one element recorded
 * @property {string} tag
 * @property {string | null} id
 * @property {(Node | string | number | boolean)[]} kids
 * @property {Map<string, unknown[]>} calls every other method called on it, by name, with the last arguments
 * @property {Map<string, (...args: never[]) => unknown>} handlers `on_*` handlers; a mouse handler's key is
 *   `on_mouse_down:left`
 * @property {string | null} tooltip
 */

/**
 * @param {string} tag
 * @returns {Record<string, (...args: never[]) => unknown> & { node: Node }}
 */
export function element(tag) {
  /** @type {Node} */
  const node = { tag, id: null, kids: [], calls: new Map(), handlers: new Map(), tooltip: null };
  /** @type {any} */
  const self = new Proxy(node, {
    get(_target, name) {
      if (name === "node") return node;
      if (typeof name !== "string" || name === "then") return undefined;
      return (/** @type {unknown[]} */ ...args) => {
        if (name === "child") node.kids.push(unwrap(args[0]));
        else if (name === "children") for (const kid of /** @type {Iterable<unknown>} */ (args[0])) node.kids.push(unwrap(kid));
        else if (name === "when") {
          if (args[0]) /** @type {(el: unknown) => unknown} */ (args[1])(self);
        } else if (name === "id") node.id = /** @type {string} */ (args[0]);
        else if (name === "tooltip") node.tooltip = /** @type {string} */ (args[0]);
        else if (name === "hover") /** @type {(el: unknown) => unknown} */ (args[0])(element("hover"));
        else if (name.startsWith("on_")) {
          const key = typeof args[0] === "string" ? `${name}:${args[0]}` : name;
          node.handlers.set(key, /** @type {(...a: never[]) => unknown} */ (args[args.length - 1]));
        } else node.calls.set(name, args);
        return self;
      };
    },
  });
  return self;
}

/**
 * @param {unknown} value
 * @returns {Node | string | number | boolean}
 */
function unwrap(value) {
  if (typeof value === "object" && value !== null) {
    // An element is a Proxy that answers `node` with its record; a record already is one.
    return /** @type {{ node?: Node }} */ (value).node ?? /** @type {Node} */ (value);
  }
  return /** @type {string | number | boolean} */ (value);
}

export const div = () => element("div");
export const svg = (/** @type {string} */ path) => {
  const el = element("svg");
  el.node.calls.set("path", [path]);
  return el;
};
export const image = (/** @type {string} */ path) => {
  const el = element("image");
  el.node.calls.set("path", [path]);
  return el;
};
export class View {}
