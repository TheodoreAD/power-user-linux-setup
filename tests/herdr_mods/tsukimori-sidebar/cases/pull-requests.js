// Cases for pull requests: the eight states, what `gh` answers and how its failures read, which PRs a
// checkout shows, what the badge says, and which forge a remote belongs to. Several restate cases of
// the upstream mod's own tests. No Node imports: QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const RAW = {
  id: "PR_1",
  number: 12,
  title: "Add a thing",
  url: "https://github.com/o/r/pull/12",
  state: "OPEN",
  isDraft: false,
  headRefName: "feat",
  headRepository: { nameWithOwner: "o/r" },
  updatedAt: "2026-01-02T00:00:00Z",
  statusCheckRollup: [{ conclusion: "FAILURE" }],
  reviewDecision: "CHANGES_REQUESTED",
  mergeStateStatus: "DIRTY",
};

const NORMAL = {
  id: "PR_1",
  number: 12,
  title: "Add a thing",
  url: "https://github.com/o/r/pull/12",
  repository: "o/r",
  state: "open",
  draft: false,
  updatedAt: "2026-01-02T00:00:00Z",
  headBranch: "feat",
  headRepository: "o/r",
  checksFailed: true,
  review: "changes-requested",
  merge: "conflicts",
};

/** @type {GoldenCase[]} */
export const cases = [
  // the eight states, one table
  {
    name: "the table has eight states with their label, icon, tone and ready flag",
    fn: "prStateTable",
    args: [],
    expect: [
      "open|Open|pull-request|green|false",
      "draft|Draft|draft|gray|false",
      "merged|Merged|merged|purple|false",
      "closed|Closed|closed|red|false",
      "conflicts|Conflicts|pull-request|red|false",
      "checks-failed|Checks failed|pull-request|red|false",
      "changes-requested|Changes requested|pull-request|yellow|false",
      "ready|Ready to merge|pull-request|green|true",
    ],
  },
  { name: "a plain open PR is Open", fn: "prStateId", args: [{}], expect: "open" },
  { name: "a draft is Draft", fn: "prStateId", args: [{ draft: true }], expect: "draft" },
  { name: "a merged PR is Merged whatever its draft flag said while it was open", fn: "prStateId", args: [{ state: "merged", draft: true }], expect: "merged" },
  { name: "a closed PR is Closed even with failing checks", fn: "prStateId", args: [{ state: "closed", checksFailed: true }], expect: "closed" },
  { name: "a draft with conflicts is Draft", fn: "prStateId", args: [{ draft: true, merge: "conflicts" }], expect: "draft" },
  { name: "conflicts win over failing checks", fn: "prStateId", args: [{ merge: "conflicts", checksFailed: true }], expect: "conflicts" },
  { name: "failing checks win over a change request", fn: "prStateId", args: [{ checksFailed: true, review: "changes-requested" }], expect: "checks-failed" },
  { name: "a change request is Changes requested even when the merge is clean", fn: "prStateId", args: [{ review: "changes-requested", merge: "clean" }], expect: "changes-requested" },
  { name: "clean and approved is Ready", fn: "prStateId", args: [{ merge: "clean", review: "approved" }], expect: "ready" },
  { name: "clean with no review required is Ready", fn: "prStateId", args: [{ merge: "clean", review: "none" }], expect: "ready" },
  { name: "clean but a review still required is only Open", fn: "prStateId", args: [{ merge: "clean", review: "required" }], expect: "open" },
  { name: "approved but behind is only Open", fn: "prStateId", args: [{ merge: "other", review: "approved" }], expect: "open" },

  // gh's JSON
  { name: "a PR from gh becomes the neutral record", fn: "normaliseGithubPr", args: [RAW, "o/r"], expect: NORMAL },
  {
    name: "an in-progress check is not a failure, and no decision means none required",
    fn: "normaliseGithubPr",
    args: [{ number: 3, state: "OPEN", statusCheckRollup: [{ status: "IN_PROGRESS" }], mergeStateStatus: "CLEAN", reviewDecision: "" }, "o/r"],
    expect: { id: "o/r#3", number: 3, title: "", url: "", repository: "o/r", state: "open", draft: false, updatedAt: "", headBranch: "", headRepository: null, checksFailed: false, review: "none", merge: "clean" },
  },
  {
    name: "a check that reports through `state` can fail too",
    fn: "normaliseGithubPr",
    args: [{ number: 4, statusCheckRollup: [{ state: "ERROR" }] }, "o/r"],
    expect: { id: "o/r#4", number: 4, title: "", url: "", repository: "o/r", state: "open", draft: false, updatedAt: "", headBranch: "", headRepository: null, checksFailed: true, review: "none", merge: "other" },
  },
  { name: "something without a number is not a PR", fn: "normaliseGithubPr", args: [{ title: "x" }, "o/r"], expect: null },
  { name: "a list is parsed and a non-PR in it is dropped", fn: "parseGhList", args: [JSON.stringify([RAW, "x", {}]), "o/r"], expect: [NORMAL] },
  { name: "an empty list is no PRs", fn: "parseGhList", args: ["[]", "o/r"], expect: [] },
  { name: "text that is not JSON is a failure", fn: "parseGhList", args: ["oops", "o/r"], expect: { error: "failed: gh answered something that is not JSON" } },
  { name: "JSON that is not a list is a failure", fn: "parseGhList", args: ["{}", "o/r"], expect: { error: "failed: gh did not answer a list" } },
  {
    name: "the branch query lists every state and caps at 100",
    fn: "listArgs",
    args: ["o/r", "feat"],
    expect: ["pr", "list", "--repo", "o/r", "--head", "feat", "--state", "all", "--limit", "100", "--json", "id,number,title,url,state,isDraft,headRefName,headRepository,updatedAt,statusCheckRollup,reviewDecision,mergeStateStatus"],
  },
  { name: "gh exit 4 means not signed in", fn: "ghFailure", args: [{ code: 4, stderr: "" }], expect: "unauthenticated: gh is not signed in" },
  {
    name: "gh asking for auth login means not signed in",
    fn: "ghFailure",
    args: [{ code: 1, stderr: "To get started with GitHub CLI, please run:  gh auth login\n" }],
    expect: "unauthenticated: To get started with GitHub CLI, please run:  gh auth login",
  },
  { name: "any other gh failure keeps its message", fn: "ghFailure", args: [{ code: 1, stderr: "GraphQL: Could not resolve to a Repository\n" }], expect: "failed: GraphQL: Could not resolve to a Repository" },
  { name: "a silent failure still says something", fn: "ghFailure", args: [{ code: 1, stderr: "" }], expect: "failed: GitHub unavailable" },
  { name: "a program that is not there is missing", fn: "ghStartFailure", args: ["spawn gh ENOENT"], expect: "missing: gh is not installed" },
  { name: "no such file is missing too", fn: "ghStartFailure", args: ["No such file or directory"], expect: "missing: gh is not installed" },
  { name: "a timeout is a failure, not a missing gh", fn: "ghStartFailure", args: ["timed out after 30000ms"], expect: "failed: timed out after 30000ms" },

  // which PRs a checkout shows
  {
    name: "unrelated forks are left out, duplicates joined, and open beats merged",
    fn: "selectedNumbers",
    args: [
      [
        { id: "1", number: 1, state: "merged" },
        { id: "2", number: 2 },
        { id: "2", number: 2 },
        { id: "3", number: 3, headRepository: "stranger/fork" },
      ],
      { branch: "b", repositories: ["o/r"] },
    ],
    expect: [2],
  },
  {
    name: "several open PRs on a branch come newest first",
    fn: "selectedNumbers",
    args: [
      [
        { id: "a", number: 1, updatedAt: "2026-01-01" },
        { id: "b", number: 2, updatedAt: "2026-03-01" },
        { id: "c", number: 3, updatedAt: "2026-02-01" },
      ],
      { branch: "b", repositories: ["o/r"] },
    ],
    expect: [2, 3, 1],
  },
  {
    name: "with none open only the latest closed or merged one shows",
    fn: "selectedNumbers",
    args: [
      [
        { id: "a", number: 1, state: "merged", updatedAt: "2026-01-01" },
        { id: "b", number: 2, state: "closed", updatedAt: "2026-03-01" },
      ],
      { branch: "b", repositories: ["o/r"] },
    ],
    expect: [2],
  },
  {
    name: "a fork PR counts when the fork is one of the checkout's own remotes, whatever the case",
    fn: "selectedNumbers",
    args: [[{ id: "a", number: 5, headRepository: "ME/R" }], { branch: "b", repositories: ["o/r", "me/r"] }],
    expect: [5],
  },
  { name: "a PR whose head repository is gone is left out", fn: "selectedNumbers", args: [[{ id: "a", number: 5, headRepository: null }], { branch: "b", repositories: ["o/r"] }], expect: [] },
  { name: "a PR from another branch is left out", fn: "selectedNumbers", args: [[{ id: "a", number: 5, headBranch: "other" }], { branch: "b", repositories: ["o/r"] }], expect: [] },
  {
    name: "equal times keep the order they came in",
    fn: "selectedNumbers",
    args: [
      [
        { id: "a", number: 1, updatedAt: "2026-01-01" },
        { id: "b", number: 2, updatedAt: "2026-01-01" },
      ],
      { branch: "b", repositories: ["o/r"] },
    ],
    expect: [1, 2],
  },

  // the badge and the lines about it
  { name: "no PRs, no badge", fn: "describeBadge", args: [[], "Ctrl"], expect: null },
  {
    name: "one PR: state, number, tooltips with the open shortcut",
    fn: "describeBadge",
    args: [[{ number: 1 }], "Ctrl"],
    expect: { state: "open", number: "#1", tooltip: "o/r#1 · Open\nt", linkTooltip: "o/r#1 · Open\nt\nu\nCtrl-click to open", more: null },
  },
  {
    name: "a ready PR has a tick after its number",
    fn: "describeBadge",
    args: [[{ number: 7, merge: "clean", review: "approved" }], "Cmd"],
    expect: { state: "ready", number: "#7 ✓", tooltip: "o/r#7 · Ready to merge\nt", linkTooltip: "o/r#7 · Ready to merge\nt\nu\nCmd-click to open", more: null },
  },
  {
    name: "several PRs: the newest, and +N listing the others",
    fn: "describeBadge",
    args: [[{ number: 9, state: "merged" }, { number: 2 }, { number: 3, repository: "me/r", title: "other" }], "Ctrl"],
    expect: { state: "merged", number: "#9", tooltip: "o/r#9 · Merged\nt", linkTooltip: "o/r#9 · Merged\nt\nu\nCtrl-click to open", more: { text: "+2", tooltip: "o/r#2 · t\nme/r#3 · other" } },
  },
  {
    name: "a failed refresh with an older result keeps it and calls it stale",
    fn: "entryFailed",
    args: [{ prs: [{ number: 1 }], branch: "b", updated: 100 }, "b", { kind: "failed", message: "offline" }],
    expect: { prs: [{ number: 1 }], branch: "b", error: { kind: "failed", message: "offline" }, updated: 100 },
  },
  {
    name: "a failed refresh never carries an older branch's PR over",
    fn: "entryFailed",
    args: [{ prs: [{ number: 1 }], branch: "old", updated: 100 }, "new", { kind: "failed", message: "offline" }],
    expect: { prs: [], branch: "new", error: { kind: "failed", message: "offline" } },
  },
  { name: "a stale result is said to be stale", fn: "describeFailure", args: [{ prs: [{}], branch: "b", error: { kind: "failed", message: "offline" } }], expect: { text: "PR may be stale", tooltip: "PR refresh failed: offline" } },
  { name: "a failure with no earlier result is unavailable", fn: "describeFailure", args: [{ prs: [], branch: "b", error: { kind: "failed", message: "offline" } }], expect: { text: "PR unavailable", tooltip: "PR refresh failed: offline" } },
  { name: "a missing gh is the notice's business, not a line under a row", fn: "describeFailure", args: [{ prs: [], branch: "b", error: { kind: "missing", message: "gh is not installed" } }], expect: null },
  { name: "an entry with no error has no line", fn: "describeFailure", args: [{ prs: [], branch: "b" }], expect: null },
  { name: "a missing gh gives one notice", fn: "describeNotice", args: [[{ prs: [], branch: "a", error: { kind: "missing", message: "x" } }, { prs: [], branch: "b", error: { kind: "missing", message: "x" } }]], expect: { kind: "missing", text: "PR status needs the GitHub CLI (gh), which is not installed. See cli.github.com", command: null } },
  { name: "a signed-out gh gives the command to run", fn: "describeNotice", args: [[null, { prs: [], branch: "b", error: { kind: "unauthenticated", message: "x" } }]], expect: { kind: "unauthenticated", text: "PR status needs gh to be signed in. Run:", command: "gh auth login" } },
  { name: "missing outranks signed out", fn: "describeNotice", args: [[{ prs: [], branch: "a", error: { kind: "unauthenticated", message: "x" } }, { prs: [], branch: "b", error: { kind: "missing", message: "x" } }]], expect: { kind: "missing", text: "PR status needs the GitHub CLI (gh), which is not installed. See cli.github.com", command: null } },
  { name: "ordinary failures give no notice", fn: "describeNotice", args: [[{ prs: [], branch: "a", error: { kind: "failed", message: "x" } }]], expect: null },

  // which forge a remote belongs to
  { name: "an https GitHub remote", fn: "detectForge", args: ["https://github.com/owner/repo.git"], expect: { forge: "github", host: "github.com", repository: "owner/repo" } },
  { name: "an scp-style GitHub remote", fn: "detectForge", args: ["git@github.com:owner/repo.git"], expect: { forge: "github", host: "github.com", repository: "owner/repo" } },
  { name: "an ssh:// GitHub remote", fn: "detectForge", args: ["ssh://git@github.com/owner/repo.git"], expect: { forge: "github", host: "github.com", repository: "owner/repo" } },
  { name: "an ssh:// remote with a port", fn: "detectForge", args: ["ssh://git@github.com:22/owner/repo"], expect: { forge: "github", host: "github.com", repository: "owner/repo" } },
  { name: "a trailing slash and a capital host", fn: "detectForge", args: ["https://GitHub.com/owner/repo/"], expect: { forge: "github", host: "github.com", repository: "owner/repo" } },
  { name: "GitLab nests groups", fn: "detectForge", args: ["https://gitlab.com/group/sub/repo.git"], expect: { forge: "gitlab", host: "gitlab.com", repository: "group/sub/repo" } },
  { name: "a GitLab host by its name", fn: "detectForge", args: ["git@gitlab.example.org:team/app.git"], expect: { forge: "gitlab", host: "gitlab.example.org", repository: "team/app" } },
  { name: "another host is no known forge", fn: "detectForge", args: ["https://example.com/owner/repo"], expect: null },
  { name: "GitHub needs two parts", fn: "detectForge", args: ["https://github.com/owner"], expect: null },
  { name: "GitHub does not nest", fn: "detectForge", args: ["https://github.com/a/b/c"], expect: null },
  { name: "a local path is no remote", fn: "detectForge", args: ["/home/me/repo"], expect: null },
  { name: "a path with a space is refused", fn: "parseRemoteUrl", args: ["https://github.com/o/r r"], expect: null },
  { name: "a URL is split into host and path", fn: "parseRemoteUrl", args: ["https://github.com/o/r.git"], expect: { host: "github.com", path: ["o", "r"] } },
];
