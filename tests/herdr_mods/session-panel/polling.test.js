// How often the panel reads again: the floor, the doubling, the ceiling and the start over.
import assert from "node:assert/strict";
import test from "node:test";
import { nextPollDelay, POLL_MAX_MS, POLL_MIN_MS } from "../../../config/herdr-app/mods/session-panel/core/polling.js";

test("the panel never reads sooner than every five seconds", () => {
  assert.equal(POLL_MIN_MS, 5000);
  assert.equal(nextPollDelay(0, true), 5000);
  assert.equal(nextPollDelay(1000, false), 10_000);
});

test("each read that finds nothing doubles the wait, up to the ceiling, and a change starts over", () => {
  /** @type {number[]} */
  const waits = [];
  let wait = POLL_MIN_MS;
  for (let i = 0; i < 6; i++) {
    wait = nextPollDelay(wait, false);
    waits.push(wait);
  }
  assert.deepEqual(waits, [10_000, 20_000, POLL_MAX_MS, POLL_MAX_MS, POLL_MAX_MS, POLL_MAX_MS]);
  assert.equal(nextPollDelay(POLL_MAX_MS, true), POLL_MIN_MS);
});

test("a thing that is read less often has a floor and a ceiling of its own", () => {
  assert.equal(nextPollDelay(20_000, false, 20_000, 120_000), 40_000);
  assert.equal(nextPollDelay(100_000, false, 20_000, 120_000), 120_000);
  assert.equal(nextPollDelay(100_000, true, 20_000, 120_000), 20_000);
});
