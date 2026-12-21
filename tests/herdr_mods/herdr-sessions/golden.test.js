// The port against the Python it replaces: every golden case (what the Python helper answered for
// some arguments, written by golden/generate.py) is one test, run through the real JavaScript.
import { readFileSync, readdirSync } from "node:fs";
import test from "node:test";
import assert from "node:assert/strict";
import { describeFailures, runGolden } from "../golden-runner.js";
import { coreFunctions } from "./core-functions.js";
import { flowFunctions } from "./flow-functions.js";

const GOLDEN = new URL("./golden/", import.meta.url);
const functions = { ...coreFunctions, ...flowFunctions };

/** @typedef {{ module: string, cases: import("../golden-runner.js").GoldenCase[] }} GoldenFile */

for (const file of readdirSync(GOLDEN).filter((name) => name.endsWith(".json")).sort()) {
  /** @type {GoldenFile} */
  const golden = JSON.parse(readFileSync(new URL(file, GOLDEN), "utf8"));
  for (const one of golden.cases) {
    test(`${golden.module}: ${one.name}`, async () => {
      const outcomes = await runGolden({ cases: [one], functions });
      assert.ok(outcomes.every((outcome) => outcome.ok), describeFailures(outcomes));
    });
  }
}
