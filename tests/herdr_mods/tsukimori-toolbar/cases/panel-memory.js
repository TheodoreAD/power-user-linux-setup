// Cases for the memory of which panel each space had open. A scenario is a list of looks at the layout,
// 300ms apart as the mod's timer makes them; each look answers the commands to run and whether the
// memory changed, and the scenario ends with what was remembered. The reboot cases are the reason the
// memory is kept by folder as well as by space id. No Node imports: QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const CHILDREN = ["files", "changes", "prs"];

/**
 * One look at the layout, with the panel in `active` and the container open unless `hidden`.
 * @param {Record<string, unknown>} over
 */
const sight = (over) => ({
  container: "panel",
  stack: "panel-body",
  spaceId: "a",
  machine: null,
  folder: "/work/a",
  panes: [],
  tabIds: ["t1"],
  hidden: false,
  active: "files",
  children: CHILDREN,
  ...over,
});

/** The key a space is remembered by, and the key of its place. */
const bySpace = (/** @type {string} */ id) => JSON.stringify(["panel", "panel-body", id]);
const byPlace = (/** @type {string} */ folder, /** @type {string | null} */ machine = null) =>
  JSON.stringify(["panel", "panel-body", machine, folder]);

const SELECT_CHANGES = 'layout.select {"stack":"panel-body","child":"changes"}';
const SHOW = 'layout.show {"id":"panel"}';
const HIDE = 'layout.hide {"id":"panel"}';
const NOTHING = { steps: [], changed: false };
const SAVED = { steps: [], changed: true };

/** @type {GoldenCase[]} */
export const cases = [
  // ---- the saved text
  { name: "nothing saved is no memory", fn: "parsePanels", args: [null], expect: {} },
  { name: "an empty file is no memory", fn: "parsePanels", args: [""], expect: {} },
  { name: "a half-written file is no memory", fn: "parsePanels", args: ['{"a": "fi'], expect: {} },
  { name: "a list is no memory", fn: "parsePanels", args: ["[1, 2]"], expect: {} },
  {
    name: "an entry that is not a panel or null is dropped, the rest kept",
    fn: "parsePanels",
    args: ['{"a": "files", "b": null, "c": 3, "d": ["x"]}'],
    expect: { a: "files", b: null },
  },

  // ---- the prop that turns the memory on
  { name: "no rememberPanels uses the panel and stack Herdr's own layouts have", fn: "parseRememberPanels", args: [null], expect: { target: { container: "panel", stack: "panel-body" } } },
  { name: "rememberPanels names the container and the stack", fn: "parseRememberPanels", args: [{ container: "drawer", stack: "drawer-body" }], expect: { target: { container: "drawer", stack: "drawer-body" } } },
  { name: "rememberPanels: false turns the memory off", fn: "parseRememberPanels", args: [false], expect: {} },
  { name: "half a rememberPanels is a problem and no memory", fn: "parseRememberPanels", args: [{ container: "drawer" }], expect: { problem: "rememberPanels must be { container, stack } or false" } },
  { name: "rememberPanels: true is not usable", fn: "parseRememberPanels", args: [true], expect: { problem: "rememberPanels must be { container, stack } or false" } },
  { name: "empty names are not usable", fn: "parseRememberPanels", args: [{ container: "", stack: "x" }], expect: { problem: "rememberPanels must be { container, stack } or false" } },

  // ---- the keys  { name: "a space's key is its container, stack and id", fn: "spaceKeyOf", args: [sight({})], expect: '["panel","panel-body","a"]' },
  { name: "a place is the machine and the space's folder", fn: "placeKeyOf", args: [sight({})], expect: '["panel","panel-body",null,"/work/a"]' },
  {
    name: "a place on another machine says which",
    fn: "placeKeyOf",
    args: [sight({ machine: "vps" })],
    expect: '["panel","panel-body","vps","/work/a"]',
  },
  {
    name: "a place is where the space's first terminal is now, not where the space was made",
    fn: "placeKeyOf",
    args: [sight({ panes: [{ tab: "t1", cwd: "/work/live" }, { tab: "t1", cwd: "/work/other" }] })],
    expect: '["panel","panel-body",null,"/work/live"]',
  },
  {
    name: "a pane of another space's tab does not count",
    fn: "placeKeyOf",
    args: [sight({ panes: [{ tab: "t9", cwd: "/elsewhere" }, { tab: "t1", cwd: null }] })],
    expect: '["panel","panel-body",null,"/work/a"]',
  },
  { name: "a space with no folder anywhere has no place", fn: "placeKeyOf", args: [sight({ folder: "" })], expect: null },

  // ---- scenarios
  {
    name: "the space the mod starts in is remembered as it is, and not changed",
    fn: "memoryRun",
    args: [{}, [{ now: 0, sight: sight({}) }, { now: 300, sight: sight({}) }]],
    expect: { ticks: [SAVED, NOTHING], panels: { [bySpace("a")]: "files", [byPlace("/work/a")]: "files" } },
  },
  {
    name: "a space not seen before, entered from another, has its panel closed",
    fn: "memoryRun",
    args: [{}, [{ now: 0, sight: sight({}) }, { now: 300, sight: sight({ spaceId: "b", folder: "/work/b" }) }]],
    expect: {
      ticks: [SAVED, { steps: [HIDE], changed: false }],
      panels: { [bySpace("a")]: "files", [byPlace("/work/a")]: "files" },
    },
  },
  {
    name: "once the layout shows the restore, the closed panel is remembered for the new space",
    fn: "memoryRun",
    args: [
      {},
      [
        { now: 0, sight: sight({}) },
        { now: 300, sight: sight({ spaceId: "b", folder: "/work/b" }) },
        { now: 600, sight: sight({ spaceId: "b", folder: "/work/b", hidden: true }) },
      ],
    ],
    expect: {
      ticks: [SAVED, { steps: [HIDE], changed: false }, SAVED],
      panels: {
        [bySpace("a")]: "files",
        [byPlace("/work/a")]: "files",
        [bySpace("b")]: null,
        [byPlace("/work/b")]: null,
      },
    },
  },
  {
    name: "returning to a space brings back the panel it had open",
    fn: "memoryRun",
    args: [
      { [bySpace("a")]: "changes", [byPlace("/work/a")]: "changes", [bySpace("b")]: null, [byPlace("/work/b")]: null },
      [
        { now: 0, sight: sight({ spaceId: "b", folder: "/work/b", hidden: true }) },
        { now: 300, sight: sight({ spaceId: "a", hidden: true }) },
        { now: 600, sight: sight({ spaceId: "a", active: "changes" }) },
      ],
    ],
    expect: {
      ticks: [NOTHING, { steps: [SELECT_CHANGES, SHOW], changed: false }, NOTHING],
      panels: { [bySpace("a")]: "changes", [byPlace("/work/a")]: "changes", [bySpace("b")]: null, [byPlace("/work/b")]: null },
    },
  },
  {
    name: "the panel on show is what is remembered, so choosing another panel is saved",
    fn: "memoryRun",
    args: [
      {},
      [
        { now: 0, sight: sight({}) },
        { now: 300, sight: sight({ active: "prs" }) },
      ],
    ],
    expect: {
      ticks: [SAVED, SAVED],
      panels: { [bySpace("a")]: "prs", [byPlace("/work/a")]: "prs" },
    },
  },
  {
    name: "closing the panel is remembered as closed",
    fn: "memoryRun",
    args: [
      {},
      [
        { now: 0, sight: sight({}) },
        { now: 300, sight: sight({ hidden: true }) },
      ],
    ],
    expect: { ticks: [SAVED, SAVED], panels: { [bySpace("a")]: null, [byPlace("/work/a")]: null } },
  },

  // the reason the memory is also kept by place
  {
    name: "after a reboot a space comes back under a new id and finds its panel by its folder",
    fn: "memoryRun",
    args: [
      { [bySpace("old-a")]: "changes", [byPlace("/work/a")]: "changes" },
      [{ now: 0, sight: sight({ spaceId: "new-a" }) }],
    ],
    expect: {
      ticks: [{ steps: [SELECT_CHANGES, SHOW], changed: false }],
      panels: { [bySpace("old-a")]: "changes", [byPlace("/work/a")]: "changes" },
    },
  },
  {
    name: "with no memory by place, a space with a new id would start with what is on show: that is why the place is kept",
    fn: "memoryRun",
    args: [{ [bySpace("old-a")]: "changes" }, [{ now: 0, sight: sight({ spaceId: "new-a" }) }]],
    expect: {
      ticks: [SAVED],
      panels: { [bySpace("old-a")]: "changes", [bySpace("new-a")]: "files", [byPlace("/work/a")]: "files" },
    },
  },
  {
    name: "the id is tried before the place",
    fn: "memoryRun",
    args: [
      { [bySpace("a")]: "prs", [byPlace("/work/a")]: "changes" },
      [{ now: 0, sight: sight({ active: "files" }) }],
    ],
    expect: {
      ticks: [{ steps: ['layout.select {"stack":"panel-body","child":"prs"}', SHOW], changed: false }],
      panels: { [bySpace("a")]: "prs", [byPlace("/work/a")]: "changes" },
    },
  },
  {
    name: "a place on another machine is another place",
    fn: "memoryRun",
    args: [
      { [byPlace("/work/a", "vps")]: "changes" },
      [{ now: 0, sight: sight({ spaceId: "x" }) }],
    ],
    expect: {
      ticks: [SAVED],
      panels: { [byPlace("/work/a", "vps")]: "changes", [bySpace("x")]: "files", [byPlace("/work/a")]: "files" },
    },
  },
  {
    name: "a panel that is no longer in the stack is not restored: the panel closes",
    fn: "memoryRun",
    args: [{ [bySpace("a")]: "issues" }, [{ now: 0, sight: sight({}) }]],
    expect: { ticks: [{ steps: [HIDE], changed: false }], panels: { [bySpace("a")]: "issues" } },
  },
  {
    name: "a restore is waited for: the old panel still on show is not saved over the choice",
    fn: "memoryRun",
    args: [
      { [bySpace("a")]: "changes" },
      [
        { now: 0, sight: sight({}) },
        { now: 300, sight: sight({}) },
        { now: 600, sight: sight({}) },
        { now: 900, sight: sight({ active: "changes" }) },
      ],
    ],
    expect: {
      ticks: [{ steps: [SELECT_CHANGES, SHOW], changed: false }, NOTHING, NOTHING, SAVED],
      panels: { [bySpace("a")]: "changes", [byPlace("/work/a")]: "changes" },
    },
  },
  {
    name: "a restore that never lands is given up after a second, and what is on show is saved",
    fn: "memoryRun",
    args: [
      { [bySpace("a")]: "changes" },
      [
        { now: 0, sight: sight({}) },
        { now: 999, sight: sight({}) },
        { now: 1000, sight: sight({}) },
      ],
    ],
    expect: {
      ticks: [{ steps: [SELECT_CHANGES, SHOW], changed: false }, NOTHING, SAVED],
      panels: { [bySpace("a")]: "files", [byPlace("/work/a")]: "files" },
    },
  },
  {
    name: "a space with no folder is remembered by its id alone",
    fn: "memoryRun",
    args: [{}, [{ now: 0, sight: sight({ folder: "" }) }]],
    expect: { ticks: [SAVED], panels: { [bySpace("a")]: "files" } },
  },
  {
    name: "two spaces in one folder: the place follows the one shown last",
    fn: "memoryRun",
    args: [
      {},
      [
        { now: 0, sight: sight({ spaceId: "a" }) },
        { now: 300, sight: sight({ spaceId: "b", active: "files" }) },
        { now: 600, sight: sight({ spaceId: "b", hidden: true }) },
      ],
    ],
    expect: {
      ticks: [SAVED, { steps: [], changed: true }, SAVED],
      panels: { [bySpace("a")]: "files", [bySpace("b")]: null, [byPlace("/work/a")]: null },
    },
  },
];
