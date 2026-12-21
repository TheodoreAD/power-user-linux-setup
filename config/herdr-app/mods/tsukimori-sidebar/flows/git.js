// Reading git, and deciding when to read it. Git runs on the checkout's own machine; every read is
// ref-only, so it does not scan the worktree or wake an index watch. A read that cannot be made (the
// machine is away, a lock, a timeout) keeps what the row showed and is asked again, which is different
// from "not a repository", the one answer that is remembered.

import { checkoutKey, parseCheckout, spaceFolder, splitPlaceKey } from "../core/checkouts.js";
import { GitError } from "../core/errors.js";

/** @import { CheckoutInfo } from "../core/checkouts.js" */
/** @import { Host, HostPane, HostSpace, Runner } from "./host-type.js" */

/** A read that hangs (a lock, a slow mount) must not hold up the whole list, in ms. */
export const GIT_TIMEOUT_MS = 10_000;
/** Places read together: all at once, a few hundred spaces run out of open files, or past a core's 16 execs. */
const AT_ONCE = 6;
/** A branch change Herdr reports is read again at most this often, in ms. */
const BRANCH_RECHECK_MS = 1000;

/**
 * Both runs, finished: a read is not done while one of its pair still holds a slot.
 * @template A, B
 * @param {Promise<A>} a
 * @param {Promise<B>} b
 * @returns {Promise<[A, B]>}
 * @throws {GitError} when either could not run
 */
async function both(a, b) {
  const [first, second] = await Promise.allSettled([a, b]);
  if (first.status === "rejected")
    throw new GitError(`git could not be run: ${String(first.reason)}`, { cause: first.reason });
  if (second.status === "rejected")
    throw new GitError(`git could not be run: ${String(second.reason)}`, { cause: second.reason });
  return [first.value, second.value];
}

/**
 * @param {Host} host
 * @param {string | null} machine the machine to read on, null for this computer
 * @param {string} cwd
 * @returns {Promise<CheckoutInfo | null>} null when the folder is not in a repository
 * @throws {GitError} when git could not be asked, so the caller keeps what it knew
 */
export async function readCheckout(host, machine, cwd) {
  const git = (/** @type {string[]} */ args) => host.exec("git", args, { cwd, on: machine, timeout: GIT_TIMEOUT_MS });
  const [top, common] = await both(
    git(["rev-parse", "--path-format=absolute", "--show-toplevel"]),
    git(["rev-parse", "--path-format=absolute", "--git-common-dir"]),
  );
  if (top.code !== 0 || common.code !== 0) {
    // Only git's own "no" is remembered as no repository; anything else is asked again.
    const stderr = top.code !== 0 ? top.stderr : common.stderr;
    if (!/not a git repository/iu.test(stderr)) throw new GitError("Cannot read repository metadata");
    return null;
  }
  const [head, counts] = await both(
    git(["symbolic-ref", "-q", "HEAD"]),
    git(["rev-list", "--left-right", "--count", "HEAD...@{upstream}"]),
  );
  return parseCheckout({
    machine,
    top: top.stdout,
    common: common.stdout,
    head: head.code === 0 ? head.stdout : null,
    counts: counts.code === 0 ? counts.stdout : null,
  });
}

/**
 * @typedef {object} GitSnapshot the world one tick looks at
 * @property {readonly HostSpace[]} spaces
 * @property {readonly HostPane[]} panes
 * @property {readonly { name: string | null, layout: string }[]} layouts
 * @property {ReadonlySet<string>} foldedMachines machines whose group is folded: not worth polling
 * @property {number} now epoch ms
 */

/**
 * @param {Host} host
 * @param {{ retryMs: number }} options how long a place that could change quietly waits before it is read again
 */
export function createGitReader(host, options) {
  /** What was read, by place key; null means "not a repository". @type {Record<string, CheckoutInfo | null>} */
  const git = Object.create(null);
  /** @type {Record<string, number>} */
  const checked = {};
  /** Transient failures, eligible for retry. @type {Set<string>} */
  const unsure = new Set();
  /** @type {Set<string>} */
  const pending = new Set();
  /** @type {Map<string, ReturnType<Host["watchFolder"]>>} local repositories' pending folder watches */
  const watching = new Map();
  /** @type {Record<string, boolean>} pane -> an agent working or a program in front of its shell */
  let busy = {};
  /** @type {Record<string, string>} space id -> its place at the previous tick */
  let at = {};
  /** @type {Record<string, boolean>} machine -> its layout was readable at the last tick */
  const ready = {};
  let refreshing = false;
  let retryMs = options.retryMs;

  /**
   * @param {string} key
   * @param {Runner} runner
   */
  async function check(key, runner) {
    const { machine, folder } = splitPlaceKey(key);
    checked[key] = host.now();
    unsure.delete(key);
    try {
      const info = await readCheckout(host, machine, folder);
      git[key] = info;
      if (info !== null && machine === null)
        watch(/** @type {[string | null, string]} */ (JSON.parse(info.repo))[1], runner);
    } catch (error) {
      if (!(error instanceof GitError)) throw error;
      git[key] ??= null;
      unsure.add(key);
    }
  }

  /**
   * The watch is kept, so it can be stopped when the repository goes away: Herdr watches at most 64
   * folders at once, and every caller takes a slot.
   * @param {string} repo
   * @param {Runner} runner
   */
  function watch(repo, runner) {
    if (watching.has(repo)) return;
    const first = host.watchFolder(repo);
    watching.set(repo, first);
    runner.spawn(async () => {
      let current = first;
      try {
        for (;;) {
          await current;
          if (watching.get(repo) !== current) return;
          const mine = JSON.stringify([null, repo]);
          const keys = Object.keys(git).filter((key) => git[key]?.repo === mine);
          if (keys.length === 0) break;
          refresh(keys, runner);
          current = host.watchFolder(repo);
          watching.set(repo, current);
        }
      } catch (error) {
        // The folder cannot be watched (too many, too big): the timer fallback carries on.
        host.warn(
          `git: watching ${repo} failed (${error instanceof Error ? error.message : String(error)}), polling instead`,
        );
      }
      if (watching.get(repo) === current) watching.delete(repo);
    });
  }

  /**
   * One look at a time, each place once however often it was asked for meanwhile.
   * @param {Iterable<string>} keys
   * @param {Runner} runner
   */
  function refresh(keys, runner) {
    for (const key of keys) pending.add(key);
    if (refreshing) return;
    refreshing = true;
    runner.spawn(async () => {
      try {
        while (pending.size > 0) {
          const batch = [...pending];
          pending.clear();
          let next = 0;
          await Promise.all(
            Array.from({ length: Math.min(AT_ONCE, batch.length) }, async () => {
              while (next < batch.length) await check(/** @type {string} */ (batch[next++]), runner);
            }),
          );
        }
        dropUnused();
      } finally {
        refreshing = false;
      }
    });
  }

  /** Repositories that are gone: their watches go with them. */
  function dropUnused() {
    const used = new Set(
      Object.values(git)
        .filter((info) => info !== null)
        .map((info) => /** @type {[string | null, string]} */ (JSON.parse(info.repo)))
        .filter(([on]) => on === null)
        .map(([, repo]) => repo),
    );
    for (const [repo, pending] of watching) {
      if (used.has(repo)) continue;
      pending.cancel();
      watching.delete(repo);
    }
  }

  /**
   * @param {string} key
   * @param {ReadonlySet<string>} keys
   * @returns {string[]} the place and the others in its repository (a commit there moves their ahead/behind)
   */
  function sameRepo(key, keys) {
    const repo = git[key]?.repo;
    return [key, ...(repo === undefined ? [] : [...keys].filter((other) => git[other]?.repo === repo))];
  }

  /**
   * Places whose git could have changed: new ones (a new space, a cd), where a command or an agent's
   * turn just ended (a checkout, a commit, edits), those on a machine that is back, a branch Herdr says
   * changed, and places in view whose fallback is due.
   * @param {GitSnapshot} snap
   * @returns {Set<string>}
   */
  function due({ spaces, panes, layouts, foldedMachines, now }) {
    /** @type {Record<string, string>} */
    const places = {};
    for (const space of spaces) places[space.id] = checkoutKey(space, panes);
    const used = new Set(Object.values(places).filter((key) => splitPlaceKey(key).folder !== ""));
    // Places that are gone: their answers go too, so a folder visited again is read fresh.
    for (const key of Object.keys(git)) {
      if (used.has(key)) continue;
      delete git[key];
      delete checked[key];
      unsure.delete(key);
    }
    const out = new Set([...used].filter((key) => !(key in git)));

    // Branch names arrive live from Herdr: read the richer metadata promptly after a checkout.
    for (const space of spaces) {
      const key = places[space.id] ?? "";
      const folder = spaceFolder(space, panes);
      const tabs = new Set(space.tabs.map((tab) => tab.id));
      const branch = panes.find((pane) => tabs.has(pane.tab) && pane.cwd === folder)?.branch;
      const stale = branch !== undefined && branch !== null && !unsure.has(key) && git[key]?.branch !== branch;
      if (stale && now - (checked[key] ?? 0) > BRANCH_RECHECK_MS) out.add(key);
    }
    // Returning to a previously visited folder still requires a fresh read.
    for (const [id, key] of Object.entries(places))
      if (at[id] !== undefined && at[id] !== key && used.has(key)) out.add(key);
    at = places;
    // A completed command may have changed sibling worktrees' ahead/behind too.
    /** @type {Record<string, HostSpace>} */
    const spaceByTab = {};
    for (const space of spaces) for (const tab of space.tabs) spaceByTab[tab.id] = space;
    /** @type {Record<string, boolean>} */
    const nowBusy = {};
    for (const pane of panes) {
      const owner = spaceByTab[pane.tab];
      if (pane.terminal === null || owner === undefined) continue;
      nowBusy[pane.pane] = pane.status === "working" || !(pane.program?.shell === true || pane.program?.agent === true);
      if (busy[pane.pane] === true && !nowBusy[pane.pane])
        for (const other of sameRepo(places[owner.id] ?? "", used)) out.add(other);
    }
    busy = nowBusy;
    // A machine that is back: everything on it.
    for (const layout of layouts) {
      if (layout.name === null) continue;
      const isReady = layout.layout === "ready";
      if (isReady && ready[layout.name] === false)
        for (const key of used) if (splitPlaceKey(key).machine === layout.name) out.add(key);
      ready[layout.name] = isReady;
    }
    // Edits and commits made outside Herdr: poll what is in view, now and then.
    if (host.window()?.active === true) {
      for (const key of used) {
        const watched = git[key] !== undefined || unsure.has(key);
        const shown = !foldedMachines.has(splitPlaceKey(key).machine ?? "");
        if (watched && shown && now - (checked[key] ?? 0) > retryMs) out.add(key);
      }
    }
    return out;
  }

  return {
    /** @returns {Readonly<Record<string, CheckoutInfo | null>>} what was read, by place key */
    infos: () => git,
    /** @param {number} ms how long a quiet place waits before it is read again */
    setRetry(ms) {
      retryMs = ms;
    },
    /**
     * @param {GitSnapshot} snap
     * @param {Runner} runner
     */
    tick(snap, runner) {
      const keys = due(snap);
      if (keys.size > 0) refresh(keys, runner);
    },
  };
}
