// The GitHub adapter's pure half: the `gh` arguments, what its JSON becomes, and what its failures mean.
// The other half, which runs `gh`, is flows/forge.js. Nothing here knows how a command is run.

import { ForgeError } from "./errors.js";
import { isRecord, textOr, textOrNull } from "./json.js";

/** @import { PullRequest } from "./pr-status.js" */

/** How many PRs a branch query asks for: more than one branch ever has, and a ceiling for a busy fork. */
export const PR_LIST_LIMIT = 100;

const PR_FIELDS =
  "id,number,title,url,state,isDraft,headRefName,headRepository,updatedAt,statusCheckRollup,reviewDecision,mergeStateStatus";

const FAILED_CHECKS = ["FAILURE", "ERROR", "TIMED_OUT", "ACTION_REQUIRED", "STARTUP_FAILURE"];

/**
 * @param {string} repository `owner/repo`
 * @param {string} branch
 * @returns {string[]} the arguments of `gh` that list every PR whose head is that branch, in any state
 */
export function listArgs(repository, branch) {
  return [
    "pr",
    "list",
    "--repo",
    repository,
    "--head",
    branch,
    "--state",
    "all",
    "--limit",
    String(PR_LIST_LIMIT),
    "--json",
    PR_FIELDS,
  ];
}

/**
 * @param {unknown} check one entry of a PR's statusCheckRollup
 * @returns {boolean}
 */
function checkFailed(check) {
  if (!isRecord(check)) return false;
  const word = textOr(check.conclusion) || textOr(check.state) || textOr(check.status);
  return FAILED_CHECKS.includes(word.toUpperCase());
}

/**
 * @param {unknown} raw one PR as `gh pr list --json` gives it
 * @param {string} repository the `owner/repo` that was asked
 * @returns {PullRequest | undefined} undefined when it is not a PR (no number)
 */
export function normaliseGithubPr(raw, repository) {
  if (!isRecord(raw) || typeof raw.number !== "number" || !Number.isInteger(raw.number)) return undefined;
  const state = textOr(raw.state).toUpperCase();
  const review = textOr(raw.reviewDecision).toUpperCase();
  const mergeState = textOr(raw.mergeStateStatus).toUpperCase();
  const head = isRecord(raw.headRepository) ? textOrNull(raw.headRepository.nameWithOwner) : null;
  return {
    id: textOrNull(raw.id) ?? `${repository}#${raw.number}`,
    number: raw.number,
    title: textOr(raw.title),
    url: textOr(raw.url),
    repository,
    state: state === "MERGED" ? "merged" : state === "CLOSED" ? "closed" : "open",
    draft: raw.isDraft === true,
    updatedAt: textOr(raw.updatedAt),
    headBranch: textOr(raw.headRefName),
    headRepository: head,
    checksFailed: Array.isArray(raw.statusCheckRollup) && raw.statusCheckRollup.some(checkFailed),
    review:
      review === "APPROVED"
        ? "approved"
        : review === "CHANGES_REQUESTED"
          ? "changes-requested"
          : review === "REVIEW_REQUIRED"
            ? "required"
            : "none",
    merge: mergeState === "DIRTY" ? "conflicts" : mergeState === "CLEAN" ? "clean" : "other",
  };
}

/**
 * @param {string} stdout what `gh pr list --json` printed
 * @param {string} repository
 * @returns {PullRequest[]} the PRs in it; one that is not a PR is left out
 * @throws {ForgeError} when the text is not a JSON list
 */
export function parseGhList(stdout, repository) {
  /** @type {unknown} */
  let parsed;
  try {
    parsed = JSON.parse(stdout);
  } catch (error) {
    throw new ForgeError("failed", "gh answered something that is not JSON", { cause: error });
  }
  if (!Array.isArray(parsed)) throw new ForgeError("failed", "gh did not answer a list");
  /** @type {PullRequest[]} */
  const found = [];
  for (const raw of parsed) {
    const pr = normaliseGithubPr(raw, repository);
    if (pr !== undefined) found.push(pr);
  }
  return found;
}

/**
 * @param {{ code: number, stderr: string }} result a `gh` that ran and failed
 * @returns {ForgeError} `unauthenticated` when it asks for `gh auth login` (or exits 4, its code for "not signed in")
 */
export function ghFailure({ code, stderr }) {
  const message = stderr.trim();
  if (code === 4 || /gh auth login|not logged in|authentication required|GH_TOKEN/iu.test(message)) {
    return new ForgeError("unauthenticated", message || "gh is not signed in");
  }
  return new ForgeError("failed", message || "GitHub unavailable");
}

/**
 * @param {string} message why a process could not start
 * @param {ErrorOptions} [options] the rejection, as `cause`
 * @returns {ForgeError} `missing` when the program is not there; anything else (a timeout) is a plain failure
 */
export function ghStartFailure(message, options) {
  if (/not found|no such file|not installed|cannot find|enoent|not recognized/iu.test(message)) {
    return new ForgeError("missing", "gh is not installed", options);
  }
  return new ForgeError("failed", message, options);
}
