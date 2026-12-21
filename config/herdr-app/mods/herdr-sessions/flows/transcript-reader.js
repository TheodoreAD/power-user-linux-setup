// Reads a Claude Code session out of its transcript. A transcript runs to many megabytes (the largest
// seen was 516 MB), the mod may read a text file of 1 MiB at most, and one `exec` returns 8 MiB at
// most, silently cut. So a file is read in pieces from byte offsets, each cut back to a line end, and
// what is wanted of it is kept as it goes: the turns, and whether the person ever named the session.

import { createParser, mentionsRename, splitLines } from "../core/transcript.js";
import { DataError } from "../shared/errors.js";
import { READ_LIMIT_BYTES } from "../shared/os-access.js";
import { eachPiece } from "../shared/slices.js";
import { utf8Length } from "../shared/text.js";

/** @import { Host } from "./host-type.js" */
/** @import { Turn } from "../core/transcript.js" */

export const TAIL_BYTES = 2_000_000;
export const ENOUGH_TURNS = 14; // fewer than this in the tail, and the whole file is read
const CHUNK_BYTES = 4 * 1024 * 1024;

/**
 * What is known of how far a transcript has been checked for a `/rename`, kept between looks. A file
 * only grows, so what was scanned is never scanned again, and once named it stays named.
 * @typedef {object} RenameScan
 * @property {boolean} named
 * @property {number} scanned the byte offset after the last line checked
 */

/**
 * @typedef {object} ClaudeSession
 * @property {Turn[]} turns
 * @property {string} recap
 * @property {boolean} renamed whether its person named it with `/rename`
 */

/**
 * @returns {RenameScan}
 */
export function newRenameScan() {
  return { named: false, scanned: 0 };
}

/**
 * What the slicing of a long parse needs of the host: the clock, and a timer to pause on (a settled
 * promise would not start a new slice of script time; see shared/slices.js).
 * @param {Host} host
 * @returns {import("../shared/slices.js").Clock}
 */
function clockOf(host) {
  return { now: () => host.now(), pause: () => host.sleep(0) };
}

/**
 * The next whole lines of a file from `offset`, handed to `onLines` in pieces so that no stretch of
 * script runs for long, and where the one after them starts. At the end of the file the last line is
 * handed over even without its line break.
 * @param {Host} host
 * @param {string} path
 * @param {number} offset
 * @param {number} size the file's size when it was last measured
 * @param {(lines: string[]) => void} onLines
 * @returns {Promise<{ next: number, atEnd: boolean }>}
 */
async function readLines(host, path, offset, size, onLines) {
  let want = CHUNK_BYTES;
  for (;;) {
    const text = await host.readFrom(path, offset, want);
    const atEnd = offset + utf8Length(text) >= size;
    const lastBreak = text.lastIndexOf("\n");
    if (lastBreak >= 0 || atEnd) {
      const whole = lastBreak >= 0 ? text.slice(0, lastBreak + 1) : "";
      await eachPiece(clockOf(host), atEnd ? text : whole, (piece) => onLines(splitLines(piece)));
      return { next: offset + utf8Length(whole), atEnd };
    }
    if (want >= READ_LIMIT_BYTES) throw new DataError(`a line of ${path} is longer than ${READ_LIMIT_BYTES} bytes`);
    want = Math.min(want * 2, READ_LIMIT_BYTES);
  }
}

/**
 * @param {Host} host
 * @param {string} path
 * @param {number} size
 * @param {RenameScan} scan updated in place
 * @returns {Promise<void>}
 */
async function scanForRename(host, path, size, scan) {
  let offset = scan.scanned;
  while (!scan.named && offset < size) {
    const read = await readLines(host, path, offset, size, (lines) => {
      if (lines.some(mentionsRename)) scan.named = true;
    });
    offset = read.next;
    if (read.atEnd) break;
  }
  scan.scanned = offset;
}

/**
 * The last `tailBytes` of the file, parsed. A cut that falls inside a line drops that line.
 * @param {Host} host
 * @param {string} path
 * @param {number} size
 * @param {number} tailBytes
 * @returns {Promise<ReturnType<ReturnType<typeof createParser>["result"]>>}
 */
async function parseTail(host, path, size, tailBytes) {
  const start = Math.max(0, size - tailBytes);
  const from = Math.max(0, start - 1); // one byte earlier, to know whether the cut is at a line start
  let text = await host.readFrom(path, from, size - from);
  if (start > 0) {
    const lineBreak = text.indexOf("\n");
    text = text.startsWith("\n") ? text.slice(1) : lineBreak < 0 ? "" : text.slice(lineBreak + 1);
  }
  const parser = createParser();
  await eachPiece(clockOf(host), text, (piece) => parser.feed(splitLines(piece)));
  return parser.result();
}

/**
 * @param {Host} host
 * @param {string} path
 * @param {number} size
 * @returns {Promise<ReturnType<ReturnType<typeof createParser>["result"]>>}
 */
async function parseWhole(host, path, size) {
  const parser = createParser();
  let offset = 0;
  while (offset < size) {
    const read = await readLines(host, path, offset, size, (lines) => parser.feed(lines));
    offset = read.next;
    if (read.atEnd) break;
  }
  return parser.result();
}

/**
 * A Claude Code session's turns, its latest recap, and whether its person named it. The latest turns
 * come from the end of the file; only when they are too few (a long turn can fill the tail with tool
 * output) is the whole file read.
 * @param {Host} host
 * @param {string} path
 * @param {{ tailBytes?: number, enoughTurns?: number, scan?: RenameScan }} [options]
 * @returns {Promise<ClaudeSession>}
 * @throws {DataError} when the file is gone, or has a line past the read limit
 */
export async function readClaudeSession(host, path, options = {}) {
  const { tailBytes = TAIL_BYTES, enoughTurns = ENOUGH_TURNS, scan = newRenameScan() } = options;
  const stat = await host.statFile(path);
  if (stat === undefined) throw new DataError(`${path} is gone`);
  await scanForRename(host, path, stat.size, scan);
  let parsed = await parseTail(host, path, stat.size, tailBytes);
  if (parsed.turns.length < enoughTurns && stat.size > tailBytes) parsed = await parseWhole(host, path, stat.size);
  return { turns: parsed.turns, recap: parsed.recap, renamed: scan.named };
}
