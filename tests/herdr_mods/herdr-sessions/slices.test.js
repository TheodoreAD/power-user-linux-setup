// shared/slices.js: a long text handed on in pieces, with a pause before a slice of script time can run
// into the engine's limit. A fake clock stands for the engine's speed, so these tests say how the work is
// cut and when it pauses, not how fast any machine is.
import assert from "node:assert/strict";
import test from "node:test";
import { splitLines } from "../../../config/herdr-app/mods/herdr-sessions/core/transcript.js";
import { eachPiece, SLICE_MS } from "../../../config/herdr-app/mods/herdr-sessions/shared/slices.js";

/**
 * A clock that moves only when a piece is handled, by `pieceMs`, and records when the script paused.
 * @param {number} pieceMs
 */
function fakeClock(pieceMs) {
  const state = { time: 1_000, pauses: /** @type {number[]} */ ([]) };
  return {
    state,
    clock: {
      now: () => state.time,
      pause: async () => {
        state.pauses.push(state.time);
      },
    },
    cost: () => {
      state.time += pieceMs;
    },
  };
}

/** @param {number} count */
const jsonLines = (count) => Array.from({ length: count }, (_, n) => `{"n":${n},"pad":"${"x".repeat(90)}"}`).join("\n");

test("the pieces are the text, in order, each ending at a line break", async () => {
  const text = `${jsonLines(500)}\n`;
  const { clock } = fakeClock(0);
  /** @type {string[]} */
  const pieces = [];
  await eachPiece(clock, text, (piece) => pieces.push(piece), { pieceChars: 1_000 });
  assert.equal(pieces.join(""), text);
  assert.ok(pieces.length > 40, `${pieces.length} pieces`);
  for (const piece of pieces) assert.ok(piece.endsWith("\n"), "a piece is cut after a line break");
});

test("a last line with no break is the end of the last piece", async () => {
  const text = jsonLines(30);
  const { clock } = fakeClock(0);
  /** @type {string[]} */
  const pieces = [];
  await eachPiece(clock, text, (piece) => pieces.push(piece), { pieceChars: 500 });
  assert.equal(pieces.join(""), text);
  assert.ok(!(pieces.at(-1) ?? "").endsWith("\n"));
});

test("a line longer than a piece is handed on whole, and nothing is handed on for no text", async () => {
  const long = "y".repeat(5_000);
  const { clock } = fakeClock(0);
  /** @type {string[]} */
  const pieces = [];
  await eachPiece(clock, `a\n${long}\nb\n`, (piece) => pieces.push(piece), { pieceChars: 100 });
  assert.deepEqual(pieces, [`a\n${long}\n`, "b\n"]);
  await eachPiece(clock, "", () => assert.fail("no text, no piece"));
});

test("the script pauses before a slice can pass its budget, and not when it has no need to", async () => {
  const pieceMs = 25;
  const { clock, state, cost } = fakeClock(pieceMs);
  const text = `${jsonLines(2_000)}\n`;
  const started = state.time;
  await eachPiece(clock, text, cost, { pieceChars: 1_000 });
  const marks = [started, ...state.pauses, state.time];
  const longest = Math.max(...marks.slice(1).map((mark, i) => mark - (marks[i] ?? mark)));
  assert.ok(state.pauses.length >= 20, `${state.pauses.length} pauses`);
  assert.ok(longest <= SLICE_MS + pieceMs, `the longest stretch without a pause was ${longest} ms`);

  const quick = fakeClock(0);
  await eachPiece(quick.clock, text, quick.cost, { pieceChars: 1_000 });
  assert.equal(quick.state.pauses.length, 0, "work that takes no time never pauses");
});

test("lines split piece by piece are the lines of the whole, with or without a carriage return", () => {
  for (const text of [`${jsonLines(300)}\n`, jsonLines(300), `${jsonLines(300).replaceAll("\n", "\r\n")}\r\n`, "a\rb\nc\r\n"]) {
    /** @type {string[]} */
    const pieces = [];
    const clock = { now: () => 0, pause: async () => {} };
    void eachPiece(clock, text, (piece) => pieces.push(piece), { pieceChars: 700 });
    assert.deepEqual(pieces.flatMap(splitLines), splitLines(text));
  }
});
