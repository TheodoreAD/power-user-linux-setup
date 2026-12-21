// The pure core under QuickJS, the engine Herdr runs a mod in. Every golden case whose function lives
// in core-functions.js is run through quickjs-emscripten (bellard's QuickJS and QuickJS-ng), loading the
// real files from disk. The flows are not: they are tested with fakes that use Node (Buffer,
// structuredClone), and they reach the machine only through the Host.
//
// Skipped, saying so, when the engine packages are not installed (`inv javascript.install`).
import assert from "node:assert/strict";
import { cpSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { describeFailures, runGoldenSync } from "../golden-runner.js";
import { engineAvailable, evaluateModule, runGoldenUnderQuickJs } from "../quickjs-runner.js";
import { coreFunctions } from "./core-functions.js";

const REPO = new URL("../../../", import.meta.url);
const ROOT = REPO.pathname.replace(/^\/([A-Za-z]:)/u, "$1").replace(/\/$/u, "");
const GOLDEN = new URL("tests/herdr_mods/session-panel/golden/", REPO);

/** @type {import("../quickjs-runner.js").Engine[]} */
const ENGINES = ["quickjs", "quickjs-ng"];

/**
 * @returns {{ file: string, cases: import("../golden-runner.js").GoldenCase[] }[]} each golden file's cases
 *   that the core's function table answers
 */
function coreGoldens() {
  return readdirSync(GOLDEN)
    .filter((name) => name.endsWith(".json"))
    .sort()
    .map((file) => {
      /** @type {{ cases: import("../golden-runner.js").GoldenCase[] }} */
      const golden = JSON.parse(readFileSync(new URL(file, GOLDEN), "utf8"));
      return { file, cases: golden.cases.filter((one) => one.fn in coreFunctions) };
    })
    .filter((golden) => golden.cases.length > 0);
}

for (const engine of ENGINES) {
  const available = engineAvailable(engine);
  const skip = available ? false : `${engine} is not installed: run inv javascript.install`;

  for (const { file, cases } of coreGoldens()) {
    test(`${engine}: ${file} (${cases.length} cases)`, { skip }, async () => {
      const outcomes = await runGoldenUnderQuickJs({ engine, root: ROOT, cases, table: "tests/herdr_mods/session-panel/core-functions.js" });
      assert.equal(outcomes.length, cases.length);
      assert.ok(outcomes.every((outcome) => outcome.ok), describeFailures(outcomes));
    });
  }

  test(`${engine}: the engine here is QuickJS and lacks what Node has`, { skip }, async () => {
    const probe = `globalThis.RESULT = JSON.stringify({
      intl: typeof Intl, decoder: typeof TextDecoder, timeout: typeof setTimeout,
      process: typeof process, buffer: typeof Buffer,
    });`;
    const seen = JSON.parse(await evaluateModule(engine, probe));
    assert.equal(seen.process, "undefined");
    assert.equal(seen.buffer, "undefined");
    assert.equal(seen.timeout, "undefined");
    assert.equal(typeof Intl, "object"); // and Node has Intl, which is the gap
  });
}

test("a construct only V8 has passes on Node and fails under QuickJS, in a scratch copy of the core", { skip: !engineAvailable("quickjs") && "quickjs is not installed" }, async () => {
  // The copy holds the same folders the table loads, with a use of Intl added to one core module: the
  // kind of line a Node-only test would never catch, and the reason the core runs under QuickJS.
  const scratch = mkdtempSync(join(tmpdir(), "herdr-quickjs-canary-"));
  try {
    const mod = "config/herdr-app/mods/session-panel";
    mkdirSync(join(scratch, mod), { recursive: true });
    mkdirSync(join(scratch, "tests/herdr_mods/session-panel"), { recursive: true });
    for (const folder of ["core", "shared"]) {
      cpSync(new URL(`${mod}/${folder}`, REPO), join(scratch, mod, folder), { recursive: true });
    }
    mkdirSync(join(scratch, "tests/herdr_mods/session-panel/support"), { recursive: true });
    for (const file of ["golden-runner.js", "package.json", "session-panel/core-functions.js", "session-panel/support/python-shape.js"]) {
      cpSync(new URL(`tests/herdr_mods/${file}`, REPO), join(scratch, "tests/herdr_mods", file));
    }
    writeFileSync(join(scratch, "config/herdr-app/package.json"), '{ "type": "module" }');
    const text = join(scratch, mod, "shared", "text.js");
    writeFileSync(text, `export const GROUPED = new Intl.NumberFormat("en").format(1234.5);\n${readFileSync(text, "utf8")}`);
    const cases = coreGoldens()
      .flatMap((golden) => golden.cases)
      .slice(0, 20);

    const onNode = runGoldenSync({
      cases,
      functions: (await import(new URL(`file:///${join(scratch, "tests/herdr_mods/session-panel/core-functions.js").replaceAll("\\", "/")}`).href)).coreFunctions,
    });
    assert.ok(onNode.every((outcome) => outcome.ok), "the scratch copy is fine on Node");

    await assert.rejects(
      runGoldenUnderQuickJs({ engine: "quickjs", root: scratch.replaceAll("\\", "/"), cases, table: "tests/herdr_mods/session-panel/core-functions.js" }),
      /Intl/u,
    );
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
});
