// A stand-in for Herdr's `herdr` module, written into a copy of the mod's node_modules by
// support/view-world.js. Every function answers from the fake world a test put in `globalThis.__sidebar`
// (support/fake-host.js's createFakeHost), so host.js, the one file that imports this, is run for real.

/** @returns {ReturnType<typeof import("../../fake-host.js").createFakeHost>} */
const fake = () => /** @type {never} */ (/** @type {Record<string, unknown>} */ (globalThis).__sidebar);

export const agents = () => fake().host.agents();
export const appHome = () => fake().host.appHome();
export const checking = () => fake().host.checking();
export const exec = (/** @type {string} */ command, /** @type {string[]} */ args, /** @type {never} */ options) => fake().host.exec(command, args, options);
export const focused = () => fake().host.focused();
export const hc = (/** @type {string[]} */ args) => fake().host.hc(args);
export const layout = () => fake().host.layout();
export const machines = () => fake().host.machines();
export const nextCommand = () => fake().host.nextCommand();
export const openOverlay = (/** @type {never} */ spec) => fake().host.openOverlay(spec);
export const panes = () => fake().host.panes();
export const props = () => fake().host.props();
export const readTextFile = (/** @type {string} */ path) => fake().host.readText(path);
export const run = (/** @type {string} */ name, /** @type {Record<string, unknown>} */ args) => fake().host.run(name, args);
export const setAgentOrder = (/** @type {string[]} */ addresses) => fake().host.setAgentOrder(addresses);
export const setShared = (/** @type {string} */ key, /** @type {unknown} */ value) => fake().host.setShared(key, value);
export const settings = () => ({ zoom: fake().host.zoom(), dark: true });
export const shared = (/** @type {string} */ key) => fake().host.shared(key);
export const spaces = () => fake().host.spaces();
export const terminals = () => fake().host.terminals();
export const theme = () => fake().host.theme();
export const updates = () => ({ app: { ready: fake().host.updateReady() ? "9.9.9" : null } });
export const watchFolder = (/** @type {string} */ path) => fake().host.watchFolder(path);
export const window = () => fake().host.window();