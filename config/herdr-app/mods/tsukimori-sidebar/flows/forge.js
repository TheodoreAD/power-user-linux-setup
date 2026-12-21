// The forge seam: one interface a forge's command line answers, and the GitHub adapter that runs `gh`.
// A GitLab adapter through `glab` is another object of the same shape, added to `createForges`; nothing
// that asks for PRs (flows/pr-refresh.js) changes. Failures are the mod's own ForgeError, whose `kind` is
// what a person can do about it: install the tool, sign in, or wait.

import { ForgeError } from "../core/errors.js";
import { ghFailure, ghStartFailure, listArgs, parseGhList } from "../core/github.js";

/** @import { PullRequest } from "../core/pr-status.js" */
/** @import { ForgeId } from "../core/forge.js" */
/** @import { Host } from "./host-type.js" */

/** How long `gh` may take, in ms: it asks the network, so it gets longer than a local git read. */
export const GH_TIMEOUT_MS = 30_000;
/** How long an identical successful answer is reused, in ms: the same as the refresh interval. */
export const GH_CACHE_MS = 60_000;

/**
 * @typedef {object} Forge
 * @property {ForgeId} id
 * @property {(query: { repository: string, branch: string }) => Promise<PullRequest[]>} pullRequests
 *   every PR, in any state, whose head is that branch of a repository's fork or the repository itself
 *   (the caller picks which count)
 */

/**
 * @param {Host} host
 * @returns {Forge} GitHub, through the GitHub CLI run on this computer with the person's own login
 */
export function createGithubForge(host) {
  /** @type {Map<string, { at: number, prs: PullRequest[] }>} */
  const cache = new Map();

  return {
    id: "github",
    async pullRequests({ repository, branch }) {
      const args = listArgs(repository, branch);
      const key = JSON.stringify(args);
      const cached = cache.get(key);
      if (cached !== undefined && host.now() - cached.at < GH_CACHE_MS) return cached.prs;
      // Stamped when the call started, like the refresh is, so the next refresh never lands on this entry.
      const at = host.now();
      /** @type {{ code: number, stdout: string, stderr: string }} */
      let result;
      try {
        result = await host.exec("gh", args, { timeout: GH_TIMEOUT_MS });
      } catch (error) {
        throw ghStartFailure(error instanceof Error ? error.message : String(error), { cause: error });
      }
      if (result.code !== 0) throw ghFailure(result);
      const prs = parseGhList(result.stdout, repository);
      cache.set(key, { at, prs });
      return prs;
    },
  };
}

/**
 * @param {Host} host
 * @returns {Partial<Record<ForgeId, Forge>>} the forges this mod can ask. GitLab is detected by host
 *   (core/forge.js) but has no adapter yet, so its checkouts show no PR.
 */
export function createForges(host) {
  return { github: createGithubForge(host) };
}

export { ForgeError };
