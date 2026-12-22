// The port against the Python it replaced: every golden case (what `session_data.py` answered for some
// arguments) is run through the real JavaScript. The files are frozen records: the Python and its generator
// were deleted when the panel switched to this code, and the commit before that one has both, should a
// case ever need regenerating. One test per file: thousands of registered tests would drown the report,
// and a failing case is named in the message.
//
// Changed since on purpose, because the Python was wrong: a background subagent still at work, with text
// written, is not done (calls-flow.json, the "still watching" answers; 2026-12-22).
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
  test(`${file}: ${cases.length} cases as session_data.py answered them`, async () => {
    const outcomes = await runGolden({ cases, functions });
    assert.ok(
      outcomes.every((outcome) => outcome.ok),
      describeFailures(outcomes.filter((outcome) => !outcome.ok).slice(0, 5)),
    );
  });
}
