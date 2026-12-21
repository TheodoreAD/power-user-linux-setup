// The toolbar's pure core under QuickJS, the engine Herdr runs a mod in: every case table of cases/, run
// through quickjs-emscripten (bellard's QuickJS and QuickJS-ng) against the real files on disk. A green
// run on Node's V8 proves the logic; this proves the same files load and give the same answers on the
// engine that ships, which has no Intl, no TextDecoder, and no lookbehind in a regular expression that
// V8 accepts. Skipped, saying so, when the engine packages are not installed (`inv javascript.install`).
import assert from "node:assert/strict";
import test from "node:test";
import { describeFailures } from "../golden-runner.js";
import { engineAvailable, runGoldenUnderQuickJs } from "../quickjs-runner.js";
import { cases as arrangement } from "./cases/arrangement.js";
import { cases as drag } from "./cases/drag.js";
import { cases as layout } from "./cases/layout.js";
import { cases as panelMemory } from "./cases/panel-memory.js";
import { cases as settings } from "./cases/settings.js";

const REPO = new URL("../../../", import.meta.url);
const ROOT = REPO.pathname.replace(/^\/([A-Za-z]:)/u, "$1").replace(/\/$/u, "");
const TABLE = "tests/herdr_mods/tsukimori-toolbar/core-functions.js";

const TABLES = { layout, arrangement, drag, settings, "panel-memory": panelMemory };

/** @type {import("../quickjs-runner.js").Engine[]} */
const ENGINES = ["quickjs", "quickjs-ng"];

for (const engine of ENGINES) {
  const skip = engineAvailable(engine) ? false : `${engine} is not installed: run inv javascript.install`;
  for (const [name, cases] of Object.entries(TABLES)) {
    test(`${engine}: toolbar core cases: ${name} (${cases.length})`, { skip }, async () => {
      const outcomes = await runGoldenUnderQuickJs({ engine, root: ROOT, cases, table: TABLE });
      assert.equal(outcomes.length, cases.length);
      assert.ok(
        outcomes.every((outcome) => outcome.ok),
        describeFailures(outcomes),
      );
    });
  }
}
