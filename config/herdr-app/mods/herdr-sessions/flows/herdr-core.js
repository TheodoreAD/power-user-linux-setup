// What this mod asks herdr-core: the layout document, the terminals, a terminal's screen. The answers
// are checked as they come in, because a reply of another shape would otherwise fail somewhere far
// from here with an error about `undefined`.

import { SCREEN_LINES, screenText } from "../core/namer.js";
import { HostError } from "../shared/errors.js";
import { isRecord } from "../shared/json.js";

/** @import { Host } from "./host-type.js" */
/** @import { Terminal } from "../core/snapshot.js" */

/** @typedef {{ version?: unknown, value?: { spaces?: unknown } | null }} LayoutDoc herdr-core's layout document */

const GET_LAYOUT = { method: "doc.get", params: { name: "herdr-app" } };
const LIST_TERMINALS = { method: "terminal.list", params: {} };

/**
 * @param {unknown} reply
 * @returns {LayoutDoc}
 * @throws {HostError}
 */
function asLayout(reply) {
  if (!isRecord(reply)) throw new HostError(`herdr-core's layout was not an object: ${JSON.stringify(reply)}`);
  return reply;
}

/**
 * @param {unknown} reply
 * @returns {Terminal[]}
 * @throws {HostError}
 */
function asTerminals(reply) {
  if (!isRecord(reply) || !Array.isArray(reply.terminals)) {
    throw new HostError(`herdr-core's terminal list had no terminals: ${JSON.stringify(reply)}`);
  }
  return /** @type {Terminal[]} */ (reply.terminals);
}

/**
 * The layout and the terminals, asked together.
 * @param {Host} host
 * @returns {Promise<{ doc: LayoutDoc, terminals: Terminal[] }>}
 */
export async function readLayoutAndTerminals(host) {
  const [doc, listing] = await host.hcCall([GET_LAYOUT, LIST_TERMINALS]);
  return { doc: asLayout(doc), terminals: asTerminals(listing) };
}

/**
 * @param {Host} host
 * @returns {Promise<LayoutDoc>}
 */
export async function readLayout(host) {
  const [doc] = await host.hcCall([GET_LAYOUT]);
  return asLayout(doc);
}

/**
 * The latest text on a terminal's screen, without the lines that only draw boxes.
 * @param {Host} host
 * @param {string} terminal
 * @returns {Promise<string>}
 */
export async function readScreen(host, terminal) {
  const [screen] = await host.hcCall([{ method: "terminal.read", params: { terminal, lines: SCREEN_LINES } }]);
  return screenText(isRecord(screen) ? screen.text : "");
}
