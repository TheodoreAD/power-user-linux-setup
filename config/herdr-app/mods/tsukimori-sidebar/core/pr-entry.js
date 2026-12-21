// What the sidebar remembers about one checkout's PRs, and what it says about them: the entry kept per
// checkout (last good result, kept stale when a refresh fails, never carried to another branch), the
// badge at the right of a row, the quiet line under a row whose refresh failed, and the one notice that
// says what to do when `gh` is missing or signed out.

import { prState } from "./pr-status.js";

/** @import { PullRequest, PrState } from "./pr-status.js" */
/** @import { ForgeFailure } from "./errors.js" */

/**
 * @typedef {object} PrEntry
 * @property {readonly PullRequest[]} prs the last good answer; empty when there never was one
 * @property {string | null} branch the branch the answer is for
 * @property {{ kind: ForgeFailure, message: string }} [error] set when the latest refresh failed
 * @property {number | undefined} updated when the last good answer arrived, epoch ms
 */

/**
 * @param {readonly PullRequest[]} prs
 * @param {string | null} branch
 * @param {number} now epoch ms
 * @returns {PrEntry}
 */
export function entryFound(prs, branch, now) {
  return { prs, branch, updated: now };
}

/**
 * A failed refresh keeps what was last known, marked stale, but only for the same branch: a branch
 * that was just switched to never inherits the old branch's PR.
 * @param {PrEntry | undefined} previous
 * @param {string | null} branch
 * @param {{ kind: ForgeFailure, message: string }} error
 * @returns {PrEntry}
 */
export function entryFailed(previous, branch, error) {
  const same = previous !== undefined && previous.branch === branch;
  return { prs: same ? previous.prs : [], branch, error, updated: same ? previous.updated : undefined };
}

/**
 * @typedef {object} PrView one PR as a row draws it
 * @property {PrState} state
 * @property {string} number `#12`, with a ✓ after it when it is ready to merge
 * @property {string} tooltip for the icon: repository, number, state and title
 * @property {string} linkTooltip for the number: the same, the URL and how to open it
 * @property {string} url
 */

/**
 * @param {PullRequest} pr
 * @param {string} shortcut the key held to open it: "Cmd" or "Ctrl"
 * @returns {PrView}
 */
export function describePr(pr, shortcut) {
  const state = prState(pr);
  const tooltip = `${pr.repository}#${pr.number} · ${state.label}\n${pr.title}`;
  return {
    state,
    number: state.ready ? `#${pr.number} ✓` : `#${pr.number}`,
    tooltip,
    linkTooltip: `${tooltip}\n${pr.url}\n${shortcut}-click to open`,
    url: pr.url,
  };
}

/**
 * @typedef {object} PrBadge
 * @property {PrView} first the newest PR
 * @property {{ text: string, tooltip: string } | null} more `+N` and the others, when there are several
 */

/**
 * @param {readonly PullRequest[]} prs newest first
 * @param {string} shortcut
 * @returns {PrBadge | null}
 */
export function describeBadge(prs, shortcut) {
  const [newest] = prs;
  if (newest === undefined) return null;
  const others = prs.slice(1);
  return {
    first: describePr(newest, shortcut),
    more:
      others.length === 0
        ? null
        : {
            text: `+${others.length}`,
            tooltip: others.map((pr) => `${pr.repository}#${pr.number} · ${pr.title}`).join("\n"),
          },
  };
}

/**
 * @param {PrEntry | null | undefined} entry
 * @returns {{ text: string, tooltip: string } | null} the line under a row whose refresh failed in a way
 *   that is neither a missing nor a signed-out `gh` (that one is the notice, once)
 */
export function describeFailure(entry) {
  const error = entry?.error;
  if (entry === null || entry === undefined || error === undefined || error.kind !== "failed") return null;
  return {
    text: entry.prs.length > 0 ? "PR may be stale" : "PR unavailable",
    tooltip: `PR refresh failed: ${error.message}`,
  };
}

/**
 * @typedef {object} PrNotice
 * @property {"missing" | "unauthenticated"} kind
 * @property {string} text one line saying why there are no PRs
 * @property {string | null} command what to run to fix it, when it is a command
 */

/**
 * @param {readonly (PrEntry | null | undefined)[]} entries every checkout's entry
 * @returns {PrNotice | null} one notice for the whole list, whatever the number of rows it affects
 */
export function describeNotice(entries) {
  const kinds = entries.map((entry) => entry?.error?.kind);
  if (kinds.includes("missing")) {
    return {
      kind: "missing",
      text: "PR status needs the GitHub CLI (gh), which is not installed. See cli.github.com",
      command: null,
    };
  }
  if (kinds.includes("unauthenticated")) {
    return { kind: "unauthenticated", text: "PR status needs gh to be signed in. Run:", command: "gh auth login" };
  }
  return null;
}
