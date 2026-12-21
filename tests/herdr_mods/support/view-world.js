// What a test of a mod's views needs, written once for every mod that has views: the mod loaded under
// Node with stand-ins for Herdr's three modules, a stand-in for the context every Herdr callback gets,
// and a few readers of the tree an element built. A mod's own `support/view-world.js` says which mod,
// which global its stand-in for `herdr` reads the fake world from, and what `inv herdr.install-mods`
// adds to the mod's folder.
//
// The mod is copied into a temporary folder whose node_modules holds the stand-ins, so that
// `import ... from "gpui-kit"` resolves to them and the mod's own files are the ones on disk,
// unchanged. `gpui-kit` is the one stand-in every mod shares (support/stubs/); `gpui-base` and `herdr`
// answer for one mod each and live in that mod's own `support/stubs/`. Each load is a fresh copy, so
// no module state is shared between two tests.

import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const KIT = new URL("./stubs/gpui-kit/index.js", import.meta.url);
const MODS = new URL("../../../config/herdr-app/mods/", import.meta.url);

/** @typedef {import("./stubs/gpui-kit/index.js").Node} Node */

/**
 * @typedef {object} Cx the context Herdr hands a callback, as far as the mods use it
 * @property {() => void} notify
 * @property {() => void} stop_propagation
 * @property {(body: (cx: Cx) => unknown) => void} spawn
 * @property {{ every: (ms: number, body: (cx: Cx) => void) => void, after: (ms: number, body: (cx: Cx) => void) => void }} timer
 * @property {() => { focus: () => void }} focus_handle
 */

/**
 * @typedef {object} ModView the default export of main.js
 * @property {(props: undefined, cx: Cx) => void} init
 * @property {(cx: Cx) => { node: Node }} render
 */

/**
 * @typedef {object} ViewMod what differs between the mods
 * @property {string} name the folder under `config/herdr-app/mods/`
 * @property {string} global the global the stand-in for `herdr` reads the fake world from
 * @property {URL} stubs the mod's own `gpui-base` and `herdr` stand-ins
 * @property {{ from: URL, to: string }[]} [also] files copied into the mod's folder, as the installer does
 */

/**
 * @template {{ host: { recall: (key: string) => string | null, keep: (key: string, value: string) => void }, world: { now: number }, warnings: string[] }} Fake
 * @param {ViewMod} mod
 * @returns {(t: import("node:test").TestContext, fake: Fake) => Promise<new () => ModView>} a loader for the
 *   mod's main.js, to call after the fake world exists
 */
export function viewLoader(mod) {
  return async (t, fake) => {
    const root = mkdtempSync(join(tmpdir(), `${mod.name}-`));
    t.after(() => rmSync(root, { recursive: true, force: true }));
    writeFileSync(join(root, "package.json"), '{ "type": "module" }');
    const copy = join(root, "mods", mod.name);
    cpSync(new URL(`${mod.name}/`, MODS), copy, { recursive: true });
    for (const extra of mod.also ?? []) cpSync(extra.from, join(copy, extra.to));
    for (const name of ["gpui-kit", "gpui-base", "herdr"]) {
      const folder = join(root, "node_modules", name);
      mkdirSync(folder, { recursive: true });
      cpSync(name === "gpui-kit" ? KIT : new URL(`${name}/index.js`, mod.stubs), join(folder, "index.js"));
      writeFileSync(join(folder, "package.json"), JSON.stringify({ name, type: "module", main: "index.js" }));
    }
    /** @type {Record<string, unknown>} */ (globalThis)[mod.global] = fake;
    /** @type {Record<string, unknown>} */ (globalThis).localStorage = {
      getItem: (/** @type {string} */ key) => fake.host.recall(key),
      setItem: (/** @type {string} */ key, /** @type {string} */ value) => fake.host.keep(key, value),
    };
    // host.js reads the clock and logs through the globals, so the fake world answers for both.
    t.mock.method(Date, "now", () => fake.world.now);
    t.mock.method(console, "warn", (/** @type {string} */ line) => {
      fake.warnings.push(line.replace(new RegExp(`^${mod.name}: `, "u"), ""));
    });
    t.after(() => {
      delete (/** @type {Record<string, unknown>} */ (globalThis)[mod.global]);
      delete (/** @type {Record<string, unknown>} */ (globalThis).localStorage);
    });
    const loaded = /** @type {{ default: new () => ModView }} */ (
      await import(pathToFileURL(join(copy, "main.js")).href)
    );
    return loaded.default;
  };
}

/**
 * A context that records what a callback asked of it. `spawn` runs the body at once and keeps its
 * promise, so a test can wait for what a task did.
 */
export function createCx() {
  let notified = 0;
  /** @type {Promise<unknown>[]} */
  const tasks = [];
  /** @type {{ ms: number, body: (cx: Cx) => void }[]} */
  const timers = [];
  /** @type {Cx} */
  const cx = {
    notify: () => {
      notified += 1;
    },
    stop_propagation: () => {},
    spawn: (body) => {
      tasks.push(Promise.resolve(body(cx)));
    },
    timer: {
      every: (ms, body) => {
        timers.push({ ms, body });
      },
      after: () => {},
    },
    focus_handle: () => ({ focus: () => {} }),
  };
  return {
    cx,
    timers,
    notified: () => notified,
    /** Lets what the spawned bodies are waiting on run. */
    settle: () => new Promise((resolve) => setImmediate(resolve)),
    tasks,
  };
}

/**
 * @param {Node | string | number | boolean | undefined} node
 * @param {string} id
 * @returns {Node | undefined} the first element under `node` with that id
 */
export function byId(node, id) {
  if (typeof node !== "object") return undefined;
  if (node.id === id) return node;
  for (const kid of node.kids) {
    const found = byId(kid, id);
    if (found !== undefined) return found;
  }
  return undefined;
}

/**
 * @param {Node | string | number | boolean} node
 * @returns {string[]} the ids of every element under `node`, in drawing order
 */
export function idsOf(node) {
  if (typeof node !== "object") return [];
  return [...(node.id === null ? [] : [node.id]), ...node.kids.flatMap(idsOf)];
}

/**
 * @param {Node | string | number | boolean} node
 * @returns {string} the text under `node`, in drawing order, joined by spaces
 */
export function textOf(node) {
  if (typeof node !== "object") return String(node);
  return node.kids.map(textOf).join(" ").trim();
}

/**
 * @param {Node | undefined} node
 * @param {string} name a method that was called on it
 * @returns {unknown[]} the last arguments it got, or an empty list
 */
export function called(node, name) {
  return node?.calls.get(name) ?? [];
}

/**
 * Calls a handler the mod registered, as the window would.
 * @param {Node | undefined} node
 * @param {string} handler `on_click`, `on_mouse_down:left`, ...
 * @param {unknown[]} args
 */
export function fire(node, handler, ...args) {
  const run = node?.handlers.get(handler);
  if (run === undefined) throw new Error(`no ${handler} on ${node?.id ?? "nothing"}`);
  return /** @type {(...a: unknown[]) => unknown} */ (run)(...args);
}