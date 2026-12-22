// Which saved status line input stands for the account's limits, chosen without file times, and that
// choosing it starts no program. The files are the ones Claude Code's status line script leaves under
// ~/.cache/claude-status, one per session.
import assert from "node:assert/strict";
import test from "node:test";
import { newestWithLimits } from "../../../config/herdr-app/mods/session-panel/core/facts.js";
import { emptyState } from "../../../config/herdr-app/mods/session-panel/core/turns.js";
import { readFacts, SNAPSHOT_FILES } from "../../../config/herdr-app/mods/session-panel/flows/facts.js";
import { createStore } from "../../../config/herdr-app/mods/session-panel/flows/store.js";
import { HOME, createFakeHost } from "./support/fake-host.js";

/**
 * @param {string} id
 * @param {number | null} resets when the five hour window ends, null for no limits saved
 * @param {number} five percent used of it
 * @param {number} week percent used of the week
 */
const saved = (id, resets, five, week) => ({
  session_id: id,
  ...(resets === null
    ? {}
    : { rate_limits: { five_hour: { used_percentage: five, resets_at: resets }, seven_day: { used_percentage: week, resets_at: 9_999_999_999 } } }),
});

for (const { name, snapshots, expected } of [
  { name: "none at all", snapshots: [], expected: null },
  { name: "none with limits", snapshots: [saved("a", null, 0, 0)], expected: null },
  { name: "the later window wins", snapshots: [saved("a", 100, 90, 10), saved("b", 200, 5, 10)], expected: "b" },
  { name: "within a window, the one that had used more", snapshots: [saved("a", 100, 30, 10), saved("b", 100, 60, 10)], expected: "b" },
  { name: "the order they are given in does not matter", snapshots: [saved("b", 100, 60, 10), saved("a", 100, 30, 10)], expected: "b" },
  { name: "the week breaks a tie", snapshots: [saved("a", 100, 30, 10), saved("b", 100, 30, 12)], expected: "b" },
  { name: "one without limits is passed over", snapshots: [saved("a", null, 0, 0), saved("b", 100, 1, 1)], expected: "b" },
]) {
  test(`the newest saved input: ${name}`, () => {
    const found = newestWithLimits(snapshots);
    assert.equal(found === null ? null : found.session_id, expected);
  });
}

test("the account's limits come from the saved inputs with no program started and no file time asked for", async () => {
  const folder = `${HOME}/.cache/claude-status`;
  const files = {
    [`${folder}/old.json`]: JSON.stringify(saved("old", 1_766_140_000, 80, 20)),
    [`${folder}/new.json`]: JSON.stringify(saved("new", 1_766_150_000, 10, 20)),
    [`${folder}/notes.txt`]: "not a snapshot",
  };
  const fake = createFakeHost({ files });
  const facts = await readFacts(fake.host, createStore(), emptyState(), "mine");
  assert.equal(fake.runs.length, 0, "no program was started");
  // The window that ends last is the newer one, though the older had used more.
  assert.equal(JSON.stringify(facts.limits).includes('"five_hour":{"used":10'), true, JSON.stringify(facts.limits));
});

test("with more saved inputs than are read, the running sessions' are among those read", async () => {
  const folder = `${HOME}/.cache/claude-status`;
  /** @type {Record<string, string>} */
  const files = { [`${HOME}/.claude/sessions/50.json`]: JSON.stringify({ pid: 50, sessionId: "zz-running" }) };
  for (let n = 0; n < SNAPSHOT_FILES + 5; n++) files[`${folder}/a${n}.json`] = JSON.stringify(saved(`a${n}`, 1_766_140_000, 80, 20));
  files[`${folder}/zz-running.json`] = JSON.stringify(saved("zz-running", 1_766_150_000, 10, 20));
  const facts = await readFacts(createFakeHost({ files }).host, createStore(), emptyState(), "mine");
  assert.match(JSON.stringify(facts.limits), /"five_hour":\{"used":10/u);
});
