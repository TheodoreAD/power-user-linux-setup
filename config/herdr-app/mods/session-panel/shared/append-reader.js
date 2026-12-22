// Copy of shared/append-reader.js: edit the source, then run `inv herdr.sync-shared`

// Reading an append-only file, a Claude Code transcript, as it grows: from a cursor, in complete lines,
// keeping the cursor so that a later look reads only what was appended. Written once and copied into
// each mod that reads transcripts (shared/manifest.toml), so the panel and the namer read a file the same
// way and one set of tests covers both.
//
// The cursor counts lines and bytes. Lines are what herdr-core's own reader takes (`hc file read`, one
// call, no program of ours launched, which matters on Windows where every launch is a process creation:
// hc-file.js). It refuses a file over 64 MB, and transcripts reach 541 MB, so a file it refuses is marked
// `big` and from then on read by byte range, which the system shell does (os-access.js): the one place a
// shell is still started for a transcript. Both ways keep both counts, so a file can change over from one
// to the other part way.
//
// A line too long to read in one piece is stepped over, counted and not handed on. Those found in real
// transcripts (up to 14 MB) are requests Claude Code kept with their images, which no mod shows; one of
// them must not stop everything after it from being read.

import { DataError, HostError } from "./errors.js";
import { completeLines } from "./hc-file.js";
import { READ_LIMIT_BYTES } from "./os-access.js";
import { eachPiece } from "./slices.js";
import { utf8Length } from "./text.js";

/** @import { OsHost } from "./os-types.js" */
/** @import { Clock } from "./slices.js" */

/**
 * What a read needs of a Host: the three ways to read a file, and the clock and pause that slicing wants.
 * @typedef {Pick<OsHost, "readLines" | "statFile" | "readFrom"> & Clock} ReaderHost
 */

/**
 * Where the lines of a read sit in the file: `lines[i]` is line `line + i` and starts at byte `offsets[i]`.
 * @typedef {object} Placed
 * @property {number} line
 * @property {readonly number[]} offsets
 */
/**
 * Where a read of an append-only file stands. A session's parse and each subagent's both carry one.
 * @typedef {object} Cursor
 * @property {number} offset bytes consumed, up to the end of the last complete line
 * @property {number} lines complete lines consumed
 * @property {boolean} big herdr-core refused the file as too large, so it is read by byte range
 */

export const CHUNK_BYTES = 4 * 1024 * 1024;

/** The file is not there. */
export class TranscriptGone extends DataError {}

/** The file has fewer lines than were read: it was replaced, and what was parsed of it is void. */
export class TranscriptRewritten extends DataError {}

/**
 * What is done with the lines of a read: they come with where they sit in the file, and a handler that has
 * what it was after answers `false`, which ends the read.
 * @typedef {(lines: string[], placed: Placed) => void | false} OnLines
 */

/**
 * Hands the complete lines of `text` to `onLines`, in pieces, moving the cursor past each. A piece is
 * cut after a line break, so it is whole lines. Parsing a read in one go could outrun the engine's time
 * limit, so a pause comes whenever a slice has used up its share (shared/slices.js).
 * @param {ReaderHost} host
 * @param {Cursor} cursor changed in place
 * @param {string} text complete lines, each ending in a break
 * @param {OnLines} onLines
 * @param {{ stopped: boolean }} signal set when `onLines` has had enough
 */
async function consume(host, cursor, text, onLines, signal) {
  await eachPiece(host, text, (piece) => {
    if (signal.stopped) return;
    // Not splitlines(): that also splits on characters that can sit inside a JSON string.
    const lines = piece.split("\n");
    lines.pop(); // the piece ends with a break, so what follows it is nothing
    // Each line's start is the sum of the lengths before it, which also gives the piece's length.
    const offsets = [];
    let at = cursor.offset;
    for (const line of lines) {
      offsets.push(at);
      at += utf8Length(line) + 1;
    }
    const verdict = onLines(lines, { line: cursor.lines + 1, offsets });
    cursor.offset = at;
    cursor.lines += lines.length;
    if (verdict === false) signal.stopped = true;
  });
}

/**
 * Moves the cursor past one line that is too long to read whole, by looking for its end in pieces.
 * @param {ReaderHost} host
 * @param {string} path
 * @param {Cursor} cursor changed in place
 * @returns {Promise<boolean>} false when the line has no end yet, and the cursor stays before it
 */
async function skipLine(host, path, cursor) {
  let at = cursor.offset;
  for (;;) {
    const text = await host.readFrom(path, at, READ_LIMIT_BYTES);
    const lineBreak = text.indexOf("\n");
    if (lineBreak >= 0) {
      cursor.offset = at + utf8Length(text.slice(0, lineBreak + 1));
      cursor.lines += 1;
      return true;
    }
    // A character cut at the end of the piece came back as a replacement: the next piece starts at it.
    const whole = text.replace(/\ufffd+$/u, "");
    if (whole === "") return false;
    at += utf8Length(whole);
  }
}

/**
 * Reads what was appended through herdr-core, from line `cursor.lines + 1`, until nothing more is there.
 * @param {ReaderHost} host
 * @param {string} path
 * @param {Cursor} cursor
 * @param {OnLines} onLines
 * @param {number} limit stop once the cursor has moved this many bytes
 * @param {{ stopped: boolean }} signal
 * @returns {Promise<void>}
 */
async function readByLines(host, path, cursor, onLines, limit, signal) {
  while (!cursor.big && cursor.offset < limit && !signal.stopped) {
    const answer = await host.readLines(path, cursor.lines + 1);
    if (answer.kind === "missing") throw new TranscriptGone(`${path} is gone`);
    if (answer.kind === "too-big") {
      cursor.big = true;
      return;
    }
    if (answer.kind === "long-line") {
      if (!(await skipLine(host, path, cursor))) return;
      continue;
    }
    if (answer.kind === "failed") throw new HostError(`reading ${path}: ${answer.message}`);
    if (answer.kind === "past-end") {
      if (answer.total < cursor.lines) throw new TranscriptRewritten(`${path} has fewer lines than were read`);
      return; // as many lines as were read: nothing new
    }
    const { lines, consumed } = completeLines(answer.text);
    if (lines.length === 0) return;
    await consume(host, cursor, consumed, onLines, signal);
    if (answer.last >= answer.total) return; // the end, perhaps with a last line not finished yet
  }
}

/**
 * Reads what was appended by byte range, for a file herdr-core will not read. A last line with no
 * line break yet is not read: it may still be being written.
 * @param {ReaderHost} host
 * @param {string} path
 * @param {Cursor} cursor
 * @param {OnLines} onLines
 * @param {number} limit stop once the cursor has moved this many bytes
 * @param {{ stopped: boolean }} signal
 * @returns {Promise<void>}
 */
async function readByBytes(host, path, cursor, onLines, limit, signal) {
  const stat = await host.statFile(path);
  if (stat === undefined) throw new TranscriptGone(`${path} is gone`);
  if (stat.size < cursor.offset) throw new TranscriptRewritten(`${path} is shorter than what was read`);
  let want = CHUNK_BYTES;
  while (cursor.offset < stat.size && cursor.offset < limit && !signal.stopped) {
    const text = await host.readFrom(path, cursor.offset, want);
    if (text.length === 0) return;
    const lastBreak = text.lastIndexOf("\n");
    if (lastBreak < 0) {
      if (cursor.offset + utf8Length(text) >= stat.size) return; // the end of the file, and its line is not finished
      if (want >= READ_LIMIT_BYTES) {
        if (!(await skipLine(host, path, cursor))) return;
        want = CHUNK_BYTES;
        continue;
      }
      want = Math.min(want * 2, READ_LIMIT_BYTES);
      continue;
    }
    want = CHUNK_BYTES;
    await consume(host, cursor, text.slice(0, lastBreak + 1), onLines, signal);
  }
}

/**
 * The complete lines written to a file since the cursor, in pieces, and the cursor moved past them. A
 * last line that has no line break yet is left for the next read.
 * @param {ReaderHost} host
 * @param {string} path
 * @param {Cursor} cursor changed in place; a file herdr-core refuses sets `big`
 * @param {OnLines} onLines say `false` to end the read once it has what it wanted
 * @param {number} [budget] bytes to read at most, rounded up to whole pieces
 * @returns {Promise<void>}
 * @throws {TranscriptGone} when the file is not there
 * @throws {TranscriptRewritten} when it has fewer lines (or bytes) than were already read
 */
export async function readAppended(host, path, cursor, onLines, budget = Number.POSITIVE_INFINITY) {
  const limit = cursor.offset + budget;
  const signal = { stopped: false };
  await readByLines(host, path, cursor, onLines, limit, signal);
  if (cursor.big) await readByBytes(host, path, cursor, onLines, limit, signal);
}
