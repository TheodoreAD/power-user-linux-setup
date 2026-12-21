// Copy of shared/json.js: edit the source, then run `inv herdr.sync-shared`

// What the port needs to treat parsed JSON the way the Python helper's dicts were treated.

/**
 * @param {unknown} value
 * @returns {value is Record<string, unknown>} an object that is not an array and not null
 */
export function isRecord(value) {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * Structural equality of two JSON values, like Python's `==` on dicts and lists: the order of an
 * object's keys does not matter, the order of an array does.
 * @param {unknown} a
 * @param {unknown} b
 * @returns {boolean}
 */
export function sameJson(a, b) {
  if (a === b) return true;
  if (Array.isArray(a)) {
    return Array.isArray(b) && a.length === b.length && a.every((item, i) => sameJson(item, b[i]));
  }
  if (isRecord(a) && isRecord(b)) {
    const keys = Object.keys(a);
    return (
      keys.length === Object.keys(b).length && keys.every((key) => Object.hasOwn(b, key) && sameJson(a[key], b[key]))
    );
  }
  return false;
}

/**
 * Python's `dict.get(key, default)`: the default only when the key is missing, not when it is null.
 * @param {Record<string, unknown>} object
 * @param {string} key
 * @param {unknown} fallback
 * @returns {unknown}
 */
export function getOr(object, key, fallback) {
  return Object.hasOwn(object, key) ? object[key] : fallback;
}
