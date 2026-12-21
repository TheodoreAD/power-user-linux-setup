// The two helpers of shared/text.js that the session panel's port added: Python's `splitlines(keepends=True)`
// and `rstrip()`.
import assert from "node:assert/strict";
import test from "node:test";
import { splitTextLinesKeepEnds, stripEnd } from "../../../config/herdr-app/mods/herdr-sessions/shared/text.js";

test("lines keep their breaks, and a final break ends the last line rather than starting another", () => {
  assert.deepEqual(splitTextLinesKeepEnds("a\nb\r\nc"), ["a\n", "b\r\n", "c"]);
  assert.deepEqual(splitTextLinesKeepEnds("a\n"), ["a\n"]);
  assert.deepEqual(splitTextLinesKeepEnds(""), []);
  assert.deepEqual(splitTextLinesKeepEnds("\n\n"), ["\n", "\n"]);
});

test("lines also break where Python's do, which JavaScript's do not", () => {
  assert.deepEqual(splitTextLinesKeepEnds("a\u2028b\u000cc\u0085d"), ["a\u2028", "b\u000c", "c\u0085", "d"]);
});

test("the end is stripped of Python's white space and the start is left alone", () => {
  assert.equal(stripEnd("  x \t\n\u0085\u00a0"), "  x");
  assert.equal(stripEnd("x\ufeff"), "x\ufeff");
  assert.equal(stripEnd("   "), "");
});
