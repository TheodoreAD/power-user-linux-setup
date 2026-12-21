// What the mod needs to treat parsed JSON, and what Herdr's shared state hands back, with care.

/**
 * @param {unknown} value
 * @returns {value is Record<string, unknown>} an object that is not an array and not null
 */
export function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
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
