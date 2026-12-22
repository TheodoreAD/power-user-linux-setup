// What `hc file read` printed, read as the answers the transcript reader acts on. The strings are what the
// real program printed (tests/herdr_mods_integration/session-panel/integration.test.js checks them against it).
import assert from "node:assert/strict";
import test from "node:test";
import { completeLines, hcFileArgs, parseHcFile } from "../../../config/herdr-app/mods/herdr-sessions/shared/hc-file.js";

const failure = (/** @type {string} */ kind, /** @type {string} */ message) => JSON.stringify({ error: { hint: "see `hc schema`", kind, message } });

/** @type {{ name: string, result: { code: number, stdout: string, stderr: string }, answer: unknown }[]} */
const ANSWERS = [
  {
    name: "lines from the one asked for",
    result: { code: 0, stdout: '{"first":2,"last":3,"lines":3,"text":"b\\nc\\n"}', stderr: "" },
    answer: { kind: "lines", first: 2, last: 3, total: 3, text: "b\nc\n" },
  },
  {
    name: "an empty file",
    result: { code: 0, stdout: '{"first":1,"last":0,"lines":0,"text":""}', stderr: "" },
    answer: { kind: "lines", first: 1, last: 0, total: 0, text: "" },
  },
  {
    name: "an offset past the end, as a process prints it (stderr)",
    result: { code: 6, stdout: "", stderr: `${failure("invalid_params", "offset 3: the file has 2 lines")}\n` },
    answer: { kind: "past-end", total: 2 },
  },
  {
    name: "an offset past the end, as the app may hand it back (stdout)",
    result: { code: 6, stdout: failure("invalid_params", "offset 9: the file has 1 line"), stderr: "" },
    answer: { kind: "past-end", total: 1 },
  },
  {
    name: "a file over the limit",
    result: { code: 6, stdout: "", stderr: failure("invalid_params", "C:/t/x.jsonl is over 64 MB") },
    answer: { kind: "too-big" },
  },
  {
    name: "a line over the limit",
    result: { code: 6, stdout: "", stderr: failure("invalid_params", "line 2 is over 8 MB") },
    answer: { kind: "long-line" },
  },
  {
    name: "a file that is not there",
    result: { code: 3, stdout: "", stderr: failure("not_found", "no file C:/t/nope.jsonl") },
    answer: { kind: "missing" },
  },
  {
    name: "a folder",
    result: { code: 6, stdout: "", stderr: failure("invalid_params", "C:/t is not a regular file") },
    answer: { kind: "failed", message: "C:/t is not a regular file" },
  },
  {
    name: "nothing printed at all",
    result: { code: 1, stdout: "", stderr: "" },
    answer: { kind: "failed", message: "hc file read did not answer with JSON (exit 1)" },
  },
  {
    name: "something that is not JSON",
    result: { code: 0, stdout: "hc: warming up", stderr: "" },
    answer: { kind: "failed", message: "hc file read did not answer with JSON (exit 0)" },
  },
  {
    name: "an answer missing a field",
    result: { code: 0, stdout: '{"first":1,"last":1,"lines":1}', stderr: "" },
    answer: { kind: "failed", message: "hc file read answered without first, last, lines and text" },
  },
];

for (const { name, result, answer } of ANSWERS) {
  test(`hc file read: ${name}`, () => {
    assert.deepEqual(parseHcFile(result), answer);
  });
}

test("the arguments ask for JSON from a line, and the path is passed as one argument", () => {
  assert.deepEqual(hcFileArgs("C:/a b/s.jsonl", 7), ["file", "read", "C:/a b/s.jsonl", "--offset", "7", "--json"]);
});

for (const { name, text, lines, consumed } of [
  { name: "whole lines", text: "a\nb\n", lines: ["a", "b"], consumed: "a\nb\n" },
  { name: "an unfinished last line is left out", text: "a\nb", lines: ["a"], consumed: "a\n" },
  { name: "a single unfinished line is nothing", text: "abc", lines: [], consumed: "" },
  { name: "nothing", text: "", lines: [], consumed: "" },
  { name: "blank lines are lines", text: "\n\n", lines: ["", ""], consumed: "\n\n" },
  { name: "carriage returns stay in the line", text: "a\r\nb\r\n", lines: ["a\r", "b\r"], consumed: "a\r\nb\r\n" },
]) {
  test(`complete lines: ${name}`, () => {
    assert.deepEqual(completeLines(text), { lines, consumed });
  });
}
