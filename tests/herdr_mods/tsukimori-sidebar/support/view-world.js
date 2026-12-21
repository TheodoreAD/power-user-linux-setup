// What a test of the views needs: the mod loaded under Node with stand-ins for Herdr's three modules, the
// fake world behind them, a stand-in for the context every Herdr callback gets, and a few readers of the
// tree an element built.
//
// The mod is copied into a temporary folder whose node_modules holds the stand-ins (support/stubs/), so
// that `import ... from "gpui-kit"` resolves to them and the mod's own files are the ones on disk,
// unchanged. Each load is a fresh copy, so no module state is shared between two tests.

import { cpSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { pathToFileURL } from "node:url";
import { createFakeHost } from "./fake-host.js";

const MOD = new URL("../../../../config/herdr-app/mods/tsukimori-sidebar/", import.meta.url);
const STUBS = new URL("./stubs/", import.meta.url);
const CREATURE = new URL("../../../../config/herdr-app/shared/creature.js", import.meta.url);

/** @typedef {import("./stubs/gpui-kit/index.js").Node} Node */

/**
 * @typedef {object} Cx the context Herdr hands a callback, as far as the mod uses it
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
 * Loads the mod's main.js. Call it after the fake world exists: the stand-in for `herdr` answers from it.
 * @param {import("node:test").TestContext} t removes the copy when the test ends
 * @param {ReturnType<typeof createFakeHost>} fake
 * @returns {Promise<new () => ModView>}
 */
export async function loadMod(t, fake) {
  const root = mkdtempSync(join(tmpdir(), "tsukimori-sidebar-"));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  writeFileSync(join(root, "package.json"), '{ "type": "module" }');
  cpSync(MOD, join(root, "mods", "tsukimori-sidebar"), { recursive: true });
  // What `inv herdr.install-mods` does when it deploys the mod: the shared spirit goes in beside the views.
  cpSync(CREATURE, join(root, "mods", "tsukimori-sidebar", "views", "creature.js"));
  for (const name of ["gpui-kit", "gpui-base", "herdr"]) {
    const folder = join(root, "node_modules", name);
    mkdirSync(folder, { recursive: true });
    cpSync(new URL(`${name}/index.js`, STUBS), join(folder, "index.js"));
    writeFileSync(join(folder, "package.json"), JSON.stringify({ name, type: "module", main: "index.js" }));
  }
  /** @type {Record<string, unknown>} */ (globalThis).__sidebar = fake;
  /** @type {Record<string, unknown>} */ (globalThis).localStorage = {
    getItem: (/** @type {string} */ key) => fake.host.recall(key),
    setItem: (/** @type {string} */ key, /** @type {string} */ value) => fake.host.keep(key, value),
  };
  // host.js reads the clock and logs through the globals, so the fake world answers for both.
  t.mock.method(Date, "now", () => fake.world.now);
  t.mock.method(console, "warn", (/** @type {string} */ line) => {
    fake.warnings.push(line.replace(/^tsukimori-sidebar: /u, ""));
  });
  t.after(() => {
    delete (/** @type {Record<string, unknown>} */ (globalThis).__sidebar);
    delete (/** @type {Record<string, unknown>} */ (globalThis).localStorage);
  });
  const loaded = /** @type {{ default: new () => ModView }} */ (
    await import(pathToFileURL(join(root, "mods", "tsukimori-sidebar", "main.js")).href)
  );
  return loaded.default;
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
