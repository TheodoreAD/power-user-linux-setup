// What the status bar copy does with a command that comes while another runs: a save and a restore never
// overlap, and neither is lost.
import assert from "node:assert/strict";
import test from "node:test";
import { createCx, createFakeApp, loadMod } from "./support/view-world.js";

/** @typedef {{ commands: Promise<unknown>, save: (cx: unknown, announce: boolean) => void, restore: (cx: unknown) => void }} SessionsView */

/** @param {import("node:test").TestContext} t */
async function sessions(t) {
  const app = createFakeApp();
  const View = await loadMod(t, app);
  const world = createCx();
  const view = new View();
  view.init(undefined, world.cx);
  /** @type {string[]} */
  const ran = [];
  /** @type {(() => void)[]} */
  const waiting = [];
  /** @param {string} name @param {unknown} answer */
  const slow = (name, answer) => () => {
    ran.push(name);
    return new Promise((resolve) => waiting.push(() => resolve(answer)));
  };
  const mod = /** @type {SessionsView} */ (/** @type {unknown} */ (view));
  mod.commands = Promise.resolve({ save: slow("save", { message: "3 spaces" }), restore: slow("restore", ["done"]) });
  return {
    app,
    ran,
    save: (/** @type {boolean} */ announce) => mod.save(world.cx, announce),
    restore: () => mod.restore(world.cx),
    /** Lets the command that runs end, and what follows it start. */
    finish: async () => {
      await world.settle();
      waiting.shift()?.();
      await world.settle();
    },
  };
}

test("Restore pressed while the timer's save runs starts when the save is done", async (t) => {
  const { app, ran, save, restore, finish } = await sessions(t);
  save(false);
  restore();
  await finish();
  assert.deepEqual(ran, ["save", "restore"]);
  await finish();
  assert.deepEqual(app.notices, ["Restoring sessions", "Sessions restored"]);
  await finish();
  assert.deepEqual(ran, ["save", "restore"], "once");
});

test("a save asked for while another command runs is made after it and announced; the timer's is not", async (t) => {
  const { app, ran, save, restore, finish } = await sessions(t);
  restore();
  save(false);
  save(true);
  await finish();
  await finish();
  assert.deepEqual(ran, ["restore", "save"]);
  assert.deepEqual(app.notices, ["Restoring sessions", "Sessions restored", "Sessions saved"]);
  save(false);
  save(false);
  await finish();
  await finish();
  assert.deepEqual(ran, ["restore", "save", "save"]);
});

test("a restore and a save asked for during a save both run, one at a time, and Restore twice is one", async (t) => {
  const { ran, save, restore, finish } = await sessions(t);
  save(false);
  save(true);
  restore();
  await finish();
  assert.deepEqual(ran, ["save", "restore"]);
  restore();
  await finish();
  await finish();
  await finish();
  assert.deepEqual(ran, ["save", "restore", "save"]);
});
