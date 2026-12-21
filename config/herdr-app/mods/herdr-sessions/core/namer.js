// Which Herdr tabs are due a new name, and what to ask a model about them. Claude Code titles a session
// once, from its first prompt, so a long session keeps that name; this decides when a session has
// moved enough to be named again, and tidies what a model answers. No clock and no I/O: the time
// comes in as a parameter, and what a model is run with is the caller's.

import { asMilliseconds } from "../shared/iso-time.js";
import { isRecord } from "../shared/json.js";
import { descendsFrom } from "../shared/process-tree.js";
import { lengthOf, splitTextLines, splitWords, squeeze, stripChars, stripSpace } from "../shared/text.js";
import { paneEntries } from "./snapshot.js";

/** @import { Turn } from "./transcript.js" */
/** @import { Terminal } from "./snapshot.js" */

const MOVED_TURNS = 2; // turns that counted, to look at a session again straight away
const QUIET_MS = 20 * 60 * 1000; // one waits this long after the last look
const FIRST_TURNS = 2; // a session with fewer is still about what it opened with
export const PER_RUN = 3;
const SHOWN_TURNS = 6; // that counted
const MOST_TURNS = 14; // shown in all, short ones included
const ASKED_CHARS = 40; // a prompt this long counts
const BUSY_CALLS = 3; // as does a short one that set off this many tool calls
export const MAX_NAME = 48;
export const SCREEN_LINES = 120;
const SCREEN_CHARS = 3000;
export const CLAUDE = "claude-code";
const AGENT_NAMES = new Set(["claude", "claude code", "codex", "copilot", "gemini", "antigravity", "opencode"]);
export const INSTRUCTION =
  "You name a coding session for a narrow sidebar. Reply with the name only: at most five words, " +
  "no quotes, no full stop. Say what the recent work is about, the latest counting most. If the " +
  "current name still says that, reply with it unchanged.";

/**
 * @typedef {object} Kept what is remembered of a session between looks (all instants in milliseconds)
 * @property {string | null} [name] the name this mod last gave its tab
 * @property {number} [checked] when it was last looked at
 * @property {number} [seen] the time of its latest turn then
 * @property {number} [mtime] the transcript's modification time then
 * @property {number} [turn] Herdr's count of the session's turns then, for a session read off the screen
 */

/**
 * @typedef {object} NamingSession
 * @property {Turn[]} turns
 * @property {string} [recap]
 * @property {string} [screen]
 */

/**
 * @typedef {object} Candidate a tab with an agent in it
 * @property {string | null} tab
 * @property {string} name
 * @property {string} title
 * @property {string} app
 * @property {string} terminal
 * @property {number} turn
 * @property {string} session
 */

/**
 * A terminal title without the status glyph in front of it.
 * @param {string | null | undefined} title
 * @returns {string}
 */
export function cleanTitle(title) {
  return stripSpace((title ?? "").replace(/^[^\p{L}\p{N}_([~/]+/u, ""));
}

/**
 * Whether a turn says something about the work.
 * @param {Turn} turn
 * @returns {boolean}
 */
export function counted(turn) {
  return lengthOf(turn.prompt) >= ASKED_CHARS || turn.calls >= BUSY_CALLS;
}

/**
 * @param {Kept | undefined} kept
 * @returns {boolean} whether nothing is remembered
 */
function isBlank(kept) {
  return kept === undefined || Object.keys(kept).length === 0;
}

/**
 * Whether a session has moved enough since it was last looked at.
 * @param {{ turns: readonly Turn[] }} session
 * @param {Kept | undefined} kept
 * @param {number} now epoch milliseconds
 * @returns {boolean}
 */
export function due(session, kept, now) {
  if (kept === undefined || isBlank(kept)) return session.turns.length >= FIRST_TURNS && session.turns.some(counted);
  const seen = kept.seen ?? 0;
  const moved = session.turns.filter((turn) => turn.at > seen && counted(turn)).length;
  return moved >= MOVED_TURNS || (moved > 0 && now - (kept.checked ?? 0) >= QUIET_MS);
}

/**
 * The same for a session known only by Herdr's count of its turns.
 * @param {number} turn
 * @param {Kept | undefined} kept
 * @param {number} now epoch milliseconds
 * @returns {boolean}
 */
export function screenDue(turn, kept, now) {
  if (kept === undefined || isBlank(kept)) return turn >= FIRST_TURNS;
  const moved = turn - (kept.turn ?? 0);
  return moved >= MOVED_TURNS || (moved > 0 && now - (kept.checked ?? 0) >= QUIET_MS);
}

/**
 * The latest turns, reaching back until enough of them counted.
 * @param {readonly Turn[]} turns
 * @returns {Turn[]}
 */
export function recent(turns) {
  let start = turns.length;
  let found = 0;
  while (start > 0 && found < SHOWN_TURNS && turns.length - start < MOST_TURNS) {
    start -= 1;
    const turn = turns[start];
    if (turn && counted(turn)) found += 1;
  }
  return turns.slice(start);
}

/**
 * Whether a tab's name was set by a program: nobody's typed name is replaced.
 * @param {string} name
 * @param {string | null | undefined} title
 * @param {Kept | undefined} kept
 * @returns {boolean}
 */
export function replaceable(name, title, kept) {
  return name === "" || name === cleanTitle(title) || name === kept?.name || AGENT_NAMES.has(name.toLowerCase());
}

/**
 * @param {readonly Terminal[]} items
 * @param {(item: Terminal) => number} key
 * @returns {Terminal | undefined} the first with the largest key, as Python's `max`
 */
function firstLargest(items, key) {
  /** @type {Terminal | undefined} */
  let best;
  for (const item of items) if (best === undefined || key(item) > key(best)) best = item;
  return best;
}

/**
 * Each tab with an agent in it, with the session that was active last.
 * @param {{ value?: { spaces?: unknown } | null }} doc herdr-core's layout document
 * @param {readonly Terminal[]} terminals
 * @param {readonly { pid: number | string, sessionId: string, updatedAt?: number | null }[]} claude running Claude Code sessions
 * @param {ReadonlyMap<number, number>} parents the process table
 * @returns {Candidate[]}
 */
export function candidates(doc, terminals, claude, parents) {
  /** @type {Candidate[]} */
  const found = [];
  const live = new Map(terminals.filter((t) => t.state === "live").map((t) => [t.address, t]));
  const spaces = doc.value?.spaces;
  for (const space of Array.isArray(spaces) ? spaces : []) {
    for (const tab of isRecord(space) && Array.isArray(space.tabs) ? space.tabs : []) {
      if (!isRecord(tab)) continue;
      /** @type {Terminal[]} */
      const agents = [];
      for (const pane of paneEntries(isRecord(tab.root) ? tab.root : {})) {
        const address = pane.content.terminal;
        const terminal = typeof address === "string" ? live.get(address) : undefined;
        if (terminal?.status?.app) agents.push(terminal);
      }
      const terminal = firstLargest(agents, (t) => t.status_ms ?? 0);
      const app = terminal?.status?.app;
      if (terminal === undefined || !app) continue;
      /** @type {Candidate} */
      const row = {
        tab: typeof tab.id === "string" ? tab.id : null,
        name: typeof tab.name === "string" ? tab.name : "",
        title: terminal.title ?? "",
        app,
        terminal: terminal.address,
        turn: Number(terminal.turn ?? 0),
        session: `terminal:${terminal.address}`,
      };
      if (app === CLAUDE) {
        const pid = terminal.pid;
        const mine = claude.filter((s) => pid && descendsFrom(Number(s.pid), Number(pid), parents));
        const latest = mine.reduce((best, s) => ((s.updatedAt ?? 0) > (best.updatedAt ?? 0) ? s : best), mine[0]);
        if (!latest) continue;
        row.session = latest.sessionId;
      }
      found.push(row);
    }
  }
  return found;
}
/**
 * What the model is asked.
 * @param {string} current the tab's name now, or an empty string
 * @param {NamingSession} session
 * @returns {string}
 */
export function question(current, session) {
  const lines = [`Current name: ${current === "" ? "(none)" : current}`];
  if (session.screen) {
    lines.push("What is on the agent's screen now:", session.screen);
  } else {
    lines.push("Recent turns, oldest first:");
    for (const turn of recent(session.turns)) {
      const outcome = turn.reply ? ` | came of it: ${turn.reply}` : "";
      lines.push(`- asked: ${turn.prompt}${outcome}`);
    }
  }
  if (session.recap) lines.push(`Latest recap: ${session.recap}`);
  return lines.join("\n");
}

/**
 * The model's reply as a tab name.
 * @param {string} reply
 * @returns {string | undefined} undefined when it is not a name
 */
export function tidy(reply) {
  const name = stripChars(squeeze(reply), "\"'`*. ");
  return name !== "" && lengthOf(name) <= MAX_NAME && splitWords(name).length <= 8 ? name : undefined;
}

/**
 * The latest text on a terminal's screen, without the lines that only draw boxes.
 * @param {unknown} text what herdr-core's `terminal.read` answered
 * @returns {string}
 */
export function screenText(text) {
  const lines = splitTextLines(typeof text === "string" ? text : "").map(stripSpace);
  const words = lines.filter((line) => /[\p{L}\p{N}]/u.test(line)).join("\n");
  return Array.from(words).slice(-SCREEN_CHARS).join("");
}

/**
 * What the namer remembers, from the text of its file: an object of kept records by session, where a
 * time the Python helper wrote in seconds is read as milliseconds.
 * @param {string | null} text the file, or null when there is none
 * @returns {Record<string, Kept>} nothing when the file is missing or is not an object
 */
export function parseNameState(text) {
  if (text === null) return {};
  /** @type {unknown} */
  let found;
  try {
    found = JSON.parse(text);
  } catch (error) {
    if (error instanceof SyntaxError) return {}; // a damaged file is a fresh start, as it was
    throw error;
  }
  if (!isRecord(found)) return {};
  /** @type {Record<string, Kept>} */
  const state = {};
  for (const [session, record] of Object.entries(found)) {
    if (!isRecord(record)) continue;
    /** @type {Kept} */
    const kept = {};
    const name = record.name;
    if (typeof name === "string") kept.name = name;
    else if (name === null) kept.name = null;
    for (const key of /** @type {const} */ (["seen", "checked", "mtime"])) {
      const value = record[key];
      if (typeof value === "number") kept[key] = asMilliseconds(value);
    }
    if (typeof record.turn === "number") kept.turn = record.turn;
    state[session] = kept;
  }
  return state;
}
