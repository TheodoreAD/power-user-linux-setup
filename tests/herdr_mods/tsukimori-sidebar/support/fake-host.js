// A Host (flows/host-type.js) for tests: a small world the test sets up and reads back. It is typed as
// `Host`, so a change to the contract fails the type check here. Programs are scripted rather than run:
// `git` answers from `repos` (what a checkout's four reads print), `gh` from `world.gh`, `hc` from
// `world.hc`. Nothing real is started, so a test says what the machine would have said.

/** @import { Host, HostPane, HostSpace, Runner, ExecResult } from "../../../../config/herdr-app/mods/tsukimori-sidebar/flows/host-type.js" */

/**
 * @typedef {object} Repo what the reads of one checkout print
 * @property {string} top
 * @property {string} common
 * @property {string | null} head `refs/heads/x`, or null for a detached HEAD
 * @property {string | null} counts `"1\t0"`, or null with no upstream
 * @property {string[]} remotes URLs, one per remote
 */

/** @type {ExecResult} */
const NOTHING = { code: 0, stdout: "", stderr: "" };

/**
 * @param {object} [options]
 * @param {Partial<Host>} [options.overrides]
 */
export function createFakeHost({ overrides = {} } = {}) {
  /** @type {{ spaces: HostSpace[], panes: HostPane[], machines: { name: string | null, layout: "loading" | "ready" | "unavailable" }[], agents: unknown[], terminals: unknown[], shared: Map<string, unknown>, storage: Map<string, string>, files: Map<string, string>, now: number, window: { platform: "linux" | "macos" | "windows", active: boolean } | null, checking: boolean, updateReady: boolean, props: Record<string, unknown>, layout: unknown, focused: { tab: string, agent: string | null } | null, repos: Map<string, Repo>, gh: (args: string[]) => Promise<ExecResult>, hc: (args: string[]) => Promise<ExecResult> }} */
  const world = {
    spaces: [],
    panes: [],
    machines: [{ name: null, layout: "ready" }],
    agents: [],
    terminals: [],
    shared: new Map(),
    storage: new Map(),
    files: new Map(),
    now: 1_000_000,
    window: { platform: "linux", active: true },
    checking: false,
    updateReady: false,
    props: {},
    layout: {},
    focused: null,
    repos: new Map(),
    gh: async () => ({ code: 0, stdout: "[]", stderr: "" }),
    hc: async () => NOTHING,
  };
  /** @type {{ command: string, args: string[], cwd: string | undefined, on: string | null | undefined }[]} */
  const execs = [];
  /** @type {{ name: string, args: Record<string, unknown> | undefined }[]} */
  const ran = [];
  /** @type {string[][]} */
  const hcCalls = [];
  /** @type {string[]} */
  const warnings = [];
  /** @type {((text: string) => void)[]} */
  const waiting = [];
  /** @type {string[]} */
  const queued = [];
  /** @type {string[][]} */
  const orders = [];
  /** @type {string[]} */
  const watched = [];

  /** @type {Host} */
  const host = {
    spaces: () => world.spaces,
    panes: () => world.panes,
    machines: () => world.machines,
    agents: () => /** @type {never} */ (world.agents),
    terminals: () => world.terminals,
    focused: () => world.focused,
    layout: () => world.layout,
    theme: () => /** @type {never} */ (new Proxy({}, { get: (_target, name) => `#${String(name)}` })),
    zoom: () => 1,
    window: () => world.window,
    run: (name, args) => {
      ran.push({ name, args });
    },
    exec: async (command, args, options) => {
      execs.push({ command, args, cwd: options?.cwd, on: options?.on });
      if (command === "gh") return world.gh(args);
      if (command !== "git") throw new Error(`${command}: not found`);
      const repo = world.repos.get(`${options?.on ?? ""}|${options?.cwd ?? ""}`);
      if (repo === undefined) return { code: 128, stdout: "", stderr: "fatal: not a git repository (or any parent)" };
      const [verb] = args;
      if (verb === "rev-parse") return { ...NOTHING, stdout: `${args.includes("--show-toplevel") ? repo.top : repo.common}\n` };
      if (verb === "symbolic-ref") return repo.head === null ? { code: 1, stdout: "", stderr: "" } : { ...NOTHING, stdout: `${repo.head}\n` };
      if (verb === "rev-list") return repo.counts === null ? { code: 128, stdout: "", stderr: "no upstream" } : { ...NOTHING, stdout: `${repo.counts}\n` };
      if (verb === "config") {
        if (repo.remotes.length === 0) return { code: 1, stdout: "", stderr: "" };
        return { ...NOTHING, stdout: repo.remotes.map((url, n) => `remote.r${n}.url ${url}`).join("\n") };
      }
      return { code: 128, stdout: "", stderr: `unscripted git ${args.join(" ")}` };
    },
    hc: async (args) => {
      hcCalls.push(args);
      return world.hc(args);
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
    props: () => world.props,
    appHome: () => "/home/test/.config/herdr-app",
    readText: async (path) => world.files.get(path) ?? null,
    openOverlay: () => "overlay-1",
    nextCommand: () => {
      const text = queued.shift();
      if (text !== undefined) return Promise.resolve(text);
      return new Promise((resolve) => waiting.push(resolve));
    },
    checking: () => world.checking,
    warn: (message) => {
      warnings.push(message);
    },
    watchFolder: (path) => {
      watched.push(path);
      return /** @type {never} */ (Object.assign(new Promise(() => {}), { cancel() {} }));
    },
    setAgentOrder: (addresses) => {
      orders.push(addresses);
    },
    updateReady: () => world.updateReady,
    ...overrides,
  };

  /** @type {(() => Promise<void>)[]} */
  const started = [];
  /** @type {unknown[]} */
  const failures = [];
  let notified = 0;
  /** @type {Runner} */
  const runner = {
    spawn: (task) => {
      started.push(task);
    },
    notify: () => {
      notified += 1;
    },
  };

  return {
    host,
    world,
    execs,
    ran,
    hcCalls,
    warnings,
    orders,
    watched,
    runner,
    /**
     * Delivers a command to whoever is waiting in `nextCommand`, or to the next one that asks.
     * @param {string} text
     */
    sendCommand(text) {
      const resolve = waiting.shift();
      if (resolve === undefined) queued.push(text);
      else resolve(text);
    },
    /** @returns {number} how many times the view was asked to redraw */
    notified: () => notified,
    /**
     * Runs everything the flows spawned, and whatever that spawns, until a turn of the event loop passes with
     * nothing new. A task that waits for something the test has not given it (a watch, a deferred answer)
     * stays waiting, as it would in the app.
     */
    async settle() {
      do {
        for (let task = started.shift(); task !== undefined; task = started.shift()) {
          task().catch((error) => {
            failures.push(error);
          });
        }
        await new Promise((resolve) => setImmediate(resolve));
      } while (started.length > 0);
      const [first] = failures.splice(0);
      if (first !== undefined) throw first;
    },
    /**
     * @param {string} folder
     * @param {Partial<Repo>} [spec]
     * @param {string | null} [machine]
     */
    addRepo(folder, spec = {}, machine = null) {
      world.repos.set(`${machine ?? ""}|${folder}`, {
        top: folder,
        common: `${folder}/.git`,
        head: "refs/heads/main",
        counts: "0\t0",
        remotes: [],
        ...spec,
      });
    },
    /**
     * @param {string} id
     * @param {Partial<HostSpace>} [over]
     * @returns {HostSpace}
     */
    addSpace(id, over = {}) {
      /** @type {HostSpace} */
      const made = {
        id,
        name: id,
        folder: `/work/${id}`,
        machine: null,
        active: false,
        tabs: [{ id: `${id}-t1`, name: "1", named: false, settled: false, status: null, changed_at: null, working_since: null }],
        ...over,
      };
      world.spaces = [...world.spaces, made];
      return made;
    },
    /**
     * @param {HostSpace} space
     * @param {Partial<HostPane>} [over]
     */
    addPane(space, over = {}) {
      world.panes = [
        ...world.panes,
        {
          pane: `${space.id}-p1`,
          terminal: `${space.id}-term`,
          mod: undefined,
          tab: space.tabs[0]?.id ?? "",
          title: "",
          cwd: space.folder,
          branch: null,
          focused: false,
          status: null,
          program: null,
          ...over,
        },
      ];
    },
  };
}

/**
 * A PR as `gh pr list --json` prints it.
 * @param {number} number
 * @param {Record<string, unknown>} [over]
 */
export function ghPr(number, over = {}) {
  return {
    id: `PR_${number}`,
    number,
    title: `Change ${number}`,
    url: `https://github.com/acme/widget/pull/${number}`,
    state: "OPEN",
    isDraft: false,
    headRefName: "feature",
    headRepository: { nameWithOwner: "acme/widget" },
    updatedAt: `2026-01-0${number}T00:00:00Z`,
    statusCheckRollup: [],
    reviewDecision: "",
    mergeStateStatus: "UNKNOWN",
    ...over,
  };
}
