// How often the panel reads again. Reading is not free (a transcript to stat, a process table, git), so
// the delay between two reads starts at the shortest the panel allows and doubles each time the answer
// is the same as the last, up to a ceiling; anything that changed, or anything the person did, starts it
// over. Nothing is read while the panel is hidden, which the caller decides.

/** The shortest wait between two reads of one thing. */
export const POLL_MIN_MS = 5000;

/** The longest wait: a session nobody is working in is looked at twice a minute. */
export const POLL_MAX_MS = 30_000;

/**
 * The wait after a read.
 * @param {number} current the wait before this read
 * @param {boolean} changed whether it found anything new
 * @param {number} [floor] the wait after a read that found something
 * @param {number} [ceiling]
 * @returns {number}
 */
export function nextPollDelay(current, changed, floor = POLL_MIN_MS, ceiling = POLL_MAX_MS) {
  if (changed) return floor;
  return Math.min(Math.max(current, floor) * 2, ceiling);
}
