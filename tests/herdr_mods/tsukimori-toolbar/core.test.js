// The pure core of the toolbar, on Node: every case table of cases/, run through the function table.
// quickjs.test.js runs the same tables on the engine Herdr runs a mod in. The tests that follow are the
// ones a table cannot say: what a function must not do to its arguments, and a bound that is too big to
// write out.
import assert from "node:assert/strict";
import test from "node:test";
import { place, withPreferences } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/arrangement.js";
import { ConfigurationError, ToolbarError } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/errors.js";
import { MAX_REMEMBERED, newMemory, stepMemory } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/panel-memory.js";
import { loadSettings } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/settings.js";
import { describeFailures, runGoldenSync } from "../golden-runner.js";
import { cases as arrangement } from "./cases/arrangement.js";
import { cases as drag } from "./cases/drag.js";
import { cases as layout } from "./cases/layout.js";
import { cases as panelMemory } from "./cases/panel-memory.js";
import { cases as settings } from "./cases/settings.js";
import { coreFunctions } from "./core-functions.js";

const TABLES = { layout, arrangement, drag, settings, "panel-memory": panelMemory };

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

test("place does not change the arrangement it was given", () => {
  const buttons = [{ id: "a" }, { id: "b" }, { id: "c" }].map((b) => ({ ...b, label: b.id }));
  const before = { order: ["c"], hidden: ["b"] };
  const frozen = JSON.parse(JSON.stringify(before));
  const buttonsFrozen = JSON.stringify(buttons);
  place(/** @type {never} */ (buttons), before, "a", ["c", "a"], 0);
  assert.deepEqual(before, frozen);
  assert.equal(JSON.stringify(buttons), buttonsFrozen);
});

test("withPreferences does not change the saved state it was given", () => {
  const saved = { main: { order: ["x"], hidden: [] } };
  const copy = JSON.parse(JSON.stringify(saved));
  withPreferences(saved, "estro", { order: ["a"], hidden: [] });
  assert.deepEqual(saved, copy);
});

test("the memory keeps at most MAX_REMEMBERED choices and drops the oldest first", () => {
  /** @type {Record<string, string | null>} */
  const panels = {};
  for (let i = 0; i < MAX_REMEMBERED; i += 1) panels[`old-${i}`] = "files";
  const outcome = stepMemory(
    { ...newMemory(), panels },
    {
      container: "panel",
      stack: "panel-body",
      spaceId: "fresh",
      machine: null,
      folder: "/work/fresh",
      panes: [],
      tabIds: [],
      hidden: false,
      active: "files",
      children: ["files"],
    },
    0,
  );
  const keys = Object.keys(outcome.state.panels);
  assert.equal(keys.length, MAX_REMEMBERED);
  assert.ok(!keys.includes("old-0") && !keys.includes("old-1"), "the two oldest are gone");
  assert.ok(keys.includes("old-2"));
  assert.ok(keys.includes(JSON.stringify(["panel", "panel-body", "fresh"])));
  assert.equal(Object.keys(panels).length, MAX_REMEMBERED, "the memory it was given is untouched");
});

test("the errors are one family and forward their cause", () => {
  const cause = new Error("root");
  assert.ok(new ConfigurationError(["x"], { cause }) instanceof ToolbarError);
  assert.equal(new ConfigurationError(["x"], { cause }).cause, cause);
  assert.equal(new ConfigurationError(["a", "b"]).message, "invalid settings:\n- a\n- b");
});

test("the settings object is frozen", () => {
  assert.ok(Object.isFrozen(loadSettings(undefined)));
});
