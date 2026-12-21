// The views of tsukimori-sidebar under Node: see ../../support/view-world.js. This file says what is tsukimori-sidebar's own.
import { viewLoader } from "../../support/view-world.js";
export { byId, called, createCx, fire, idsOf, textOf } from "../../support/view-world.js";
/** @typedef {import("../../support/view-world.js").Node} Node */
/** @typedef {import("../../support/view-world.js").Cx} Cx */

/** Loads the mod's main.js. Call it after the fake world exists: the stand-in for `herdr` answers from it. */
export const loadMod = viewLoader({
  name: "tsukimori-sidebar",
  global: "__sidebar",
  stubs: new URL("./stubs/", import.meta.url),
  // What `inv herdr.install-mods` does when it deploys the mod: the shared spirit goes in beside the views.
  also: [{ from: new URL("../../../../config/herdr-app/shared/creature.js", import.meta.url), to: "views/creature.js" }],
});