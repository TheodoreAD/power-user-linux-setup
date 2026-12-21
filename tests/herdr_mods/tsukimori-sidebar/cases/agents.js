// Cases for the agents list: titles, ranks, sub-agents, pins, and the four ways of gathering agents.
// Several restate the upstream mod's own tests. No Node imports: QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const PROGRAM = { name: "Claude Code", key: "claude", icon: "icons/claude.svg", tint: true };
const agent = (/** @type {string} */ address, /** @type {object} */ over = {}) => ({
  address,
  pane: `p-${address}`,
  space: "s1",
  space_name: "Space 1",
  tab: `t-${address}`,
  tab_name: address,
  status: "idle",
  title: "",
  seq: 1,
  pinned: false,
  focused: false,
  program: PROGRAM,
  ...over,
});
const tabOf = (/** @type {string} */ id, /** @type {string} */ name, named = true) => ({ id, name, named, settled: false });
const space = (/** @type {string} */ id, /** @type {{ id: string, name: string, named: boolean, settled: boolean }[]} */ tabs) => ({ id, name: `Space ${id.slice(1)}`, tabs });
const NO_PROJECTS = { projects: [], assigned: [], folded: [] };
const base = (/** @type {object[]} */ agents, /** @type {object} */ over = {}) => ({
  agents,
  terminals: [],
  spaces: [],
  panes: [],
  sort: "priority",
  changes: {},
  parents: {},
  projects: NO_PROJECTS,
  ...over,
});
const live = (/** @type {string} */ address, /** @type {string | null} */ parent, /** @type {string} */ status) => ({ address, parent, state: "live", status });
const SECTIONS = { blocked: { id: "sec-4", label: "Needs you", status: "blocked" }, done: { id: "sec-3", label: "Done", status: "done" }, working: { id: "sec-2", label: "Working", status: "working" }, idle: { id: "sec-1", label: "Idle", status: null } };
const group = (/** @type {{ id: string, label: string, status: string | null }} */ g, /** @type {string[]} */ members) => ({ ...g, members });

/** @type {GoldenCase[]} */
export const cases = [
  { name: "a status glyph and its separator are dropped from a title", fn: "cleanTitle", args: ["✦  Working"], expect: "Working" },
  { name: "so is a spinner with a dash", fn: "cleanTitle", args: ["⠋ - Thinking"], expect: "Thinking" },
  { name: "Codex's blinking marker goes", fn: "cleanTitle", args: ["[ ! ] Codex"], expect: "Codex" },
  { name: "a title that starts with a bracket keeps it", fn: "cleanTitle", args: ["[web] login"], expect: "[web] login" },
  { name: "nothing is nothing", fn: "cleanTitle", args: [null], expect: "" },
  { name: "under a minute", fn: "formatAge", args: [59999], expect: "<1m" },
  { name: "minutes", fn: "formatAge", args: [300000], expect: "5m" },
  { name: "hours", fn: "formatAge", args: [7200000], expect: "2h" },
  { name: "just under a day is hours", fn: "formatAge", args: [86399999], expect: "23h" },
  { name: "days", fn: "formatAge", args: [259200000], expect: "3d" },

  { name: "a tab nobody named takes the agent's own title", fn: "tabTitle", args: [{ name: "2", named: false }, { title: "✦ Fixing the bug", terminal: "t1", program: PROGRAM }], expect: "Fixing the bug" },
  { name: "a tab somebody named keeps its name", fn: "tabTitle", args: [{ name: "mywork", named: true }, { title: "✦ Fixing the bug", terminal: "t1", program: PROGRAM }], expect: "mywork" },
  { name: "a tab named for its program still takes a telling title", fn: "tabTitle", args: [{ name: "Claude Code", named: true }, { title: "Fixing the bug", terminal: "t1", program: PROGRAM }], expect: "Fixing the bug" },
  { name: "a title that is the terminal's id tells nothing", fn: "tabTitle", args: [{ name: "2", named: false }, { title: "t1", terminal: "t1", program: PROGRAM }], expect: "2" },
  { name: "a path tells nothing", fn: "tabTitle", args: [{ name: "2", named: false }, { title: "~/code/x", terminal: "t1", program: PROGRAM }], expect: "2" },
  { name: "a user@host prompt tells nothing", fn: "tabTitle", args: [{ name: "2", named: false }, { title: "me@box: ~", terminal: "t1", program: PROGRAM }], expect: "2" },
  { name: "the program's own name tells nothing", fn: "tabTitle", args: [{ name: "2", named: false }, { title: "Claude Code", terminal: "t1", program: PROGRAM }], expect: "2" },

  { name: "a row is its tab's name", fn: "rowName", args: [agent("a1", { tab_name: "api", title: "✦ Doing" }), "label", "tab"], expect: "api" },
  { name: "or, by the setting, the terminal's live title", fn: "rowName", args: [agent("a1", { tab_name: "api", title: "✦ Doing" }), "label", "title"], expect: "Doing" },
  { name: "a title setting falls back to the tab when the title is empty", fn: "rowName", args: [agent("a1", { tab_name: "api", title: "" }), "label", "title"], expect: "api" },
  { name: "and the tab falls back to the label", fn: "rowName", args: [agent("a1", { tab_name: "", title: "" }), "from the tab", "tab"], expect: "from the tab" },

  { name: "a sub-agent's raw word is used when it has no pane", fn: "kidStatus", args: [{ address: "t2", status: "working" }, []], expect: "working" },
  { name: "a sub-agent is never done: it is idle", fn: "kidStatus", args: [{ address: "t2", status: "done" }, []], expect: "idle" },
  { name: "an error counts as blocked", fn: "kidStatus", args: [{ address: "t2", status: "error" }, []], expect: "blocked" },
  { name: "the listed status wins, still with done as idle", fn: "kidStatus", args: [{ address: "t2", status: "working" }, [["t2", "done"]]], expect: "idle" },
  { name: "the most urgent sub-agent state", fn: "topSubStatus", args: [["working", "blocked", "idle"]], expect: "blocked" },
  { name: "no sub-agents, no state", fn: "topSubStatus", args: [[]], expect: null },
  { name: "a folded header says its most urgent member", fn: "topMemberStatus", args: [["idle", "done", "working"]], expect: "done" },
  { name: "the four ways of gathering", fn: "agentSorts", args: [], expect: ["priority", "space", "main-space", "project"] },

  {
    name: "terminals are checked into the few facts that are used",
    fn: "parseTerminals",
    args: [[{ address: "t1", state: "live", status: "working", program: PROGRAM, parent: null }, { address: "t2", parent: "t1", state: "live" }, { state: "live" }, "x"]],
    expect: [
      { address: "t1", parent: null, live: true, program: "Claude Code", status: "working" },
      { address: "t2", parent: "t1", live: true, program: null, status: null },
    ],
  },
  {
    name: "live sub-agents are listed depth first with their tree lines, and a parked one is not",
    fn: "subAgentLines",
    args: [[{ address: "t2", parent: "t1", state: "live" }, { address: "t3", parent: "t1", state: "live" }, { address: "t4", parent: "t2", state: "live" }, { address: "t5", parent: "t1", state: "parked" }], "t1"],
    expect: ["├ t2", "│└ t4", "└ t3"],
  },
  { name: "a damaged parent chain that loops does not loop the list", fn: "subAgentLines", args: [[{ address: "t1", parent: "t2", state: "live" }, { address: "t2", parent: "t1", state: "live" }], "t1"], expect: ["└ t2"] },

  {
    name: "by priority: needs you, done, working, idle, each as its own section",
    fn: "agentsSummary",
    args: [base([agent("a1", { status: "working" }), agent("a2", { status: "blocked" }), agent("a3", { status: "idle" }), agent("a4", { status: "done" })])],
    expect: {
      count: 4,
      list: ["a2", "a4", "a1", "a3"],
      groups: [group(SECTIONS.blocked, ["a2"]), group(SECTIONS.done, ["a4"]), group(SECTIONS.working, ["a1"]), group(SECTIONS.idle, ["a3"])],
      labels: { a1: "Claude Code", a2: "Claude Code", a3: "Claude Code", a4: "Claude Code" },
    },
  },
  {
    name: "equal urgency goes by the latest change, then the latest sequence",
    fn: "agentsSummary",
    args: [base([agent("a1", { status: "working", seq: 1 }), agent("a2", { status: "working", seq: 2 }), agent("a3", { status: "working", seq: 3 })], { changes: { a1: { s: "working", at: 20 }, a2: { s: "working", at: 20 }, a3: { s: "working", at: 10 } } })],
    expect: { count: 3, list: ["a2", "a1", "a3"], groups: [group(SECTIONS.working, ["a2", "a1", "a3"])], labels: { a1: "Claude Code", a2: "Claude Code", a3: "Claude Code" } },
  },
  {
    name: "a pinned agent comes first whatever its state",
    fn: "agentsSummary",
    args: [base([agent("a1", { status: "blocked" }), agent("a2", { status: "idle", pinned: true })])],
    expect: { count: 2, list: ["a2", "a1"], groups: [{ id: "pinned", label: "Pinned", status: null, members: ["a2"] }, group(SECTIONS.blocked, ["a1"])], labels: { a1: "Claude Code", a2: "Claude Code" } },
  },
  {
    name: "an agent is as urgent as its most urgent sub-agent",
    fn: "agentsSummary",
    args: [base([agent("a1", { status: "idle" }), agent("a2", { status: "working" })], { terminals: [live("s9", "a1", "blocked")] })],
    expect: { count: 2, list: ["a1", "a2"], groups: [group(SECTIONS.blocked, ["a1"]), group(SECTIONS.working, ["a2"])], labels: { a1: "Claude Code", a2: "Claude Code" } },
  },
  {
    name: "a kept sub-agent shows once, under its parent, unless it is pinned",
    fn: "agentsSummary",
    args: [base([agent("a1", { status: "working" }), agent("a2", { status: "working" }), agent("a3", { status: "working", pinned: true })], { terminals: [live("a2", "a1", "working"), live("a3", "a1", "working")] })],
    expect: { count: 2, list: ["a3", "a1"], groups: [{ id: "pinned", label: "Pinned", status: null, members: ["a3"] }, group(SECTIONS.working, ["a1"])], labels: { a1: "Claude Code", a3: "Claude Code" } },
  },
  {
    name: "by space: agents of one space are together, in the order the spaces first appear",
    fn: "agentsSummary",
    args: [base([agent("a1", { space: "s1", space_name: "One" }), agent("a2", { space: "s2", space_name: "Two" }), agent("a3", { space: "s1", space_name: "One" })], { sort: "space" })],
    expect: { count: 3, list: ["a1", "a3", "a2"], groups: [{ id: "sp-s1", label: "One", status: null, members: ["a1", "a3"] }, { id: "sp-s2", label: "Two", status: null, members: ["a2"] }], labels: { a1: "Claude Code", a2: "Claude Code", a3: "Claude Code" } },
  },
  {
    name: "by main space: a worktree's agents go with its main checkout's, a space with no parent is its own group",
    fn: "agentsSummary",
    args: [base([agent("a1", { space: "s1", space_name: "repo" }), agent("a2", { space: "s3", space_name: "solo" }), agent("a3", { space: "s2", space_name: "feature" })], { sort: "main-space", parents: { s1: { key: "R", label: "repo" }, s2: { key: "R", label: "repo" } } })],
    expect: { count: 3, list: ["a1", "a3", "a2"], groups: [{ id: "repo-R", label: "repo", status: null, members: ["a1", "a3"] }, { id: "sp-s3", label: "solo", status: null, members: ["a2"] }], labels: { a1: "Claude Code", a2: "Claude Code", a3: "Claude Code" } },
  },
  {
    name: "without parents published, main space grouping falls back to each space",
    fn: "agentsSummary",
    args: [base([agent("a1", { space: "s1", space_name: "One" }), agent("a2", { space: "s2", space_name: "Two" })], { sort: "main-space" })],
    expect: { count: 2, list: ["a1", "a2"], groups: [{ id: "sp-s1", label: "One", status: null, members: ["a1"] }, { id: "sp-s2", label: "Two", status: null, members: ["a2"] }], labels: { a1: "Claude Code", a2: "Claude Code" } },
  },
  {
    name: "by project: Main first, then the projects in their order, whatever order the agents are in",
    fn: "agentsSummary",
    args: [
      base([agent("a2", { space: "s2", space_name: "Two" }), agent("a1", { space: "s1", space_name: "One" })], {
        sort: "project",
        projects: { projects: [{ id: "p1", name: "Work" }], assigned: [{ space: "s2", machine: null, folder: "/x", project: "p1" }], folded: [] },
      }),
    ],
    expect: { count: 2, list: ["a1", "a2"], groups: [{ id: "project-main", label: "Main", status: null, members: ["a1"] }, { id: "project-p1", label: "Work", status: null, members: ["a2"] }], labels: { a1: "Claude Code", a2: "Claude Code" } },
  },
  {
    name: "two agents in one tab are called by their own titles",
    fn: "agentsSummary",
    args: [base([agent("a1", { tab: "t1", title: "✦ Fixing" }), agent("a2", { tab: "t1", title: "✦ Testing" })], { spaces: [space("s1", [tabOf("t1", "API")])] })],
    expect: { count: 2, list: ["a1", "a2"], groups: [group(SECTIONS.idle, ["a1", "a2"])], labels: { a1: "Fixing", a2: "Testing" } },
  },
  {
    name: "one agent in a named tab is called by the tab",
    fn: "agentsSummary",
    args: [base([agent("a1", { tab: "t1", title: "✦ Fixing" })], { spaces: [space("s1", [tabOf("t1", "API")])] })],
    expect: { count: 1, list: ["a1"], groups: [group(SECTIONS.idle, ["a1"])], labels: { a1: "API" } },
  },

  { name: "a new agent is stamped now", fn: "stampAgentChanges", args: [{}, [agent("a1", { status: "working" })], 500], expect: { changes: { a1: { s: "working", at: 500 } }, dirty: true } },
  { name: "the same state is not a change", fn: "stampAgentChanges", args: [{ a1: { s: "working", at: 5 } }, [agent("a1", { status: "working" })], 500], expect: { changes: { a1: { s: "working", at: 5 } }, dirty: false } },
  { name: "looking at a finished agent is not a change", fn: "stampAgentChanges", args: [{ a1: { s: "idle", at: 5 } }, [agent("a1", { status: "done" })], 500], expect: { changes: { a1: { s: "idle", at: 5 } }, dirty: false } },
  { name: "an agent that is gone and old is forgotten", fn: "stampAgentChanges", args: [{ gone: { s: "idle", at: 0 }, a1: { s: "idle", at: 5 } }, [agent("a1", { status: "working" })], 2682000000], expect: { changes: { a1: { s: "working", at: 2682000000 } }, dirty: true } },
];
