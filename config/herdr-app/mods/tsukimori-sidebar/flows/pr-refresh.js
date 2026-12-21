// Pull requests for the checkouts on show. Once a minute per checkout (and at once when its branch
// changes) the forge is asked for the PRs whose head is that branch; the answer is a PrEntry kept per
// checkout. A failed refresh keeps the last good answer, marked stale, but only for the same branch. An
// answer that arrives after the person switched branches, or after the checkout went away, is dropped
// and cannot publish. Nothing here shows a notice: it keeps entries, and core/pr-entry.js describes them.

import { ForgeError, GitError } from "../core/errors.js";
import { detectForge } from "../core/forge.js";
import { entryFailed, entryFound } from "../core/pr-entry.js";
import { selectPullRequests } from "../core/pr-select.js";
import { GIT_TIMEOUT_MS } from "./git.js";

/** @import { PrEntry } from "../core/pr-entry.js" */
/** @import { ForgeId } from "../core/forge.js" */
/** @import { Forge } from "./forge.js" */
/** @import { Host, Runner } from "./host-type.js" */

/** How often one checkout's PRs are asked for again, in ms. */
export const PR_REFRESH_MS = 60_000;

/**
 * @typedef {object} Checkout one checkout on show
 * @property {string} key its place key
 * @property {string | null} machine
 * @property {string} folder
 * @property {string | null} branch null for a detached HEAD, which has no PR
 */

/**
 * @param {Host} host
 * @param {string | null} machine
 * @param {string} folder
 * @returns {Promise<string[]>} the URL of each remote of the repository the folder is in
 * @throws {GitError} when git could not be asked
 */
export async function readRemoteUrls(host, machine, folder) {
  /** @type {{ code: number, stdout: string, stderr: string }} */
  let result;
  try {
    result = await host.exec("git", ["config", "--get-regexp", "^remote\\..*\\.url$"], {
      cwd: folder,
      on: machine,
      timeout: GIT_TIMEOUT_MS,
    });
  } catch (error) {
    throw new GitError(`git could not be run: ${String(error)}`, { cause: error });
  }
  // Exit 1 is "no such key": a repository without remotes, not a failure.
  if (result.code !== 0 && result.code !== 1) throw new GitError("Cannot read the repository's remotes");
  return result.stdout.split(/\r?\n/u).flatMap((line) => {
    const url = /^remote\..+?\.url\s+(.+)$/u.exec(line)?.[1]?.trim();
    return url === undefined || url === "" ? [] : [url];
  });
}

/**
 * @param {Host} host
 * @param {Partial<Record<ForgeId, Forge>>} forges
 */
export function createPrRefresher(host, forges) {
  /** @type {Record<string, PrEntry>} */
  let entries = {};
  /** @type {Set<string>} places being asked about now */
  const asking = new Set();
  /** @type {Record<string, number>} when each place was last asked about, epoch ms */
  const asked = {};
  /** @type {Record<string, string | null>} the branch each place was last asked about */
  const askedBranch = {};
  /** @type {Map<string, string | null>} the places on show at the last tick, with their branch: an answer for
   * any other place or branch is dropped */
  let current = new Map();

  /**
   * @param {Checkout} checkout
   * @param {Runner} runner
   */
  async function refresh(checkout, runner) {
    const { key, branch } = checkout;
    if (branch === null) return;
    asked[key] = host.now();
    askedBranch[key] = branch;
    asking.add(key);
    try {
      const remotes = (await readRemoteUrls(host, checkout.machine, checkout.folder))
        .map((url) => detectForge(url))
        .filter((remote) => remote !== undefined);
      const first = remotes[0];
      const forge = first === undefined ? undefined : forges[first.forge];
      if (first === undefined || forge === undefined) {
        publish(key, branch, undefined, runner);
        return;
      }
      const repositories = [
        ...new Set(remotes.filter((remote) => remote.forge === first.forge).map((remote) => remote.repository)),
      ];
      const lists = await Promise.allSettled(
        repositories.map((repository) => forge.pullRequests({ repository, branch })),
      );
      const failure = lists.find((list) => list.status === "rejected");
      if (failure !== undefined) throw failure.reason;
      const candidates = lists.flatMap((list) => (list.status === "fulfilled" ? list.value : []));
      publish(
        key,
        branch,
        entryFound(selectPullRequests(candidates, { branch, repositories }), branch, host.now()),
        runner,
      );
    } catch (error) {
      if (!(error instanceof ForgeError) && !(error instanceof GitError)) throw error;
      const kind = error instanceof ForgeError ? error.kind : "failed";
      publish(key, branch, (previous) => entryFailed(previous, branch, { kind, message: error.message }), runner);
    } finally {
      asking.delete(key);
    }
  }

  /**
   * @param {string} key
   * @param {string} branch the branch the answer is for
   * @param {PrEntry | undefined | ((previous: PrEntry | undefined) => PrEntry)} next
   * @param {Runner} runner
   */
  function publish(key, branch, next, runner) {
    // A late answer: the person moved on to another branch, or the checkout is gone.
    if (current.get(key) !== branch) return;
    const value = typeof next === "function" ? next(entries[key]) : next;
    const rest = { ...entries };
    if (value === undefined) delete rest[key];
    else rest[key] = value;
    entries = rest;
    runner.notify();
  }

  return {
    /** @returns {Readonly<Record<string, PrEntry>>} the entries, by place key; replaced, never changed in place */
    entries: () => entries,
    /**
     * @param {readonly Checkout[]} checkouts those on show
     * @param {Runner} runner
     */
    tick(checkouts, runner) {
      current = new Map(checkouts.map((checkout) => [checkout.key, checkout.branch]));
      const kept = Object.fromEntries(Object.entries(entries).filter(([key]) => current.has(key)));
      if (Object.keys(kept).length !== Object.keys(entries).length) entries = kept;
      if (host.window()?.active !== true) return;
      const now = host.now();
      for (const checkout of checkouts) {
        if (asking.has(checkout.key) || checkout.branch === null) continue;
        const stale = now - (asked[checkout.key] ?? -Infinity) >= PR_REFRESH_MS;
        const moved = askedBranch[checkout.key] !== checkout.branch;
        if (stale || moved) runner.spawn(() => refresh(checkout, runner));
      }
    },
  };
}
