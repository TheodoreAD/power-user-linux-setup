// A stand-in for Herdr's `herdr` module, for herdr-sessions' main.js. The test gives the view its commands
// itself, so whatever else it would ask of Herdr throws.

/** @returns {import("../../view-world.js").FakeApp} */
const fake = () => /** @type {never} */ (/** @type {Record<string, unknown>} */ (globalThis).__sessions);

/** @param {string} name */
const unasked = (name) => () => {
  throw new Error(`herdr.${name} was called`);
};

export const appHome = () => "/app";
export const checking = () => true; // so init starts no timer, no command loop and no host
export const closeOverlay = unasked("closeOverlay");
export const nextCommand = unasked("nextCommand");
export const notify = (/** @type {{ title: string }} */ note) => fake().notices.push(note.title);
export const openOverlay = unasked("openOverlay");
export const props = () => undefined;
export const run = unasked("run");
export const theme = () => ({});
