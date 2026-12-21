// A stand-in for Herdr's `herdr` module, written into a copy of the mod's node_modules by
// support/load-mod.js. Every function answers from the fake world a test put in `globalThis.__toolbar`
// (support/fake-host.js's createFakeHost), so host.js, the one file that imports this, is run for real.

/** @returns {ReturnType<typeof import("../../fake-host.js").createFakeHost>} */
const fake = () => /** @type {never} */ (/** @type {Record<string, unknown>} */ (globalThis).__toolbar);

export const appHome = () => fake().host.appHome();
export const checking = () => fake().host.checking();
export const closeOverlay = (/** @type {string} */ id) => fake().host.closeOverlay(id);
export const layout = () => fake().host.layout();
export const nextCommand = () => fake().host.nextCommand();
export const notify = (/** @type {{ title: string, body: string, level: "info" | "warning" | "error" }} */ note) => fake().host.notify(note);
export const openOverlay = (/** @type {never} */ spec) => fake().host.openOverlay(spec);
export const panes = () => fake().host.panes();
export const props = () => fake().host.props();
export const readTextFile = (/** @type {string} */ path) => fake().host.readText(path);
export const run = (/** @type {string} */ name, /** @type {Record<string, unknown>} */ args) => fake().host.run(name, args);
export const setShared = (/** @type {string} */ key, /** @type {unknown} */ value) => fake().host.setShared(key, value);
export const settings = () => ({ zoom: fake().host.zoom() });
export const shared = (/** @type {string} */ key) => (key === "layout" ? fake().host.layoutName() : fake().host.shared(key));
export const spaces = () => fake().host.spaces();
export const theme = () => fake().host.theme();
export const window = () => fake().host.window();
