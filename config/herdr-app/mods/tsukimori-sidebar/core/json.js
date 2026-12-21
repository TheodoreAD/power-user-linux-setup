// What the mod needs to treat parsed JSON, and what Herdr's shared state and `hc` hand back, with care.

/**
 * @param {unknown} value
 * @returns {value is Record<string, unknown>} an object that is not an array and not null
 */
export function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * @param {unknown} value
 * @param {string} [fallback]
 * @returns {string} the text itself, else the fallback
 */
export function textOr(value, fallback = "") {
  return typeof value === "string" ? value : fallback;
}

/**
 * @param {unknown} value
 * @returns {string | null} the text when it is not empty, else null
 */
export function textOrNull(value) {
  return typeof value === "string" && value !== "" ? value : null;
}

/**
 * @param {unknown} value
 * @returns {string[]} the strings of a list, each once, in order; nothing when it is not a list
 */
export function uniqueStrings(value) {
  if (!Array.isArray(value)) return [];
  /** @type {string[]} */
  const found = [];
  for (const item of value) {
    if (typeof item === "string" && !found.includes(item)) found.push(item);
  }
  return found;
}

/**
 * @param {string} text JSON, maybe damaged
 * @returns {unknown} what it holds, or undefined when it does not parse
 */
export function parseJson(text) {
  try {
    return JSON.parse(text);
  } catch (error) {
    if (error instanceof SyntaxError) return undefined; // damaged saved state is treated as none
    throw error;
  }
}
