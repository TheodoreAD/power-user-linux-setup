// The pure core of the sidebar, on Node: every case table of cases/, run through the function table.
// quickjs.test.js runs the same tables on the engine Herdr runs a mod in. The tests that follow are the
// ones a table cannot say: what a function must not do to its arguments, and the errors' shape.
import assert from "node:assert/strict";
import test from "node:test";
import { ConfigurationError, ForgeError, SidebarError } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/errors.js";
import { assignSpace, readProjects } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/projects.js";
import { loadSettings } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/settings.js";
import { stampChanges } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/sorting.js";
import { describeFailure, entryFailed, entryFound } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/pr-entry.js";
import { describeFailures, runGoldenSync } from "../golden-runner.js";
import { TABLES } from "./tables.js";
import { coreFunctions } from "./core-functions.js";

for (const [name, cases] of Object.entries(TABLES)) {
  test(`core cases: ${name} (${cases.length})`, () => {
    const outcomes = runGoldenSync({ cases, functions: coreFunctions });
    assert.equal(outcomes.length, cases.length);
    assert.ok(
      outcomes.every((outcome) => outcome.ok),
      describeFailures(outcomes),
    );
  });
}

test("every case names a function of the table, and names are unique within a table", () => {
  for (const [name, cases] of Object.entries(TABLES)) {
    const seen = new Set();
    for (const one of cases) {
      assert.ok(one.fn in coreFunctions, `${name}: no function ${one.fn}`);
      assert.ok(!seen.has(one.name), `${name}: two cases are called "${one.name}"`);
      seen.add(one.name);
    }
  }
});

test("stampChanges does not change the stamps it was given", () => {
  const before = { t1: { s: "idle", at: 5 } };
  const frozen = JSON.parse(JSON.stringify(before));
  stampChanges(before, [{ tabs: [{ id: "t1", status: "working", changed_at: null, working_since: null }] }], 10);
  assert.deepEqual(before, frozen);
});

test("assignSpace does not change the state it was given", () => {
  const state = readProjects({ projects: [{ id: "p", name: "P" }], assigned: [], folded: [] });
  const copy = JSON.parse(JSON.stringify(state));
  assignSpace(state, { id: "a", machine: null, folder: "/x" }, "p", ["a"]);
  assert.deepEqual(state, copy);
});

test("a failed refresh with nothing before it keeps nothing, and a found result carries its time", () => {
  const failed = entryFailed(undefined, "b", { kind: "failed", message: "boom" });
  assert.deepEqual(failed.prs, []);
  assert.equal(describeFailure(failed)?.text, "PR unavailable");
  assert.equal(entryFound([], "b", 7).updated, 7);
});

test("the errors are one family and forward their cause", () => {
  const cause = new Error("root");
  assert.ok(new ConfigurationError(["x"], { cause }) instanceof SidebarError);
  assert.equal(new ConfigurationError(["x"], { cause }).cause, cause);
  assert.equal(new ConfigurationError(["a", "b"]).message, "invalid settings:\n- a\n- b");
  const forge = new ForgeError("missing", "gh is not installed", { cause });
  assert.equal(forge.kind, "missing");
  assert.equal(forge.cause, cause);
});

test("the settings object is frozen", () => {
  assert.ok(Object.isFrozen(loadSettings(undefined)));
});
