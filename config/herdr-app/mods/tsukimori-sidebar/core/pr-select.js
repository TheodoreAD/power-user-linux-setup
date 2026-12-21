// Which of the PRs a forge listed belong on a checkout's row.
//
// A branch name is not unique across forks, so a PR counts only when its head is a branch of one of the
// checkout's own remotes, never somebody else's fork of the same name. The list is deduplicated (the
// same PR comes back from two remotes of one repository), newest first. A branch with open PRs shows
// all of them; one with none shows only the latest closed or merged one, so a reused branch name does
// not resurrect an old PR next to its live one.

/** @import { PullRequest } from "./pr-status.js" */

/**
 * @param {readonly PullRequest[]} candidates
 * @param {{ branch: string, repositories: readonly string[] }} where the checked-out branch, and the
 *   `owner/repo` of each of the checkout's remotes
 * @returns {PullRequest[]}
 */
export function selectPullRequests(candidates, { branch, repositories }) {
  const own = repositories.map((repository) => repository.toLowerCase());
  /** @type {Map<string, PullRequest>} */
  const unique = new Map();
  for (const pr of candidates) {
    if (pr.headBranch !== branch) continue;
    if (pr.headRepository === null || !own.includes(pr.headRepository.toLowerCase())) continue;
    if (!unique.has(pr.id)) unique.set(pr.id, pr);
  }
  const newestFirst = [...unique.values()]
    .map((pr, position) => ({ pr, position }))
    .sort((a, b) =>
      a.pr.updatedAt === b.pr.updatedAt ? a.position - b.position : a.pr.updatedAt < b.pr.updatedAt ? 1 : -1,
    )
    .map(({ pr }) => pr);
  const open = newestFirst.filter((pr) => pr.state === "open");
  return open.length > 0 ? open : newestFirst.slice(0, 1);
}
