// Reads a Claude Code session out of its transcript, for naming its tab. A transcript runs to hundreds of
// megabytes, so it is read as it grows (shared/append-reader.js: a line cursor through herdr-core's own
// reader, a byte range through the shell only for a file it refuses), and what the namer wants is kept as
// it goes: whether the person ever named the session, and the newest lines to parse for the turns. A look
// at a transcript that has not changed is one call and reads nothing.

import { createParser, mentionsRename } from "../core/transcript.js";
import { readAppended, TranscriptRewritten } from "../shared/append-reader.js";
import { eachPiece } from "../shared/slices.js";
import { utf8Length } from "../shared/text.js";

/** @import { Cursor, ReaderHost } from "../shared/append-reader.js" */
/** @import { Host } from "./host-type.js" */
/** @import { Turn } from "../core/transcript.js" */

export const TAIL_BYTES = 2_000_000;
export const ENOUGH_TURNS = 14; // fewer than this in the tail, and the whole file is read

/**
 * What is known of a transcript between looks. A file only grows, so what was read is never read again,
 * and once named it stays named.
 * @typedef {object} ReadState
 * @property {Cursor} cursor how far the file has been read
 * @property {boolean} named whether its person named the session with `/rename`
 * @property {{ line: string, start: number }[]} tail the newest lines, each with the byte it starts at,
 *   while the whole file is not parsed
 * @property {boolean} dropped whether older lines were let go from the tail
 * @property {ReturnType<typeof createParser> | null} whole the parse of the whole file, once the tail
 *   proved too short (and then no tail is kept)
 */

/**
 * @typedef {object} ClaudeSession
 * @property {Turn[]} turns
 * @property {string} recap
 * @property {boolean} renamed whether its person named it with `/rename`
 * @property {number} lines how many lines the file had when it was read: what says it has not changed
 */

/**
 * @returns {ReadState}
 */
export function newReadState() {
  return { cursor: { offset: 0, lines: 0, big: false }, named: false, tail: [], dropped: false, whole: null };
}

/**
 * What the reading of a file needs of the host: its three readers, and the clock and pause slicing wants
 * (this mod's host calls the pause `sleep`).
 * @param {Host} host
 * @returns {ReaderHost}
 */
function readerOf(host) {
  return {
    readLines: (path, fromLine) => host.readLines(path, fromLine),
    statFile: (path) => host.statFile(path),
    readFrom: (path, offset, count) => host.readFrom(path, offset, count),
    now: () => host.now(),
    pause: () => host.sleep(0),
  };
}

/**
 * Reads what was appended since the last look into the state.
 * @param {ReaderHost} reader
 * @param {string} path
 * @param {ReadState} state changed in place
 * @param {number} tailBytes
 * @returns {Promise<void>}
 */
async function advance(reader, path, state, tailBytes) {
  await readAppended(reader, path, state.cursor, (lines, placed) => {
    if (!state.named && lines.some(mentionsRename)) state.named = true;
    if (state.whole !== null) {
      state.whole.feed(lines);
      return;
    }
    lines.forEach((line, i) => {
      state.tail.push({ line, start: placed.offsets[i] ?? 0 });
    });
    const last = lines.at(-1);
    if (last === undefined) return;
    // A line stays while it starts within the last `tailBytes` of what has been read.
    const end = (placed.offsets.at(-1) ?? 0) + utf8Length(last) + 1;
    let drop = 0;
    while (drop < state.tail.length && end - (state.tail[drop]?.start ?? end) > tailBytes) drop += 1;
    if (drop > 0) {
      state.tail = state.tail.slice(drop);
      state.dropped = true;
    }
  });
}

/**
 * The turns in the lines held, parsed in slices.
 * @param {ReaderHost} reader
 * @param {ReadState} state
 * @returns {Promise<ReturnType<ReturnType<typeof createParser>["result"]>>}
 */
async function parseTail(reader, state) {
  const parser = createParser();
  const text = state.tail.map((held) => `${held.line}\n`).join("");
  await eachPiece(reader, text, (piece) => {
    const lines = piece.split("\n");
    lines.pop(); // the piece ends with a break
    parser.feed(lines);
  });
  return parser.result();
}

/**
 * @param {ReaderHost} reader
 * @param {ReadState} state
 * @returns {Promise<ReturnType<ReturnType<typeof createParser>["result"]>>} what the state holds: the
 *   whole file's parse when there is one, else the tail's
 */
async function turnsOf(reader, state) {
  return state.whole === null ? await parseTail(reader, state) : state.whole.result();
}

/**
 * A Claude Code session's turns, its latest recap, and whether its person named it. The latest turns
 * come from the newest `tailBytes` of the file; only when they are too few (a long turn can fill the
 * tail with tool output) is the whole file parsed, and from then on it is kept parsed.
 * @param {Host} host
 * @param {string} path
 * @param {{ tailBytes?: number, enoughTurns?: number, state?: ReadState }} [options] `state` is what the
 *   last look left, changed in place
 * @returns {Promise<ClaudeSession>}
 * @throws {import("../shared/append-reader.js").TranscriptGone} when the file is gone
 * @throws {import("../shared/errors.js").DataError} when it has a line past the read limit
 */
export async function readClaudeSession(host, path, options = {}) {
  const { tailBytes = TAIL_BYTES, enoughTurns = ENOUGH_TURNS } = options;
  const state = options.state ?? newReadState();
  const reader = readerOf(host);
  try {
    await advance(reader, path, state, tailBytes);
  } catch (error) {
    if (!(error instanceof TranscriptRewritten)) throw error;
    Object.assign(state, newReadState()); // replaced by a shorter file: read again from its start
    await advance(reader, path, state, tailBytes);
  }
  const parsed = await turnsOf(reader, state);
  if (state.whole === null && parsed.turns.length < enoughTurns && state.dropped) {
    // Too few turns in the tail: parse the whole file, once, and keep it parsed.
    const whole = createParser();
    Object.assign(state, { ...newReadState(), named: state.named, whole });
    await advance(reader, path, state, tailBytes);
    return { ...whole.result(), renamed: state.named, lines: state.cursor.lines };
  }
  return { turns: parsed.turns, recap: parsed.recap, renamed: state.named, lines: state.cursor.lines };
}
