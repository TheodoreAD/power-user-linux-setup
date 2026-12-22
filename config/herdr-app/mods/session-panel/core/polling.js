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

/** How long a read may be in flight before it is taken as lost. A script the engine ends mid-read (it allows
 * about half a second without a pause, and says nothing) never answers, so nothing else would end the wait. */
export const LOST_READ_MS = 60_000;

/**
 * Whether a read that began at `since` has been out so long that no answer is coming.
 * @param {number} since when it began, or 0 when none is in flight
 * @param {number} now
 * @param {number} [lostAfter]
 * @returns {boolean}
 */
export function isLostRead(since, now, lostAfter = LOST_READ_MS) {
  return since > 0 && now - since >= lostAfter;
}
