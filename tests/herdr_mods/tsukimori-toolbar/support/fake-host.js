// A Host (flows/host-type.js) for tests: a small world the test sets up and reads back. It is typed as
// `Host`, so a change to the contract fails the type check here. `run` records every command and, unless
// told not to, applies the three layout commands the way Herdr does (select, show, hide), so a flow that
// reads the layout after it ran something sees the result; Herdr does this a moment later, which a test
// of waiting turns on with `applyLayout: false` and does by hand.

/** @import { Host, SpaceInfo, PaneInfo, OverlaySpec, Theme } from "../../../../config/herdr-app/mods/tsukimori-toolbar/flows/host-type.js" */
/** @import { WindowInfo } from "../../../../config/herdr-app/mods/tsukimori-toolbar/core/window-controls.js" */

/** The estro layout, cut to what the toolbar reads. */
export function estroLayout() {
  return {
    id: "root",
    children: [
      { id: "sidebar", size: { px: 268 }, children: [] },
      {
        id: "panel",
        children: [
          {
            id: "panel-body",
            active: "changes",
            children: [{ id: "files" }, { id: "changes" }, { id: "pull-requests" }, { id: "issues" }, { id: "session" }],
          },
        ],
      },
    ],
  };
}

/**
 * @param {unknown} node
 * @param {string} id
 * @returns {Record<string, unknown> | undefined}
 */
function find(node, id) {
  if (typeof node !== "object" || node === null) return undefined;
  const record = /** @type {Record<string, unknown>} */ (node);
  if (record.id === id) return record;
  for (const child of Array.isArray(record.children) ? record.children : []) {
    const found = find(child, id);
    if (found !== undefined) return found;
  }
  return undefined;
}

/**
 * @param {object} [options]
 * @param {boolean} [options.applyLayout] whether `run` applies layout.select, layout.show and layout.hide
 * @param {Partial<Host>} [options.overrides] replaces functions of the host
 */
export function createFakeHost({ applyLayout = true, overrides = {} } = {}) {
  /** @type {{ spaces: SpaceInfo[], panes: PaneInfo[], layout: unknown, layoutName: string, shared: Map<string, unknown>, storage: Map<string, string>, files: Map<string, string>, now: number, window: WindowInfo | null, zoom: number, props: Record<string, unknown>, appHome: string, checking: boolean, failRun: ((name: string) => Error | undefined) | undefined }} */
  const world = {
    spaces: [],
    panes: [],
    layout: estroLayout(),
    layoutName: "estro",
    shared: new Map(),
    storage: new Map(),
    files: new Map(),
    now: 0,
    window: null,
    zoom: 1,
    props: {},
    appHome: "/home/test/.config/herdr-app",
    checking: false,
    failRun: undefined,
  };
  /** @type {{ name: string, args: Record<string, unknown> }[]} */
  const calls = [];
  /** @type {{ title: string, body: string, level: string }[]} */
  const notices = [];
  /** @type {string[]} */
  const warnings = [];
  /** @type {OverlaySpec[]} */
  const overlays = [];
  /** @type {string[]} */
  const closed = [];
  /** @type {((text: string) => void)[]} */
  const waiting = [];
  /** @type {string[]} */
  const queued = [];

  /** @type {Host} */
  const host = {
    spaces: () => world.spaces,
    panes: () => world.panes,
    layout: () => world.layout,
    layoutName: () => world.layoutName,
    run: (name, args = {}) => {
      const failure = world.failRun?.(name);
      if (failure !== undefined) throw failure;
      calls.push({ name, args });
      if (!applyLayout) return;
      if (name === "layout.select") {
        const stack = find(world.layout, String(args.stack));
        if (stack !== undefined) stack.active = args.child;
      } else if (name === "layout.show" || name === "layout.hide") {
        const node = find(world.layout, String(args.id));
        if (node !== undefined) node.hidden = name === "layout.hide";
      }
    },
    shared: (key) => world.shared.get(key),
    setShared: (key, value) => {
      world.shared.set(key, structuredClone(value));
    },
    recall: (key) => world.storage.get(key) ?? null,
    keep: (key, value) => {
      world.storage.set(key, value);
    },
    now: () => world.now,
    window: () => world.window,
    zoom: () => world.zoom,
    // Every colour is named by its own name, so a test can tell which one an element was given.
    theme: () => /** @type {Theme} */ (new Proxy({}, { get: (_target, name) => `#${String(name)}` })),
    props: () => world.props,
    appHome: () => world.appHome,
    readText: async (path) => world.files.get(path) ?? null,
    openOverlay: (spec) => {
      overlays.push(spec);
      return `overlay-${overlays.length}`;
    },
    closeOverlay: (id) => {
      closed.push(id);
    },
    notify: (note) => {
      notices.push(note);
    },
    nextCommand: () => {
      const text = queued.shift();
      if (text !== undefined) return Promise.resolve(text);
      return new Promise((resolve) => waiting.push(resolve));
    },
    checking: () => world.checking,
    warn: (message) => {
      warnings.push(message);
    },
    ...overrides,
  };

  return {
    host,
    world,
    calls,
    notices,
    warnings,
    overlays,
    closed,
    /**
     * Delivers a command to whoever is waiting in `nextCommand`, or to the next one that asks.
     * @param {string} text
     */
    sendCommand(text) {
      const resolve = waiting.shift();
      if (resolve === undefined) queued.push(text);
      else resolve(text);
    },
    /**
     * @param {string} id
     * @returns {Record<string, unknown> | undefined} a node of the layout, to read or to change
     */
    node: (id) => find(world.layout, id),
  };
}

/**
 * @param {string} id
 * @param {string} [folder]
 * @param {boolean} [active]
 * @returns {SpaceInfo}
 */
export function space(id, folder = `/work/${id}`, active = true) {
  return { id, active, folder, machine: null, tabs: [{ id: `${id}-t1` }] };
}

/** The estro layout's five panel buttons, as its `props.buttons` write them. */
export const ESTRO_BUTTON_PROPS = [
  ["files", "Files", "file", "files"],
  ["changes", "Changes", "changes", "changes"],
  ["prs", "PRs", "mods/branch-pr/icons/pull-request.svg", "pull-requests"],
  ["issues", "Issues", "layouts/estro-issues.svg", "issues"],
  ["session", "Session", "mods/session-panel/session.svg", "session"],
].map(([id, label, icon, target]) => ({
  id,
  label,
  icon,
  group: "panels",
  action: { type: "panel", container: "panel", stack: "panel-body", target },
}));