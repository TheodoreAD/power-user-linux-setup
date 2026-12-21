// The port against the Python it replaces: every golden case (what `session_data.py` answered for some
// arguments, written by golden/generate_session_data.py) is run through the real JavaScript. One test
// per file: thousands of registered tests would drown the report, and a failing case is named in the
// message.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";
import { describeFailures, runGolden } from "../golden-runner.js";
import { coreFunctions } from "./core-functions.js";
import { flowFunctions } from "./flow-functions.js";

const GOLDEN = new URL("./golden/", import.meta.url);
const functions = { ...coreFunctions, ...flowFunctions };

for (const file of readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).sort()) {
  /** @type {{ module: string, cases: import("../golden-runner.js").GoldenCase[] }} */
  const golden = JSON.parse(readFileSync(new URL(file, GOLDEN), "utf8"));
  const cases = golden.cases.filter((one) => one.fn in functions);
  if (cases.length === 0) continue;
  test(`${file}: ${cases.length} cases match session_data.py`, async () => {
    const outcomes = await runGolden({ cases, functions });
    assert.ok(
      outcomes.every((outcome) => outcome.ok),
      describeFailures(outcomes.filter((outcome) => !outcome.ok).slice(0, 5)),
    );
  });
}
