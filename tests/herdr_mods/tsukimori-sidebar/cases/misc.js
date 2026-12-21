// Cases for the Spaces tab's tree, space colours and the layout lookups. No Node imports.

/** @import { GoldenCase } from "../../golden-runner.js" */

const tab = (/** @type {string} */ id, settled = false) => ({ id, name: id, named: false, settled });
const SPACE = { id: "s1", name: "One", tabs: [tab("t1"), tab("t2"), tab("t3", true)] };
const ag = (/** @type {string} */ address, /** @type {string} */ tabId, /** @type {object} */ over = {}) => ({ address, tab: tabId, space: "s1", focused: false, ...over });
const VIEW = { groups: [], model: [ag("a1", "t1"), ag("a2", "t1")] };
const MAIN = { tree: null, kids: 0 };

/** @type {GoldenCase[]} */
export const cases = [
  {
    name: "a tab with agents shows them, any other tab shows itself, a put-away tab shows nothing",
    fn: "treeSummary",
    args: [VIEW, SPACE, MAIN],
    expect: [
      { what: "a1", lines: "·", subLines: "·" },
      { what: "a2", lines: "·", subLines: "·" },
      { what: "tab t2", lines: "·", subLines: "·" },
    ],
  },
  {
    name: "a main space with worktrees indents its own tabs the same, with no line of its own to carry on",
    fn: "treeSummary",
    args: [VIEW, SPACE, { tree: null, kids: 1 }],
    expect: [
      { what: "a1", lines: "·", subLines: "·" },
      { what: "a2", lines: "·", subLines: "·" },
      { what: "tab t2", lines: "·", subLines: "·" },
    ],
  },
  { name: "a worktree that is not the last lets its line pass by its tabs, which add only an indent", fn: "treeSummary", args: [{ groups: [], model: [] }, { id: "w", name: "w", tabs: [tab("t2")] }, { tree: "├─", kids: 0 }], expect: [{ what: "tab t2", lines: "│·", subLines: "│·" }] },
  { name: "the last worktree has no line to pass, so its tabs sit in blank columns", fn: "treeSummary", args: [{ groups: [], model: [] }, { id: "w", name: "w", tabs: [tab("t2")] }, { tree: "└─", kids: 0 }], expect: [{ what: "tab t2", lines: "··", subLines: "··" }] },
  {
    name: "a pinned agent is not under its space, and its tab does not show as a plain tab either",
    fn: "treeSummary",
    args: [{ groups: [{ id: "pinned", label: "Pinned", status: null, members: [ag("a1", "t1")] }], model: [ag("a1", "t1")] }, { id: "s1", name: "One", tabs: [tab("t1")] }, MAIN],
    expect: [],
  },
  {
    name: "next-agent follows the pinned agents, then each drawn space in turn",
    fn: "orderOf",
    args: [
      { groups: [{ id: "pinned", label: "Pinned", status: null, members: [ag("p", "tp", { space: "s0" })] }], model: [ag("p", "tp", { space: "s0" }), ag("a1", "t1"), ag("a2", "t2")] },
      [{ space: SPACE }],
    ],
    expect: ["p", "a1", "a2"],
  },
  { name: "the space holding the focused agent leaves the lit row to it", fn: "quiet", args: [{ groups: [], model: [ag("a1", "t1", { focused: true })] }, SPACE, null], expect: true },
  { name: "so does the space whose plain tab is the shown one", fn: "quiet", args: [VIEW, SPACE, "t2"], expect: true },
  { name: "a shown tab that has an agent does not", fn: "quiet", args: [VIEW, SPACE, "t1"], expect: false },
  { name: "a space with nothing shown is lit itself", fn: "quiet", args: [VIEW, SPACE, "elsewhere"], expect: false },

  { name: "a tab shows its program's icon", fn: "tabIconOf", args: [{ icon: "icons/nvim.svg", tint: true }, [], {}, {}], expect: { icon: "icons/nvim.svg", tint: true } },
  { name: "a mod pane's own published head, in colour when it says so", fn: "tabIconOf", args: [null, [{ pane: "p1", tab: "t", terminal: null, focused: false, title: "", program: null, mod: "files" }], { p1: { icon: "x.svg", color: "#fff" } }, { files: "m.svg" }], expect: { icon: "x.svg", tint: false } },
  { name: "a head with no colour is tinted", fn: "tabIconOf", args: [null, [{ pane: "p1", tab: "t", terminal: null, focused: false, title: "", program: null, mod: "files" }], { p1: { icon: "x.svg" } }, {}], expect: { icon: "x.svg", tint: true } },
  { name: "without a head, the icon the mod publishes", fn: "tabIconOf", args: [null, [{ pane: "p1", tab: "t", terminal: null, focused: false, title: "", program: null, mod: "files" }], {}, { files: "m.svg" }], expect: { icon: "m.svg", tint: true } },
  {
    name: "a split mod tab shows the head any of its panes published",
    fn: "tabIconOf",
    args: [
      null,
      [{ pane: "p1", tab: "t", terminal: null, focused: false, title: "", program: null, mod: "files" }, { pane: "p2", tab: "t", terminal: null, focused: false, title: "", program: null, mod: "changes" }],
      { p2: { icon: "y.svg" } },
      {},
    ],
    expect: { icon: "y.svg", tint: true },
  },
  { name: "a tab with neither keeps the gap", fn: "tabIconOf", args: [null, [], {}, {}], expect: null },

  { name: "every space gets the least used colour, in the palette's order", fn: "dealColours", args: [{}, [{ id: "a", name: "A" }, { id: "b", name: "B" }]], expect: { colours: { a: "ansi6", b: "ansi3" }, changed: true } },
  { name: "the colour of a closed space is forgotten and its hue is free again", fn: "dealColours", args: [{ a: "ansi6", z: "ansi3" }, [{ id: "a", name: "A" }, { id: "b", name: "B" }]], expect: { colours: { a: "ansi6", b: "ansi3" }, changed: true } },
  { name: "nothing to change is not a change", fn: "dealColours", args: [{ a: "ansi6", b: "ansi3" }, [{ id: "a", name: "A" }, { id: "b", name: "B" }]], expect: { colours: { a: "ansi6", b: "ansi3" }, changed: false } },
  { name: "the home space has no colour of its own", fn: "dealColours", args: [{}, [{ id: "h", name: "~" }]], expect: { colours: {}, changed: false } },
  { name: "damaged colours are dropped", fn: "readColours", args: [{ a: "ansi1", b: 5, c: "" }], expect: { a: "ansi1" } },
  { name: "a colour name is one strong hue", fn: "fillOf", args: ["ansi3", {}], expect: "#e3814f" },
  { name: "a hex colour is itself", fn: "fillOf", args: ["#112233", {}], expect: "#112233" },
  { name: "a name that is not one of the six comes from the theme", fn: "fillOf", args: ["ansi9", { ansi9: "#abcdef" }], expect: "#abcdef" },
  { name: "no colour is teal", fn: "fillOf", args: [null, {}], expect: "#22a99a" },
  { name: "a name nobody knows has no fill", fn: "fillOf", args: ["ansi12", {}], expect: null },
  { name: "the wash is the colour at hex 30", fn: "washOf", args: ["#22a99a"], expect: "#22a99a30" },
  { name: "a short hex colour has no wash", fn: "washOf", args: ["#fff"], expect: null },
  { name: "no fill has no wash", fn: "washOf", args: [null], expect: null },

  { name: "the panel is found in the tree, shown", fn: "findPanel", args: [{ id: "root", children: [{ id: "work", children: [{ id: "panel" }] }] }, "panel"], expect: { id: "panel", hidden: false } },
  { name: "and hidden when the layout says so", fn: "findPanel", args: [{ id: "root", children: [{ id: "panel", hidden: true }] }, "panel"], expect: { id: "panel", hidden: true } },
  { name: "a layout without it has none", fn: "findPanel", args: [{ id: "root", children: [] }, "panel"], expect: null },
  { name: "a node's pixel size", fn: "pixelSize", args: [{ id: "root", children: [{ id: "sidebar", size: { px: 268 } }] }, "sidebar"], expect: 268 },
  { name: "a node with a weight has no pixel size", fn: "pixelSize", args: [{ id: "root", children: [{ id: "sidebar", size: { weight: 1 } }] }, "sidebar"], expect: null },
];
