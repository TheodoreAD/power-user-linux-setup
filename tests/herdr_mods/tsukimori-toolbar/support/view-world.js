// The views of tsukimori-toolbar under Node: see ../../support/view-world.js. This file says what is tsukimori-toolbar's own.
import { viewLoader } from "../../support/view-world.js";
export { byId, called, createCx, fire, idsOf, textOf } from "../../support/view-world.js";
/** @typedef {import("../../support/view-world.js").Node} Node */
/** @typedef {import("../../support/view-world.js").Cx} Cx */

/** Loads the mod's main.js. Call it after the fake world exists: the stand-in for `herdr` answers from it. */
export const loadMod = viewLoader({
  name: "tsukimori-toolbar",
  global: "__toolbar",
  stubs: new URL("./stubs/", import.meta.url),
});