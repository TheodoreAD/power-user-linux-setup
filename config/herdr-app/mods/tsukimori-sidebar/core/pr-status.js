// What a pull request looks like in the sidebar: one table of the eight states, and the one function
// that says which row of it a PR is. The PR here is the forge-neutral record the adapters produce
// (core/github.js), never a forge's own JSON, so a second forge changes the adapter and nothing here.

/**
 * @typedef {object} PullRequest
 * @property {string} id the forge's own id, else repository and number
 * @property {number} number
 * @property {string} title
 * @property {string} url
 * @property {string} repository `owner/repo` the PR was made against
 * @property {"open" | "merged" | "closed"} state
 * @property {boolean} draft
 * @property {string} updatedAt ISO 8601 text, compared as text (it sorts the same as the instants)
 * @property {string} headBranch
 * @property {string | null} headRepository `owner/repo` of the fork the branch lives on, null when it is gone
 * @property {boolean} checksFailed
 * @property {"approved" | "changes-requested" | "required" | "none"} review
 * @property {"clean" | "conflicts" | "other"} merge
 */

/** @typedef {"green" | "gray" | "purple" | "red" | "yellow"} Tone */
/** @typedef {"open" | "draft" | "merged" | "closed" | "conflicts" | "checks-failed" | "changes-requested" | "ready"} PrStateId */
/** @typedef {Readonly<{ id: PrStateId, label: string, icon: "pull-request" | "draft" | "merged" | "closed", tone: Tone, ready: boolean }>} PrState */

/** @type {Readonly<Record<PrStateId, PrState>>} */
export const PR_STATES = Object.freeze({
  open: { id: "open", label: "Open", icon: "pull-request", tone: "green", ready: false },
  draft: { id: "draft", label: "Draft", icon: "draft", tone: "gray", ready: false },
  merged: { id: "merged", label: "Merged", icon: "merged", tone: "purple", ready: false },
  closed: { id: "closed", label: "Closed", icon: "closed", tone: "red", ready: false },
  conflicts: { id: "conflicts", label: "Conflicts", icon: "pull-request", tone: "red", ready: false },
  "checks-failed": { id: "checks-failed", label: "Checks failed", icon: "pull-request", tone: "red", ready: false },
  "changes-requested": {
    id: "changes-requested",
    label: "Changes requested",
    icon: "pull-request",
    tone: "yellow",
    ready: false,
  },
  ready: { id: "ready", label: "Ready to merge", icon: "pull-request", tone: "green", ready: true },
});

/** The theme colour each tone is drawn in. The theme names the same colours in light and dark. */
export const TONE_COLOURS = Object.freeze({
  green: "ansi2",
  gray: "dim",
  purple: "ansi5",
  red: "ansi1",
  yellow: "ansi3",
});

/**
 * Which state a PR is in. A merged or closed PR keeps that state whatever its draft flag or checks said
 * while it was open; an open one is read from the strongest news to the weakest.
 * @param {Pick<PullRequest, "state" | "draft" | "merge" | "checksFailed" | "review">} pr
 * @returns {PrState}
 */
export function prState(pr) {
  if (pr.state === "merged") return PR_STATES.merged;
  if (pr.state === "closed") return PR_STATES.closed;
  if (pr.draft) return PR_STATES.draft;
  if (pr.merge === "conflicts") return PR_STATES.conflicts;
  if (pr.checksFailed) return PR_STATES["checks-failed"];
  if (pr.review === "changes-requested") return PR_STATES["changes-requested"];
  // "clean" is the forge's own "mergeable now"; no review decision means none is required.
  if (pr.merge === "clean" && (pr.review === "approved" || pr.review === "none")) return PR_STATES.ready;
  return PR_STATES.open;
}
