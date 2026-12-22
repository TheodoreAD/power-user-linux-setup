// Copy of shared/hc-file.js: edit the source, then run `inv herdr.sync-shared`

// Reading a file with herdr-core's own reader, `hc file read`, instead of a shell. The mod runtime has no
// stat and no ranged read, and a program launch is the expensive thing on Windows (no fork: PowerShell
// is 120 to 200 ms, `hc` 28 to 60 ms, measured in the app 2026-12-21), so what Herdr already does in
// Rust is used first. Its answers, found by running it:
//
//   - `hc file read <path> --offset N --json` gives `{ first, last, lines, text }`: the file's total
//     line count and the text from line N (1-based), up to 8 MB a call. `text` ends in a newline when
//     the last line is complete; an unfinished last line is counted and comes without one.
//   - An offset past the end is an error that names the count: "offset N: the file has M lines". That
//     is the answer to "has it grown", at no cost beyond the call.
//   - A file over 64 MB is refused: "<path> is over 64 MB". Claude Code transcripts reach 516 MB, so a
//     caller keeps a second way for those (a byte range through the system shell, in os-access.js).
//   - A line over 8 MB is refused: "line N is over 8 MB". Claude Code writes such lines (a request it
//     kept with its images), so a caller has to step over one.
//   - A missing file is `kind: "not_found"`; an empty one is `lines: 0` and no text.
//   - Run as a program, an error is JSON on stderr and a non-zero exit (3 for not found, 6 for the rest),
//     and stdout is empty; a success is JSON on stdout.
//
// Pure: the host makes the call, this reads the answer.

/**
 * @typedef {object} HcResult what a host's `hc()` gives back
 * @property {number} code
 * @property {string} stdout
 * @property {string} stderr
 */

/**
 * @typedef {{ kind: "lines", first: number, last: number, total: number, text: string }
 *   | { kind: "past-end", total: number }
 *   | { kind: "too-big" }
 *   | { kind: "long-line" }
 *   | { kind: "missing" }
 *   | { kind: "failed", message: string }} HcFileAnswer
 */

/** The largest file `hc file read` accepts, so a file past it goes to the byte-range reader. */
export const HC_FILE_LIMIT_BYTES = 64 * 1024 * 1024;

/**
 * @param {string} path
 * @param {number} fromLine the first line to give, from 1
 * @returns {string[]} the arguments of `hc`
 */
export function hcFileArgs(path, fromLine) {
  return ["file", "read", path, "--offset", String(fromLine), "--json"];
}

/**
 * @param {unknown} value
 * @returns {value is Record<string, unknown>}
 */
function isObject(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * @param {HcResult} result what `hc file read --json` printed
 * @returns {HcFileAnswer}
 */
export function parseHcFile(result) {
  // A real `hc` process prints a success on stdout and an error on stderr, with a non-zero exit (found by
  // the integration tests, which run the real program); the app's own `hc()` may hand either back.
  const printed = result.stdout.trim() === "" ? result.stderr : result.stdout;
  /** @type {unknown} */
  let body;
  try {
    body = JSON.parse(printed);
  } catch (_error) {
    return { kind: "failed", message: `hc file read did not answer with JSON (exit ${result.code})` };
  }
  if (!isObject(body)) return { kind: "failed", message: "hc file read answered with something else than an object" };
  if (isObject(body.error)) {
    const message = typeof body.error.message === "string" ? body.error.message : "hc file read failed";
    if (body.error.kind === "not_found") return { kind: "missing" };
    // Before the file's own limit, whose words are the same.
    if (/^line \d+ is over \d+ MB$/u.test(message)) return { kind: "long-line" };
    if (/ is over \d+ MB$/u.test(message)) return { kind: "too-big" };
    const past = /^offset \d+: the file has (\d+) lines?$/u.exec(message);
    if (past) return { kind: "past-end", total: Number(past[1]) };
    return { kind: "failed", message };
  }
  const { first, last, lines, text } = body;
  if (typeof first !== "number" || typeof last !== "number" || typeof lines !== "number" || typeof text !== "string") {
    return { kind: "failed", message: "hc file read answered without first, last, lines and text" };
  }
  return { kind: "lines", first, last, total: lines, text };
}

/**
 * The complete lines of a read, and the text they took (with their line breaks), so a caller can count
 * the bytes it has consumed. An unfinished last line (no break after it) is left out, to be read again.
 * @param {string} text
 * @returns {{ lines: string[], consumed: string }}
 */
export function completeLines(text) {
  const end = text.lastIndexOf("\n");
  if (end < 0) return { lines: [], consumed: "" };
  const consumed = text.slice(0, end + 1);
  const lines = consumed.split("\n");
  lines.pop(); // what follows the last break is nothing
  return { lines, consumed };
}
