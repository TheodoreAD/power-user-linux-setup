// Scrolling the shown space into view. Once per change of the shown space, as from a key: its group (its
// row, then its tabs and agents) is scrolled into view, as little as the host can manage. A change that
// follows a press in the list does not scroll, since the person is already looking at it. A shown space
// that is not listed (it is in a folded machine) waits until it is.

/** A shown-space change this soon after a press in the list came from that press, in ms. */
export const CLICK_WINDOW_MS = 1000;

/** @typedef {Readonly<{ lastShown: string | null | undefined, revealing: boolean }>} RevealState */

/** @type {RevealState} */
export const FIRST_LOOK = Object.freeze({ lastShown: undefined, revealing: false });

/**
 * @typedef {object} Look
 * @property {string | null} shown the id of the shown space, null when there is none
 * @property {number} now epoch ms
 * @property {number} clickedAt epoch ms of the last press in the list; -Infinity before any
 * @property {number | null} at the index of the shown space's group among the list's children, null when it is not listed
 */

/**
 * @param {RevealState} state
 * @param {Look} look
 * @returns {{ state: RevealState, scrollTo: number | null }}
 */
export function stepReveal(state, { shown, now, clickedAt, at }) {
  let { lastShown, revealing } = state;
  if (shown !== lastShown) {
    lastShown = shown;
    revealing = shown !== null && now - clickedAt > CLICK_WINDOW_MS;
  }
  if (!revealing || at === null || at < 0) return { state: { lastShown, revealing }, scrollTo: null };
  return { state: { lastShown, revealing: false }, scrollTo: at };
}
