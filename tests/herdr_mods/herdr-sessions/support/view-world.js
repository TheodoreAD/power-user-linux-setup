// The view of herdr-sessions under Node: see ../../support/view-world.js. This file says what is its own.
import { viewLoader } from "../../support/view-world.js";
export { createCx } from "../../support/view-world.js";

/**
 * @typedef {object} FakeApp what the stand-in for `herdr` answers from
 * @property {{ recall: (key: string) => string | null, keep: (key: string, value: string) => void }} host
 * @property {{ now: number }} world
 * @property {string[]} warnings
 * @property {string[]} notices the titles of what the person was told, in order
 */

/** @returns {FakeApp} with automatic naming off, which a save would start */
export function createFakeApp() {
  return { host: { recall: () => "1", keep: () => {} }, world: { now: 0 }, warnings: [], notices: [] };
}

/** Loads the mod's main.js. Call it after the fake app exists. */
export const loadMod = viewLoader({
  name: "herdr-sessions",
  global: "__sessions",
  stubs: new URL("./stubs/", import.meta.url),
  also: [{ from: new URL("./stubs/host.js", import.meta.url), to: "host.js" }],
});
