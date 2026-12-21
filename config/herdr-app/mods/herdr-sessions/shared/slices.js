// Copy of shared/slices.js: edit the source, then run `inv herdr.sync-shared`

// Doing a long job in short slices. Herdr's engine stops a script that runs for about half a second
// without a host call or a timer in between, and says nothing: the task simply never finishes, no
// error reaches a `catch`, and whatever was waiting on it waits for good (probed in the running app,
// 2026-12-21: a stretch of 300 ms went through, 600 ms did not; an already settled promise does not
// start a new slice, a timer or a host call does). Reading a transcript is such a job: a few megabytes
// of text to split and parse. So it is handed on in pieces, and the script pauses whenever it has used
// up its share of a slice. The same module serves every mod that parses text it did not write.

/** Characters handed on at a time. A piece of this size parses in a few tens of milliseconds. */
export const PIECE_CHARS = 64 * 1024;

/**
 * How long the script runs before it pauses. Far under the engine's limit, which is somewhere between
 * 300 and 600 ms, so that a piece that turns out slower than expected still lands inside it.
 */
export const SLICE_MS = 60;

/**
 * @typedef {object} Clock
 * @property {() => number} now epoch milliseconds
 * @property {() => Promise<void>} pause starts a new slice of script time: a timer or a host call, never
 *   an already settled promise
 */

/**
 * Hands `text` to `onPiece` in pieces of about `pieceChars` characters, each cut after a line break so a
 * line is never split between two, and pauses when a slice has used `sliceMs`. A line longer than a piece
 * is handed on whole. The pieces are the text, in order, with nothing added or left out.
 * @param {Clock} clock
 * @param {string} text
 * @param {(piece: string) => void} onPiece
 * @param {{ pieceChars?: number, sliceMs?: number }} [options]
 * @returns {Promise<void>}
 */
export async function eachPiece(clock, text, onPiece, options = {}) {
  const { pieceChars = PIECE_CHARS, sliceMs = SLICE_MS } = options;
  let sliceStart = clock.now();
  let from = 0;
  while (from < text.length) {
    const target = from + pieceChars;
    let end = text.length;
    if (target < text.length) {
      const lineBreak = text.indexOf("\n", target);
      if (lineBreak >= 0) end = lineBreak + 1;
    }
    onPiece(text.slice(from, end));
    from = end;
    if (from < text.length && clock.now() - sliceStart >= sliceMs) {
      await clock.pause();
      sliceStart = clock.now();
    }
  }
}
