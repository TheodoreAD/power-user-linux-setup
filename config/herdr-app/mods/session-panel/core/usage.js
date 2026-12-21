// Tokens, and what they cost at the API's list prices. A record of a model call carries its usage, and
// one call writes a record per block of its answer, each repeating the same usage, so what was counted
// is remembered by the message's id.

import { isRecord } from "../shared/json.js";
import { asRecord, isInteger, numeric, pyStr, truthy } from "./python.js";

/** @import { Json, Tokens } from "./types.js" */

// Our name for each token count, and Claude Code's.
export const TOKENS = /** @type {const} */ ({
  in: "input_tokens",
  write: "cache_creation_input_tokens",
  read: "cache_read_input_tokens",
  out: "output_tokens",
});
const COUNT_NAMES = /** @type {const} */ (["in", "write", "read", "out"]);

// USD per million tokens: input, cache read, output, from the API's pricing page on 2026-12-20. A
// model is matched by the start of its id, so the longer names come first.
/** @type {readonly (readonly [string, readonly [number, number, number]])[]} */
const PRICES = [
  ["claude-fable-5-2", [8, 0.2, 40]],
  ["claude-fable-5-1", [10, 0.25, 50]],
  ["claude-fable-5", [10, 1, 50]],
  ["claude-mythos-5-2", [8, 0.2, 40]],
  ["claude-mythos-5", [10, 1, 50]],
  ["claude-opus-5-5", [4, 0.2, 20]],
  ["claude-opus-5", [5, 0.5, 25]],
  ["claude-opus-4", [5, 0.5, 25]],
  ["claude-sonnet-5-5", [2, 0.1, 10]],
  ["claude-sonnet-5", [2, 0.2, 10]],
  ["claude-sonnet-4", [3, 0.3, 15]],
  ["claude-haiku-5-5", [0.1, 0.01, 0.5]],
  ["claude-haiku-4", [1, 0.1, 5]],
];
const HAIKU_LONG_PROMPT = 100_000; // tokens past which Haiku 5.5 costs five times as much

/** @returns {Tokens} */
export function noTokens() {
  return { in: 0, write: 0, read: 0, out: 0, usd: 0 };
}

/**
 * @param {Tokens} into changed in place
 * @param {Tokens} more
 * @returns {Tokens} `into`
 */
export function addTokens(into, more) {
  for (const name of COUNT_NAMES) into[name] += more[name];
  into.usd += more.usd;
  return into;
}

/**
 * The token counts alone, without the cost worked out from them.
 * @param {Tokens} tokens
 * @returns {{ in: number, write: number, read: number, out: number }}
 */
export function counts(tokens) {
  return { in: tokens.in, write: tokens.write, read: tokens.read, out: tokens.out };
}

/**
 * What a model call costs at the API's list prices, in USD. A subscription is not billed this way; it
 * is the best single measure of how much a call used, since output, cache writes, cache reads and the
 * model all weigh differently.
 * @param {string} model
 * @param {Json} usage
 * @returns {number}
 */
export function listPrice(model, usage) {
  let known = PRICES.find(([name]) => model.startsWith(name));
  if (known === undefined) {
    const family = ["fable", "mythos", "opus", "haiku"].find((one) => model.includes(one)) ?? "sonnet";
    known = PRICES.find(([name]) => name.includes(family));
  }
  const [name, prices] = known ?? ["", [0, 0, 0]];
  let [uncached, cached, out] = prices;
  const fresh = numeric(usage[TOKENS.in]);
  const wrote = numeric(usage[TOKENS.write]);
  const read = numeric(usage[TOKENS.read]);
  if (name === "claude-haiku-5-5" && fresh + wrote + read > HAIKU_LONG_PROMPT) {
    [uncached, cached, out] = [uncached * 5, cached * 5, out * 5];
  }
  const hour = numeric(asRecord(usage.cache_creation).ephemeral_1h_input_tokens);
  // A cache write costs 1.25 times the input price when it lasts 5 minutes and twice when an hour.
  const written = (wrote - hour) * 1.25 + hour * 2;
  return ((fresh + written) * uncached + read * cached + numeric(usage[TOKENS.out]) * out) / 1_000_000;
}

/**
 * Adds an assistant record's tokens to `into`. `counted` keeps the messages already added.
 * @param {Record<string, number>} counted changed in place
 * @param {Tokens} into changed in place
 * @param {Json} record
 */
export function countUsage(counted, into, record) {
  const message = asRecord(record.message);
  const usage = message.usage;
  const key = message.id;
  if (!isRecord(usage) || !truthy(key) || Object.hasOwn(counted, pyStr(key))) return;
  counted[pyStr(key)] = 1;
  for (const name of COUNT_NAMES) {
    const value = usage[TOKENS[name]];
    if (isInteger(value)) into[name] += numeric(value);
  }
  into.usd += listPrice(pyStr(truthy(message.model) ? message.model : ""), usage);
}
