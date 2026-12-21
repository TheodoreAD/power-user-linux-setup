// Cases for a space's checkout: which folder it describes, what git printed about it, and the branch
// shown beside the name. No Node imports: QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const SPACE = { id: "s", folder: "/work/a", machine: null, tabs: [{ id: "t1" }, { id: "t2" }] };

/** @type {GoldenCase[]} */
export const cases = [
  { name: "a space is its first pane's live folder", fn: "spaceFolder", args: [SPACE, [{ tab: "t2", cwd: "/work/a/sub" }, { tab: "t1", cwd: "/work/a/other" }]], expect: "/work/a/sub" },
  { name: "a pane with no folder is passed over", fn: "spaceFolder", args: [SPACE, [{ tab: "t1", cwd: null }, { tab: "t2", cwd: "/work/a/sub" }]], expect: "/work/a/sub" },
  { name: "a pane of another space does not count", fn: "spaceFolder", args: [SPACE, [{ tab: "elsewhere", cwd: "/x" }]], expect: "/work/a" },
  { name: "with no pane at all it is the space's own folder", fn: "spaceFolder", args: [SPACE, []], expect: "/work/a" },
  { name: "the key names the machine, so equal paths on two machines differ", fn: "placeKey", args: ["vps", "/a"], expect: '["vps","/a"]' },
  { name: "this computer is null in the key", fn: "placeKey", args: [null, "/a"], expect: '[null,"/a"]' },
  { name: "a key splits back", fn: "splitPlaceKey", args: ['["vps","/a"]'], expect: { machine: "vps", folder: "/a" } },
  { name: "the checkout key is the first pane's folder on the space's machine", fn: "checkoutKey", args: [{ ...SPACE, machine: "vps" }, [{ tab: "t1", cwd: "/work/b" }]], expect: '["vps","/work/b"]' },
  { name: "the live branch of the first pane wins", fn: "liveBranch", args: [SPACE, [{ tab: "t1", cwd: "/work/a", branch: "live" }], { '[null,"/work/a"]': { branch: "read" } }], expect: "live" },
  { name: "without a live branch the one git read is used", fn: "liveBranch", args: [SPACE, [{ tab: "t1", cwd: "/work/a", branch: null }], { '[null,"/work/a"]': { branch: "read" } }], expect: "read" },
  { name: "with neither there is no branch", fn: "liveBranch", args: [SPACE, [], {}], expect: null },

  {
    name: "a main checkout: name, branch, counts, and not linked",
    fn: "parseCheckout",
    args: [{ machine: null, top: "/work/repo\n", common: "/work/repo/.git\n", head: "refs/heads/main\n", counts: "2\t1\n" }],
    expect: { name: "repo", branch: "main", ahead: 2, behind: 1, repo: '[null,"/work/repo/.git"]', linked: false },
  },
  {
    name: "a linked worktree has its own top and the main repo's git dir",
    fn: "parseCheckout",
    args: [{ machine: null, top: "/work/wt", common: "/work/repo/.git", head: "refs/heads/feature/x", counts: "0 0" }],
    expect: { name: "repo", branch: "feature/x", ahead: 0, behind: 0, repo: '[null,"/work/repo/.git"]', linked: true },
  },
  {
    name: "a detached HEAD has no branch",
    fn: "parseCheckout",
    args: [{ machine: null, top: "/work/repo", common: "/work/repo/.git", head: null, counts: null }],
    expect: { name: "repo", branch: null, ahead: 0, behind: 0, repo: '[null,"/work/repo/.git"]', linked: false },
  },
  {
    name: "no upstream means no counts",
    fn: "parseCheckout",
    args: [{ machine: null, top: "/work/repo", common: "/work/repo/.git", head: "refs/heads/main", counts: null }],
    expect: { name: "repo", branch: "main", ahead: 0, behind: 0, repo: '[null,"/work/repo/.git"]', linked: false },
  },
  {
    name: "on another machine the repository key says so",
    fn: "parseCheckout",
    args: [{ machine: "vps", top: "/work/repo", common: "/work/repo/.git", head: "refs/heads/main", counts: "0 3" }],
    expect: { name: "repo", branch: "main", ahead: 0, behind: 3, repo: '["vps","/work/repo/.git"]', linked: false },
  },
  {
    name: "a bare repository is named for its folder without .git",
    fn: "parseCheckout",
    args: [{ machine: null, top: "/srv/x.git", common: "/srv/x.git", head: "refs/heads/main", counts: null }],
    expect: { name: "x", branch: "main", ahead: 0, behind: 0, repo: '[null,"/srv/x.git"]', linked: true },
  },

  { name: "an unusual branch shows beside the name", fn: "branchLabel", args: [{ branch: "feat" }, "repo"], expect: "feat" },
  { name: "main goes without saying", fn: "branchLabel", args: [{ branch: "main" }, "repo"], expect: null },
  { name: "master goes without saying", fn: "branchLabel", args: [{ branch: "master" }, "repo"], expect: null },
  { name: "a branch that repeats the name goes without saying", fn: "branchLabel", args: [{ branch: "repo" }, "repo"], expect: null },
  { name: "a detached HEAD says so", fn: "branchLabel", args: [{ branch: null }, "repo"], expect: "detached" },
  { name: "a space outside a repository has no branch", fn: "branchLabel", args: [null, "repo"], expect: null },
];
