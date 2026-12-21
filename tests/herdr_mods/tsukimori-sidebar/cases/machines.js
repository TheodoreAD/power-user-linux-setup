// Cases for remote machines: what `hc machine ls` gives, what a header says and offers, and what a
// group shows while its machine's layout is loading or cannot be read. No Node imports.

/** @import { GoldenCase } from "../../golden-runner.js" */

const profile = (/** @type {string} */ name, /** @type {string} */ state, /** @type {object} */ more = {}) => ({ name, state, why: null, stopsAtLogout: false, ...more });
const space = (/** @type {string} */ id, /** @type {string | null} */ machine) => ({ id, machine });
const row = (/** @type {string} */ id, /** @type {string | null} */ machine) => ({ space: space(id, machine) });
const layout = (/** @type {string | null} */ name, /** @type {string} */ state) => ({ name, layout: state });

const FULL = { name: "vps", state: null, why: null, via: null, target: null, session: null, temporary: false, stopsAtLogout: false };

/** @type {GoldenCase[]} */
export const cases = [
  {
    name: "the machine list drops temporary machines and what is not a machine",
    fn: "parseMachines",
    args: [JSON.stringify({ machines: [{ name: "vps", state: "connected", keeps_running_after_logout: false }, { name: "tmp", temporary: true }, { state: "x" }] })],
    expect: [{ ...FULL, state: "connected", stopsAtLogout: true }],
  },
  { name: "output that is not JSON is no machines", fn: "parseMachines", args: ["nope"], expect: [] },
  { name: "a machine whose core is another one is rebuilt", fn: "isRebuilt", args: [{ state: "unreachable", why: 'a different core answers there ("abc")' }], expect: true },
  { name: "an unreachable machine for any other reason is not", fn: "isRebuilt", args: [{ state: "unreachable", why: "no route" }], expect: false },
  { name: "no machine is not rebuilt", fn: "isRebuilt", args: [null], expect: false },
  { name: "a machine waiting for a password shows the login command", fn: "loginCommand", args: [{ name: "vps", state: "needs_login" }], expect: "hc machine login vps" },
  { name: "a connected one needs none", fn: "loginCommand", args: [{ name: "vps", state: "connected" }], expect: null },
  {
    name: "reconnecting removes the profile and adds it again through its jump host, with the session",
    fn: "reconnectCommands",
    args: [{ ...FULL, name: "win", via: "jump", target: "user@host", session: "main" }],
    expect: [["machine", "rm", "win"], ["machine", "add", "--via", "user@host", "--name", "win", "--session", "main"]],
  },
  { name: "a direct machine is added by its target", fn: "reconnectCommands", args: [{ ...FULL, name: "win", target: "user@host" }], expect: [["machine", "rm", "win"], ["machine", "add", "user@host", "--name", "win"]] },
  {
    name: "a saved repair is read with nothing busy, and a repair for the wrong machine is dropped",
    fn: "readRepairs",
    args: [{ win: { machine: { name: "win", state: "unreachable" }, removed: true, busy: true, error: "x" }, bad: { machine: { name: "other" } }, x: 5 }],
    expect: { win: { machine: { ...FULL, name: "win", state: "unreachable" }, removed: true, busy: false, error: "x" } },
  },

  { name: "a machine whose layout says loading is loading", fn: "isLoading", args: ["vps", [layout("vps", "loading")], [], [], []], expect: true },
  { name: "a ready layout with every space drawn is not", fn: "isLoading", args: ["vps", [layout("vps", "ready")], [], [space("r", "vps")], ["r"]], expect: false },
  { name: "a connected machine that has not answered yet is loading", fn: "isLoading", args: ["vps", [], [profile("vps", "connected")], [], []], expect: true },
  { name: "a space not yet drawn means loading", fn: "isLoading", args: ["vps", [layout("vps", "ready")], [], [space("r", "vps")], []], expect: true },
  { name: "an unavailable layout is not loading", fn: "isLoading", args: ["vps", [layout("vps", "unavailable")], [profile("vps", "unreachable")], [], []], expect: false },

  {
    name: "this computer alone has no header",
    fn: "groupsSummary",
    args: [{ rows: [row("a", null), row("b", null)], profiles: [], layouts: [layout(null, "ready")], folded: [], shown: ["a", "b"], spaces: [space("a", null), space("b", null)] }],
    expect: [{ machine: null, title: null, stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: ["a", "b"], placeholder: null }],
  },
  { name: "this computer alone, before its layout is read", fn: "groupsSummary", args: [{ rows: [], profiles: [], layouts: [layout(null, "loading")], folded: [], shown: [], spaces: [] }], expect: [{ machine: null, title: null, stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "loading" }] },
  {
    name: "a remote machine gets a header and its own rows",
    fn: "groupsSummary",
    args: [{ rows: [row("a", null), row("r", "vps")], profiles: [profile("vps", "connected")], layouts: [layout(null, "ready"), layout("vps", "ready")], folded: [], shown: ["a", "r"], spaces: [space("a", null), space("r", "vps")] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: ["a"], placeholder: null },
      { machine: "vps", title: "vps", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: ["r"], placeholder: null },
    ],
  },
  {
    name: "a machine whose layout is loading shows Loading where its rows will be",
    fn: "groupsSummary",
    args: [{ rows: [row("a", null)], profiles: [profile("vps", "connected")], layouts: [layout(null, "ready"), layout("vps", "loading")], folded: [], shown: ["a"], spaces: [space("a", null)] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: ["a"], placeholder: null },
      { machine: "vps", title: "vps", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "loading" },
    ],
  },
  {
    name: "a machine whose layout is unavailable shows that, and does not offer a new space it could not make",
    fn: "groupsSummary",
    args: [{ rows: [row("a", null)], profiles: [profile("vps", "unreachable", { why: "no route" })], layouts: [layout(null, "ready"), layout("vps", "unavailable")], folded: [], shown: ["a"], spaces: [space("a", null)] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: ["a"], placeholder: null },
      { machine: "vps", title: "vps", stateWord: "unreachable", rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "unavailable" },
    ],
  },
  {
    name: "a ready machine with no spaces offers a new one there",
    fn: "groupsSummary",
    args: [{ rows: [], profiles: [profile("vps", "connected")], layouts: [layout(null, "ready"), layout("vps", "ready")], folded: [], shown: [], spaces: [] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "new-space" },
      { machine: "vps", title: "vps", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "new-space" },
    ],
  },
  {
    name: "a folded machine keeps only its header",
    fn: "groupsSummary",
    args: [{ rows: [row("r", "vps")], profiles: [profile("vps", "connected")], layouts: [layout(null, "ready"), layout("vps", "ready")], folded: ["vps"], shown: ["r"], spaces: [space("r", "vps")] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "new-space" },
      { machine: "vps", title: "vps", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: null },
    ],
  },
  {
    name: "a machine waiting for a login shows the command, and no state word",
    fn: "groupsSummary",
    args: [{ rows: [], profiles: [profile("vps", "needs_login")], layouts: [layout(null, "ready"), layout("vps", "unavailable")], folded: [], shown: [], spaces: [] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "new-space" },
      { machine: "vps", title: "vps", stateWord: null, rebuilt: false, login: "hc machine login vps", stopsAtLogout: false, rows: [], placeholder: "unavailable" },
    ],
  },
  {
    name: "a rebuilt machine offers to connect, and a machine that stops its agents at logout warns",
    fn: "groupsSummary",
    args: [{ rows: [row("r", "vps")], profiles: [profile("vps", "unreachable", { why: 'a different core answers there ("zz")', stopsAtLogout: true })], layouts: [layout(null, "ready"), layout("vps", "ready")], folded: [], shown: ["r"], spaces: [space("r", "vps")] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "new-space" },
      { machine: "vps", title: "vps", stateWord: null, rebuilt: true, login: null, stopsAtLogout: true, rows: ["r"], placeholder: null },
    ],
  },
  {
    name: "a space on a machine the profile list does not know still gets a group, asleep",
    fn: "groupsSummary",
    args: [{ rows: [row("r", "gone")], profiles: [], layouts: [layout(null, "ready"), layout("gone", "ready")], folded: [], shown: ["r"], spaces: [space("r", "gone")] }],
    expect: [
      { machine: null, title: "This computer", stateWord: null, rebuilt: false, login: null, stopsAtLogout: false, rows: [], placeholder: "new-space" },
      { machine: "gone", title: "gone", stateWord: "asleep", rebuilt: false, login: null, stopsAtLogout: false, rows: ["r"], placeholder: null },
    ],
  },
];
