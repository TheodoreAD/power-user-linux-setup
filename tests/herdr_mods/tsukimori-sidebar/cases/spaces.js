// Cases for the spaces list: worktrees nested under their main space, Herdr's order made to agree, the
// sort modes, and scrolling the shown space into view. No Node imports: QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const MAIN = { repo: '[null,"/w/repo/.git"]', linked: false };
const WT = { repo: '[null,"/w/repo/.git"]', linked: true };
const tab = (/** @type {string} */ id) => ({ id });
const space = (/** @type {string} */ id) => ({ id, tabs: [tab(`${id}-t`)] });
const SPACES = [space("a"), space("b"), space("c")];

/** @type {GoldenCase[]} */
export const cases = [
  { name: "a worktree sits under its main space", fn: "nestIds", args: [[{ id: "child", git: WT }, { id: "main", git: MAIN }, { id: "other", git: null }]], expect: ["main", "└─child", "other"] },
  { name: "several worktrees: all but the last branch", fn: "nestIds", args: [[{ id: "main", git: MAIN }, { id: "a", git: WT }, { id: "b", git: WT }]], expect: ["main", "├─a", "└─b"] },
  { name: "a worktree with no open main space stays where it is", fn: "nestIds", args: [[{ id: "w", git: WT }, { id: "x", git: null }]], expect: ["w", "x"] },
  {
    name: "a worktree on another machine is not nested under a main space here",
    fn: "nestIds",
    args: [[{ id: "main", git: MAIN }, { id: "remote", git: { repo: '["server","/w/repo/.git"]', linked: true } }]],
    expect: ["main", "remote"],
  },
  { name: "two main spaces of one repository: the worktrees follow the first", fn: "nestIds", args: [[{ id: "m1", git: MAIN }, { id: "m2", git: MAIN }, { id: "wt", git: WT }]], expect: ["m1", "└─wt", "m2"] },
  { name: "the main row says how many worktrees hang from it", fn: "nestDetail", args: [[{ id: "main", git: MAIN }, { id: "wt", git: WT }]], expect: [{ id: "main", tree: null, kids: 1 }, { id: "wt", tree: "└─", kids: 0 }] },

  { name: "a main space dragged down lands after the group it is dropped on, with its worktrees", fn: "groupOrder", args: [[{ id: "a", tree: null }, { id: "a1", tree: "└─" }, { id: "b", tree: null }, { id: "c", tree: null }], "a", "b"], expect: ["b", "a", "a1", "c"] },
  { name: "dragged up it lands before the group", fn: "groupOrder", args: [[{ id: "a", tree: null }, { id: "b", tree: null }, { id: "c", tree: null }, { id: "c1", tree: "└─" }], "c", "a"], expect: ["c", "c1", "a", "b"] },
  { name: "a drop on a worktree is a drop on its main space", fn: "groupOrder", args: [[{ id: "a", tree: null }, { id: "b", tree: null }, { id: "b1", tree: "└─" }], "a", "b1"], expect: ["b", "b1", "a"] },
  { name: "a worktree cannot be dragged, nor a space dropped on itself", fn: "groupOrder", args: [[{ id: "a", tree: null }, { id: "a1", tree: "└─" }, { id: "b", tree: null }], "a1", "b"], expect: ["a", "a1", "b"] },
  { name: "already in the list's order: no moves", fn: "planMoves", args: [["a", "b", "c"], ["a", "b", "c"]], expect: [] },
  { name: "one move brings a main space before its worktree", fn: "planMoves", args: [["child", "main", "other"], ["main", "child", "other"]], expect: [{ id: "main", index: 1 }] },
  { name: "the batch counts the moves made before it", fn: "planMoves", args: [["c", "a", "b"], ["a", "b", "c"]], expect: [{ id: "a", index: 1 }, { id: "b", index: 2 }] },
  { name: "an id the list has and Herdr does not is skipped", fn: "planMoves", args: [["a"], ["a", "ghost"]], expect: [] },

  {
    name: "each space's main space, for grouping agents: the main checkout, else the folder",
    fn: "spaceParents",
    args: [
      [
        { id: "main", name: "repo", git: MAIN },
        { id: "wt", name: "feature", git: WT },
        { id: "orphan", name: "x", git: { repo: '[null,"/w/solo/.git"]', linked: true } },
        { id: "plain", name: "p", git: null },
      ],
    ],
    expect: { main: { key: '[null,"/w/repo/.git"]', label: "repo" }, wt: { key: '[null,"/w/repo/.git"]', label: "repo" }, orphan: { key: '[null,"/w/solo/.git"]', label: "solo" } },
  },

  { name: "Manual keeps Herdr's order", fn: "sortedIds", args: [SPACES, { "a-t": { s: null, at: 5 } }, { mode: "manual" }, [{ id: "a", tree: null }, { id: "b", tree: null }, { id: "c", tree: null }]], expect: { ids: ["a", "b", "c"], frozen: null } },
  {
    name: "Recent puts the latest change first, quiet spaces after in Herdr's order",
    fn: "sortedIds",
    args: [SPACES, { "a-t": { s: null, at: 10 }, "b-t": { s: null, at: 50 } }, { mode: "recent" }, [{ id: "a", tree: null }, { id: "b", tree: null }, { id: "c", tree: null }]],
    expect: { ids: ["b", "a", "c"], frozen: ["b", "a", "c"] },
  },
  { name: "with no change anywhere Recent is Herdr's order", fn: "sortedIds", args: [SPACES, {}, { mode: "recent" }, [{ id: "a", tree: null }, { id: "b", tree: null }, { id: "c", tree: null }]], expect: { ids: ["a", "b", "c"], frozen: ["a", "b", "c"] } },
  {
    name: "a worktree stays under its main space, which sorts by the latest change in either",
    fn: "sortedIds",
    args: [SPACES, { "a-t": { s: null, at: 10 }, "b-t": { s: null, at: 50 }, "c-t": { s: null, at: 90 } }, { mode: "recent" }, [{ id: "a", tree: null }, { id: "c", tree: "└─" }, { id: "b", tree: null }]],
    expect: { ids: ["a", "c", "b"], frozen: ["a", "b"] },
  },
  {
    name: "while a row is pressed the order holds still",
    fn: "sortedIds",
    args: [SPACES, { "c-t": { s: null, at: 99 } }, { mode: "recent", pressed: true, frozen: ["a", "b", "c"] }, [{ id: "a", tree: null }, { id: "b", tree: null }, { id: "c", tree: null }]],
    expect: { ids: ["a", "b", "c"], frozen: ["a", "b", "c"] },
  },
  {
    name: "pressed with nothing held yet, it sorts as usual",
    fn: "sortedIds",
    args: [SPACES, { "c-t": { s: null, at: 99 } }, { mode: "recent", pressed: true, frozen: null }, [{ id: "a", tree: null }, { id: "b", tree: null }, { id: "c", tree: null }]],
    expect: { ids: ["c", "a", "b"], frozen: ["c", "a", "b"] },
  },
  { name: "the sort is read from shared state", fn: "spaceSortOf", args: ["recent", "manual"], expect: "recent" },
  { name: "nonsense falls back to the setting's choice", fn: "spaceSortOf", args: ["nonsense", "recent"], expect: "recent" },
  { name: "no choice and no setting is Manual", fn: "spaceSortOf", args: [null, "manual"], expect: "manual" },

  {
    name: "a tab seen for the first time starts at Herdr's own stamp, not now",
    fn: "stampChanges",
    args: [{}, [{ tabs: [{ id: "t", status: "working", changed_at: 40, working_since: 60 }] }], 1000],
    expect: { changes: { t: { s: "working", at: 60 } }, dirty: true },
  },
  { name: "the same state is not a change", fn: "stampChanges", args: [{ t: { s: "working", at: 5 } }, [{ tabs: [{ id: "t", status: "working", changed_at: null, working_since: null }] }], 1000], expect: { changes: { t: { s: "working", at: 5 } }, dirty: false } },
  { name: "a new state is stamped now", fn: "stampChanges", args: [{ t: { s: "idle", at: 5 } }, [{ tabs: [{ id: "t", status: "working", changed_at: null, working_since: null }] }], 1000], expect: { changes: { t: { s: "working", at: 1000 } }, dirty: true } },
  { name: "looking at a finished agent is not a change: done counts as idle", fn: "stampChanges", args: [{ t: { s: "idle", at: 5 } }, [{ tabs: [{ id: "t", status: "done", changed_at: null, working_since: null }] }], 1000], expect: { changes: { t: { s: "idle", at: 5 } }, dirty: false } },
  {
    name: "a vanished tab is forgotten only once it is thirty days old",
    fn: "stampChanges",
    args: [{ gone: { s: "idle", at: 0 }, recent: { s: "idle", at: 2680000000 } }, [{ tabs: [{ id: "t", status: "working", changed_at: null, working_since: null }] }], 2682000000],
    expect: { changes: { recent: { s: "idle", at: 2680000000 }, t: { s: "working", at: 0 } }, dirty: true },
  },
  { name: "damaged saved stamps are dropped one by one", fn: "readChanges", args: [{ a: { s: "idle", at: 5 }, b: { s: 5, at: 1 }, c: "x", d: { s: null, at: 2 }, e: { s: "idle", at: "no" } }], expect: { a: { s: "idle", at: 5 }, d: { s: null, at: 2 } } },
  { name: "saved stamps that are not an object are none", fn: "readChanges", args: [[1]], expect: {} },
  { name: "a space's latest change is its newest tab's", fn: "sinceOf", args: [{ tabs: [{ id: "a" }, { id: "b" }] }, { a: { s: null, at: 5 }, b: { s: null, at: 9 } }], expect: 9 },
  { name: "a space nothing is known of is 0", fn: "sinceOf", args: [{ tabs: [{ id: "a" }] }, {}], expect: 0 },

  { name: "a change from the keyboard scrolls the shown space into view", fn: "stepReveal", args: [{ lastShown: "x", revealing: false }, { shown: "a", now: 5000, clickedAt: -1e15, at: 3 }], expect: { state: { lastShown: "a", revealing: false }, scrollTo: 3 } },
  { name: "a change that follows a press in the list does not scroll", fn: "stepReveal", args: [{ lastShown: "x", revealing: false }, { shown: "a", now: 5000, clickedAt: 4500, at: 3 }], expect: { state: { lastShown: "a", revealing: false }, scrollTo: null } },
  { name: "a shown space that is not listed waits", fn: "stepReveal", args: [{ lastShown: "x", revealing: false }, { shown: "a", now: 5000, clickedAt: -1e15, at: null }], expect: { state: { lastShown: "a", revealing: true }, scrollTo: null } },
  { name: "and scrolls once it is listed", fn: "stepReveal", args: [{ lastShown: "a", revealing: true }, { shown: "a", now: 6000, clickedAt: -1e15, at: 2 }], expect: { state: { lastShown: "a", revealing: false }, scrollTo: 2 } },
  { name: "no change, no scroll", fn: "stepReveal", args: [{ lastShown: "a", revealing: false }, { shown: "a", now: 6000, clickedAt: -1e15, at: 2 }], expect: { state: { lastShown: "a", revealing: false }, scrollTo: null } },
  { name: "no shown space, nothing to reveal", fn: "stepReveal", args: [{ lastShown: "a", revealing: false }, { shown: null, now: 6000, clickedAt: -1e15, at: null }], expect: { state: { lastShown: null, revealing: false }, scrollTo: null } },
];

