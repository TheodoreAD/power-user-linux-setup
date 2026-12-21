// A space's checkout: which folder it describes, what `git` printed about it, and how a branch is named
// on a row. A space is described by its FIRST terminal's live folder (falling back to the space's own
// folder), the same rule Herdr uses to name a space and to group worktrees; switching to another tab
// does not change which checkout a space is.

/**
 * @typedef {object} SpaceFacts what the checkout rules read of a space
 * @property {string} id
 * @property {string} folder
 * @property {string | null} machine
 * @property {readonly { id: string }[]} tabs
 */

/** @typedef {{ tab: string, cwd: string | null, branch?: string | null }} PaneFacts */

/**
 * @typedef {object} CheckoutInfo
 * @property {string} name the repository's folder name
 * @property {string | null} branch null when HEAD is detached
 * @property {number} ahead commits the branch has that its upstream lacks
 * @property {number} behind commits its upstream has that it lacks
 * @property {string} repo `JSON.stringify([machine, git common dir])`: equal for the checkouts of one repository
 * @property {boolean} linked true for a linked worktree, false for the main checkout
 */

/**
 * @param {SpaceFacts} space
 * @param {readonly PaneFacts[]} panes every pane
 * @returns {string} the folder of the space's first pane that has one, else the space's own folder
 */
export function spaceFolder(space, panes) {
  const tabs = new Set(space.tabs.map((tab) => tab.id));
  return panes.find((pane) => tabs.has(pane.tab) && pane.cwd)?.cwd || space.folder;
}

/**
 * @param {string | null} machine
 * @param {string} folder
 * @returns {string} the key a checkout is kept under: the machine is part of it, so equal paths on two
 *   machines never share an answer
 */
export function placeKey(machine, folder) {
  return JSON.stringify([machine, folder]);
}

/**
 * @param {SpaceFacts} space
 * @param {readonly PaneFacts[]} panes
 * @returns {string}
 */
export function checkoutKey(space, panes) {
  return placeKey(space.machine, spaceFolder(space, panes));
}

/**
 * @param {string} key
 * @returns {{ machine: string | null, folder: string }}
 */
export function splitPlaceKey(key) {
  const [machine, folder] = /** @type {[string | null, string]} */ (JSON.parse(key));
  return { machine, folder };
}

/**
 * The branch Herdr reports for the space's first pane, which is live, else the one last read from git.
 * @param {SpaceFacts} space
 * @param {readonly PaneFacts[]} panes
 * @param {Readonly<Record<string, CheckoutInfo | null | undefined>>} git what was read, by place key
 * @returns {string | null}
 */
export function liveBranch(space, panes, git) {
  const folder = spaceFolder(space, panes);
  const tabs = new Set(space.tabs.map((tab) => tab.id));
  const pane = panes.find((one) => tabs.has(one.tab) && one.cwd === folder);
  return pane?.branch ?? git[placeKey(space.machine, folder)]?.branch ?? null;
}

/**
 * @param {string} path
 * @returns {string} the last part of a path, with no trailing slash
 */
function lastPart(path) {
  return path.replace(/\/+$/u, "").split("/").pop() ?? "";
}

/**
 * @param {string} line one line of git's output
 * @returns {string}
 */
function oneLine(line) {
  return line.replace(/\r?\n$/u, "");
}

/**
 * @typedef {object} CheckoutRead what `git` printed for one checkout
 * @property {string | null} machine the machine it was read on
 * @property {string} top `git rev-parse --path-format=absolute --show-toplevel`
 * @property {string} common `git rev-parse --path-format=absolute --git-common-dir`
 * @property {string | null} head `git symbolic-ref -q HEAD`, null when HEAD is detached
 * @property {string | null} counts `git rev-list --left-right --count HEAD...@{upstream}`, null with no upstream
 */

/**
 * @param {CheckoutRead} read
 * @returns {CheckoutInfo}
 */
export function parseCheckout({ machine, top, common, head, counts }) {
  const root = oneLine(top);
  const repo = oneLine(common);
  const [ahead = 0, behind = 0] = (counts ?? "")
    .trim()
    .split(/\s+/u)
    .map((word) => Number(word) || 0);
  return {
    name: repo.endsWith("/.git") ? lastPart(repo.slice(0, -5)) : lastPart(repo).replace(/\.git$/u, ""),
    branch: head === null ? null : head.trim().replace(/^refs\/heads\//u, ""),
    ahead,
    behind,
    repo: JSON.stringify([machine, repo]),
    linked: repo !== `${root}/.git`,
  };
}

/** Branches that go without saying on a row. */
const USUAL_BRANCHES = ["main", "master"];

/**
 * @param {CheckoutInfo | null | undefined} info null when the space is not in a repository
 * @param {string} spaceName
 * @returns {string | null} the text for the row, beside the name: nothing for `main`, `master` or a branch
 *   that repeats the space's name; "detached" for a detached HEAD
 */
export function branchLabel(info, spaceName) {
  if (info === null || info === undefined) return null;
  const branch = info.branch ?? "detached";
  return USUAL_BRANCHES.includes(branch) || branch === spaceName ? null : branch;
}
