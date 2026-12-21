// Runs the golden cases of the pure core under QuickJS, the engine Herdr runs a mod in, from Node.
// A green `node --test` proves the logic on V8; this proves the same files load and agree on the
// engine that ships. It is the one file of the tests that knows about QuickJS, and it is Node-only:
// everything it loads (golden-runner.js and the function tables) stays free of Node imports.
//
// The engine is quickjs-emscripten's WebAssembly build of QuickJS, pinned in
// config/herdr-app/package.json (`inv javascript.install`), in two builds: bellard's QuickJS and
// QuickJS-ng, because which of the two Herdr's `quickjs-jit` tracks is not something a test here can
// read, and a construct both accept is safe on either.
//
// What the thin loader does, because QuickJS has no file system and no resolver of its own: it hands
// QuickJS the text of a module when asked for a name, and it resolves a relative name (`./x.js`,
// `../y.js`) against the importing module's name. Names are absolute paths with forward slashes. No
// transpiling, no bundling, no rewriting of the source: the file QuickJS runs is the file on disk.

import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { posix } from "node:path";

/** @import { Outcome, GoldenCase } from "./golden-runner.js" */

/** @typedef {"quickjs" | "quickjs-ng"} Engine */

// The packages live beside the mods they test (config/herdr-app/node_modules, from `inv javascript.install`),
// not above this folder, so they are resolved from there.
const fromApp = createRequire(new URL("../../config/herdr-app/package.json", import.meta.url));

/**
 * @param {Engine} engine
 * @returns {{ default?: unknown }} the quickjs-emscripten variant's module
 * @throws {Error} with code MODULE_NOT_FOUND when the package is not installed
 */
function loadVariant(engine) {
  const name = engine === "quickjs-ng" ? "@jitl/quickjs-ng-wasmfile-release-sync" : "@jitl/quickjs-wasmfile-release-sync";
  return fromApp(name);
}

/** @returns {typeof import("quickjs-emscripten-core")} */
function loadCore() {
  return fromApp("quickjs-emscripten-core");
}

/**
 * Whether an engine can be run here: its packages are installed.
 * @param {Engine} engine
 * @returns {boolean}
 */
export function engineAvailable(engine) {
  try {
    loadVariant(engine);
    loadCore();
    return true;
  } catch (error) {
    if (error instanceof Error && "code" in error && error.code === "MODULE_NOT_FOUND") return false;
    throw error;
  }
}

/**
 * Evaluates an ES module in a fresh QuickJS and returns the string it put in `globalThis.RESULT`.
 * @param {Engine} engine
 * @param {string} source the entry module, which may import files by absolute path
 * @param {Record<string, string>} [globals] string globals to define first
 * @returns {Promise<string>}
 * @throws {Error} with QuickJS's own message when the module throws, or does not load
 */
export async function evaluateModule(engine, source, globals = {}) {
  const { newQuickJSWASMModuleFromVariant } = loadCore();
  const quickjs = await newQuickJSWASMModuleFromVariant(
    /** @type {import("quickjs-emscripten-core").QuickJSSyncVariant} */ (loadVariant(engine).default),
  );
  const runtime = quickjs.newRuntime();
  runtime.setMemoryLimit(256 * 1024 * 1024);
  runtime.setMaxStackSize(1024 * 1024);
  runtime.setModuleLoader(
    (/** @type {string} */ name) => readFileSync(name.replace(/^file:\/\//u, ""), "utf8"),
    (/** @type {string} */ base, /** @type {string} */ requested) => (requested.startsWith(".") ? posix.normalize(posix.join(posix.dirname(base), requested)) : requested),
  );
  const vm = runtime.newContext();
  try {
    for (const [key, value] of Object.entries(globals)) {
      const handle = vm.newString(value);
      vm.setProp(vm.global, key, handle);
      handle.dispose();
    }
    const evaluated = vm.evalCode(source, "/entry.js", { type: "module" });
    vm.unwrapResult(evaluated).dispose();
    const result = vm.getProp(vm.global, "RESULT");
    try {
      return vm.getString(result);
    } finally {
      result.dispose();
    }
  } catch (error) {
    throw error instanceof Error ? error : new Error(String(error));
  } finally {
    vm.dispose();
    runtime.dispose();
  }
}

/**
 * Runs golden cases through a function table module under QuickJS.
 * @param {object} input
 * @param {Engine} input.engine
 * @param {string} input.root the repository root (or a copy of the folders the tables load), absolute, `/` separators
 * @param {readonly GoldenCase[]} input.cases
 * @param {string} [input.table] the module under `root` that exports `coreFunctions`, as a path from `root`; the
 *   sessions mod's by default
 * @returns {Promise<Outcome[]>}
 */
export async function runGoldenUnderQuickJs({ engine, root, cases, table = "tests/herdr_mods/herdr-sessions/core-functions.js" }) {
  const source = `
    import { runGoldenSync } from ${JSON.stringify(`${root}/tests/herdr_mods/golden-runner.js`)};
    import { coreFunctions } from ${JSON.stringify(`${root}/${table}`)};
    globalThis.RESULT = JSON.stringify(runGoldenSync({ cases: JSON.parse(globalThis.CASES), functions: coreFunctions }));
  `;
  const text = await evaluateModule(engine, source, { CASES: JSON.stringify(cases) });
  return JSON.parse(text);
}
