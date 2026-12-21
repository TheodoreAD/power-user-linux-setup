// Herdr's terminals (`terminals()`), which are a bag of fields with no declared shape, checked once into
// the few facts the agent list needs, and the sub-agent tree they make: an agent that started other
// agents has them as live children, drawn beneath it.

import { isRecord, textOrNull } from "./json.js";

/**
 * @typedef {object} ProgramFacts how a terminal shows, from the app's program table
 * @property {string | null} name "Claude Code", "zsh"
 * @property {string | null} key the table's key, "claude", "nvim", "shell"
 * @property {string | null} icon a path in the app folder
 * @property {boolean} tint true when the icon is a one-colour glyph, false for a picture
 * @property {boolean} agent true when the program is an agent
 * @property {boolean} shell true when the program is a shell
 */

/**
 * @typedef {object} TerminalFacts
 * @property {string} address
 * @property {string | null} parent the address of the agent that started it
 * @property {boolean} live
 * @property {string | null} name
 * @property {string | null} template
 * @property {ProgramFacts | null} program
 * @property {string | null} status "working", "blocked", "done", "idle", "error"; null for a plain terminal
 */

/**
 * @param {unknown} raw a program record
 * @returns {ProgramFacts | null}
 */
export function parseProgram(raw) {
  if (!isRecord(raw)) return null;
  return {
    name: textOrNull(raw.name),
    key: textOrNull(raw.key),
    icon: textOrNull(raw.icon),
    tint: raw.tint === true,
    agent: raw.agent === true,
    shell: raw.shell === true,
  };
}

/**
 * @param {readonly unknown[]} raw what `terminals()` returned
 * @returns {TerminalFacts[]} the entries that have an address
 */
export function parseTerminals(raw) {
  /** @type {TerminalFacts[]} */
  const found = [];
  for (const item of raw) {
    if (!isRecord(item) || typeof item.address !== "string") continue;
    found.push({
      address: item.address,
      parent: textOrNull(item.parent),
      live: item.state === "live",
      name: textOrNull(item.name),
      template: textOrNull(item.template),
      program: parseProgram(item.program),
      status: textOrNull(item.status),
    });
  }
  return found;
}

/**
 * @param {readonly TerminalFacts[]} terminals
 * @returns {Map<string, TerminalFacts[]>} the live sub-agents of each parent address
 */
export function liveChildren(terminals) {
  /** @type {Map<string, TerminalFacts[]>} */
  const map = new Map();
  for (const terminal of terminals) {
    if (!terminal.live || terminal.parent === null) continue;
    const list = map.get(terminal.parent) ?? [];
    list.push(terminal);
    map.set(terminal.parent, list);
  }
  return map;
}

/** @typedef {{ t: TerminalFacts, lines: ("├" | "└" | "│" | "")[] }} SubAgent a sub-agent with the tree lines in front of it */

/**
 * @param {ReadonlyMap<string, readonly TerminalFacts[]>} children
 * @param {string} address
 * @param {readonly ("├" | "└" | "│" | "")[]} [lead]
 * @param {ReadonlySet<string>} [above] the addresses already on the way down, which a damaged parent
 *   chain that loops back must not enter again
 * @returns {SubAgent[]} the live sub-agents of `address`, depth first
 */
export function subAgents(children, address, lead = [], above = new Set()) {
  const kids = (children.get(address) ?? []).filter((kid) => !above.has(kid.address) && kid.address !== address);
  const path = new Set([...above, address]);
  return kids.flatMap((kid, i) => {
    const last = i === kids.length - 1;
    return [
      { t: kid, lines: [...lead, last ? "└" : "├"] },
      ...subAgents(children, kid.address, [...lead, last ? "" : "│"], path),
    ];
  });
}
