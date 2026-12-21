// Which panel each space had open, brought back when the space is shown again.
//
// A choice is kept under two keys, because a space lost at a reboot comes back under a new id:
//   - by space: [container, stack, space id]
//   - by place: [container, stack, machine, folder], the folder of the space's first terminal, else the
//     space's own. This is the part Better Tabs lacked: Restore recreates a space from its folder.
// A space is looked up by id first and by place second. A space seen for the first time, that is not
// the one the mod started in, has its panel closed.
//
// The step is pure: it takes what Herdr shows now and answers with the commands to run and what to
// keep. The mod calls it on a timer; commands are queued by Herdr, so after asking for a restore it
// waits up to a second for the layout to show it before it records anything, or the panel that was
// still showing would overwrite the choice just restored.

import { isRecord } from "./json.js";

/** @import { Step } from "./layout-tree.js" */

/**
 * @typedef {object} MemoryTarget the panel the memory is about
 * @property {string} container the node that is shown or hidden
 * @property {string} stack the stack of panels inside it
 */

/** What is remembered when the layout does not say: the panel and stack Herdr's own layouts use. */
export const DEFAULT_MEMORY_TARGET = Object.freeze({ container: "panel", stack: "panel-body" });

/**
 * @param {unknown} raw `props.rememberPanels`: undefined or null for the default, false for no memory
 * @returns {{ target: MemoryTarget | undefined, problem: string | undefined }} the target (undefined for no
 *   memory), and what is wrong with the prop when it is not usable, in which case there is no memory
 */
export function parseRememberPanels(raw) {
  if (raw == null) return { target: DEFAULT_MEMORY_TARGET, problem: undefined };
  if (raw === false) return { target: undefined, problem: undefined };
  if (
    isRecord(raw) &&
    typeof raw.container === "string" &&
    typeof raw.stack === "string" &&
    raw.container &&
    raw.stack
  ) {
    return { target: { container: raw.container, stack: raw.stack }, problem: undefined };
  }
  return { target: undefined, problem: "rememberPanels must be { container, stack } or false" };
}

/** Remembered choices kept, newest last; a space closed for good would otherwise stay for ever. */
export const MAX_REMEMBERED = 400;
/** How long a restore is waited for, in ms. */
export const RESTORE_WAIT_MS = 1000;

/** @typedef {Record<string, string | null>} Panels the open panel (null: the panel was closed), by key */

/**
 * @typedef {object} MemoryState
 * @property {Panels} panels
 * @property {string | undefined} spaceKey the key of the space the last step saw; undefined before the first
 * @property {{ want: string | null, until: number } | undefined} pending a restore asked for, and its deadline
 */

/**
 * @typedef {object} Sight what Herdr shows now, for one step
 * @property {string} container the panel's container node
 * @property {string} stack its stack
 * @property {string} spaceId the shown space
 * @property {string | null} machine its machine, null for this computer
 * @property {string} folder where the space's new terminals start
 * @property {readonly { tab: string, cwd: string | null }[]} panes every pane
 * @property {readonly string[]} tabIds the shown space's tabs
 * @property {boolean} hidden whether the container is hidden
 * @property {string | undefined} active the stack's selected child
 * @property {readonly string[]} children the stack's children
 */

/**
 * @typedef {object} Outcome
 * @property {MemoryState} state
 * @property {Step[]} steps commands to run now
 * @property {boolean} changed whether `state.panels` changed and should be saved
 */

/** @returns {MemoryState} */
export function newMemory() {
  return { panels: {}, spaceKey: undefined, pending: undefined };
}

/**
 * @param {string | null | undefined} text what was saved, which may be anything
 * @returns {Panels} the saved choices; an entry that is not a panel's id or null is dropped
 */
export function parsePanels(text) {
  if (typeof text !== "string") return {};
  /** @type {unknown} */
  let parsed;
  try {
    parsed = JSON.parse(text);
  } catch (error) {
    if (error instanceof SyntaxError) return {}; // a half-written save is no memory, not an error
    throw error;
  }
  if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) return {};
  /** @type {Panels} */
  const panels = {};
  for (const [key, value] of Object.entries(parsed)) {
    if (typeof value === "string" || value === null) panels[key] = value;
  }
  return panels;
}

/**
 * @param {Sight} sight
 * @returns {string} the key of the space itself
 */
export function spaceKeyOf(sight) {
  return JSON.stringify([sight.container, sight.stack, sight.spaceId]);
}

/**
 * @param {Sight} sight
 * @returns {string | undefined} the key of the space's place, when it has a folder
 */
export function placeKeyOf(sight) {
  const tabs = new Set(sight.tabIds);
  const folder = sight.panes.find((pane) => tabs.has(pane.tab) && pane.cwd)?.cwd || sight.folder;
  return folder ? JSON.stringify([sight.container, sight.stack, sight.machine, folder]) : undefined;
}

/**
 * @param {Panels} panels
 * @param {string[]} keys the keys to write, with the value
 * @param {string | null} value
 * @returns {Panels} a copy with each key written last, so the oldest go first once there are too many
 */
function remember(panels, keys, value) {
  const next = { ...panels };
  for (const key of keys) {
    delete next[key];
    next[key] = value;
  }
  const all = Object.keys(next);
  for (const key of all.slice(0, Math.max(0, all.length - MAX_REMEMBERED))) delete next[key];
  return next;
}

/**
 * One look at the layout.
 * @param {MemoryState} state
 * @param {Sight} sight
 * @param {number} now epoch ms
 * @returns {Outcome}
 */
export function stepMemory(state, sight, now) {
  const key = spaceKeyOf(sight);
  const place = placeKeyOf(sight);
  const showing = sight.hidden ? null : (sight.active ?? null);
  let { pending } = state;
  /** @type {string | undefined} */
  let spaceKey = state.spaceKey;

  if (key !== spaceKey) {
    const first = spaceKey === undefined;
    spaceKey = key;
    pending = undefined;
    const known = Object.hasOwn(state.panels, key)
      ? key
      : place !== undefined && Object.hasOwn(state.panels, place)
        ? place
        : undefined;
    // The space the mod started in keeps what is on show when nothing is known of it.
    if (!(first && known === undefined)) {
      const stored = known === undefined ? undefined : state.panels[known];
      const want = stored !== undefined && stored !== null && sight.children.includes(stored) ? stored : null;
      if (want !== showing) {
        /** @type {Step[]} */
        const steps =
          want === null
            ? [{ name: "layout.hide", args: { id: sight.container } }]
            : [
                { name: "layout.select", args: { stack: sight.stack, child: want } },
                { name: "layout.show", args: { id: sight.container } },
              ];
        return {
          state: { panels: state.panels, spaceKey, pending: { want, until: now + RESTORE_WAIT_MS } },
          steps,
          changed: false,
        };
      }
    }
  }

  if (pending !== undefined) {
    if (pending.want !== showing && now < pending.until)
      return { state: { ...state, spaceKey, pending }, steps: [], changed: false };
    pending = undefined;
  }
  // The place follows the space last shown there, so two spaces in one folder do not pin the first's choice.
  const keys = place === undefined ? [key] : [key, place];
  if (keys.every((each) => state.panels[each] === showing)) {
    return { state: { ...state, spaceKey, pending }, steps: [], changed: false };
  }
  return {
    state: { panels: remember(state.panels, keys, showing), spaceKey, pending },
    steps: [],
    changed: true,
  };
}
