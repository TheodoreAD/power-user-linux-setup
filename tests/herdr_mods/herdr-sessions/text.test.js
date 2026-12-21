// The two helpers of shared/text.js that the session panel's port added: Python's `splitlines(keepends=True)`
// and `rstrip()`.
import assert from "node:assert/strict";
import test from "node:test";
import {
  splitTextLinesKeepEnds,
  stripEnd,
  utf8Length,
  utf8LengthPortable,
} from "../../../config/herdr-app/mods/herdr-sessions/shared/text.js";

/** What a file offset counts, from the encoder every runtime has. */
const encodedLength = (/** @type {string} */ text) => new TextEncoder().encode(text).length;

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

test("the bytes a text takes as UTF-8 are what an encoder writes, at every width and at the edges", () => {
  const samples = [
    "",
    "plain ascii\n",
    "caf\u00e9 \u00fc\u00f1",
    "\u07ff\u0800\uffff",
    "\u{1f600}\u{10000}\u{10ffff}",
    "a\u{1f600}b\u{1f600}",
    "\ud83d", // a lone high surrogate, as an encoder writes it: three bytes
    "\ude00x", // a lone low surrogate
    "\ud83d\ud83d\ude00", // a lone high surrogate, then a pair
    "x\ud83d", // a high surrogate at the very end
    "\u00e9".repeat(1000) + "z".repeat(1000) + "\u20ac".repeat(1000),
  ];
  for (const text of samples) {
    const label = JSON.stringify(text.slice(0, 20));
    assert.equal(utf8Length(text), encodedLength(text), label);
    assert.equal(utf8LengthPortable(text), encodedLength(text), `portable: ${label}`);
  }
});

test("a transcript-sized text is counted without walking it a character at a time", () => {
  // Four million characters in one string, a few of them above ASCII, as a transcript chunk is.
  const text = `${"x".repeat(4_000_000)}\u00e9\u{1f600}${"y".repeat(10)}\u20ac`;
  assert.equal(utf8Length(text), encodedLength(text));
  assert.equal(utf8LengthPortable(text), encodedLength(text));
});