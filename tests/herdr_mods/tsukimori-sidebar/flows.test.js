// The sidebar's flows, on Node against a fake Host: reading git (a worktree, a detached HEAD, a machine
// that cannot be asked), the PR refresh (no `gh`, a `gh` signed out, a fork, several PRs, a stale answer,
// a late one), the machines (a layout that is loading or unavailable, a rebuilt one repaired), the
// projects carried over from the upstream mod, and the settings file.
import assert from "node:assert/strict";
import test from "node:test";
import { GitError } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/errors.js";
import { DEFAULT_SETTINGS } from "../../../config/herdr-app/mods/tsukimori-sidebar/core/settings.js";
import { readCheckout } from "../../../config/herdr-app/mods/tsukimori-sidebar/flows/git.js";
import { createSidebar } from "../../../config/herdr-app/mods/tsukimori-sidebar/flows/sidebar.js";
import { MOD_NAME, readSettings } from "../../../config/herdr-app/mods/tsukimori-sidebar/flows/settings-file.js";
import { createFakeHost, ghPr } from "./support/fake-host.js";

const ORIGIN = "https://github.com/acme/widget.git";

/**
 * One local space on a branch of a GitHub repository, with its sidebar.
 * @param {object} [options]
 * @param {string[]} [options.remotes]
 * @param {string | null} [options.head]
 * @param {Partial<import("../../../config/herdr-app/mods/tsukimori-sidebar/core/settings.js").Settings>} [options.settings]
 */
function setup({ remotes = [ORIGIN], head = "refs/heads/feature", settings = {} } = {}) {
  const fake = createFakeHost();
  const api = fake.addSpace("api");
  fake.addPane(api);
  fake.addRepo("/work/api", { head, remotes });
  const sidebar = createSidebar(fake.host, { ...DEFAULT_SETTINGS, ...settings });
  return { fake, api, sidebar };
}

/**
 * Ticks until git has been read and then the PRs have been asked for.
 * @param {ReturnType<typeof setup>} world
 */
async function warm({ fake, sidebar }) {
  sidebar.tick(fake.runner);
  await fake.settle();
  sidebar.tick(fake.runner);
  await fake.settle();
}

/** @param {ReturnType<typeof setup>} world */
const firstRow = ({ sidebar }) => {
  const [group] = sidebar.build().machines;
  const [row] = group?.rows ?? [];
  assert.ok(row, "the list has a row");
  return row;
};

// ---- git

test("a worktree is a linked checkout of the main one's repository", async () => {
  const fake = createFakeHost();
  fake.addRepo("/work/wt", { top: "/work/wt", common: "/work/main/.git", head: "refs/heads/fix" });
  const info = await readCheckout(fake.host, null, "/work/wt");
  assert.deepEqual({ name: info?.name, branch: info?.branch, linked: info?.linked }, { name: "main", branch: "fix", linked: true });
});

test("a detached HEAD has no branch, and no upstream means nothing ahead or behind", async () => {
  const fake = createFakeHost();
  fake.addRepo("/work/api", { head: null, counts: null });
  const info = await readCheckout(fake.host, null, "/work/api");
  assert.deepEqual({ branch: info?.branch, ahead: info?.ahead, behind: info?.behind }, { branch: null, ahead: 0, behind: 0 });
});

test("a folder outside any repository reads as no repository", async () => {
  const fake = createFakeHost();
  assert.equal(await readCheckout(fake.host, null, "/tmp"), null);
});

test("a read that could not be made is an error, not an answer", async () => {
  const fake = createFakeHost({ overrides: { exec: async () => ({ code: 128, stdout: "", stderr: "fatal: unable to access the index" }) } });
  await assert.rejects(readCheckout(fake.host, "box", "/work"), GitError);
});

test("git runs on the machine the space is on", async () => {
  const fake = createFakeHost();
  fake.addRepo("/srv/app", {}, "box");
  await readCheckout(fake.host, "box", "/srv/app");
  assert.ok(fake.execs.length >= 2 && fake.execs.every((call) => call.on === "box" && call.cwd === "/srv/app"));
});

test("a space in a detached HEAD says detached and is never asked about PRs", async () => {
  const world = setup({ head: null });
  await warm(world);
  assert.equal(firstRow(world).branch, "detached");
  assert.equal(world.fake.execs.filter((call) => call.command === "gh").length, 0);
});

test("a worktree is nested under the main checkout of its repository", async () => {
  const fake = createFakeHost();
  const main = fake.addSpace("main");
  const wt = fake.addSpace("wt");
  fake.addPane(main);
  fake.addPane(wt);
  fake.addRepo("/work/main", { common: "/work/main/.git" });
  fake.addRepo("/work/wt", { top: "/work/wt", common: "/work/main/.git", head: "refs/heads/fix" });
  const sidebar = createSidebar(fake.host, DEFAULT_SETTINGS);
  sidebar.tick(fake.runner);
  await fake.settle();
  const rows = sidebar.build().machines[0]?.rows ?? [];
  assert.deepEqual(
    rows.map((row) => [row.space.id, row.tree, row.kids]),
    [["main", null, 1], ["wt", "└─", 0]],
  );
});

test("nothing is read or published while the app only checks the mod", async () => {
  const world = setup();
  world.fake.world.checking = true;
  world.sidebar.tick(world.fake.runner);
  await world.fake.settle();
  assert.equal(world.fake.execs.length, 0);
  assert.equal(world.fake.world.shared.size, 0);
});

// ---- pull requests

test("a PR on the branch shows as a badge, newest first, with +N for the others", async () => {
  const world = setup();
  world.fake.world.gh = async () => ({
    code: 0,
    stdout: JSON.stringify([ghPr(1), ghPr(3), ghPr(2)]),
    stderr: "",
  });
  await warm(world);
  const badge = firstRow(world).pr;
  assert.equal(badge?.first.number, "#3");
  assert.equal(badge?.more?.text, "+2");
});

test("a fork's PR is found through the upstream remote, and a stranger's fork of the same branch name is not", async () => {
  const world = setup({ remotes: ["git@github.com:me/widget.git", "https://github.com/acme/widget.git"] });
  /** @type {string[]} */
  const asked = [];
  world.fake.world.gh = async (args) => {
    asked.push(args[args.indexOf("--repo") + 1] ?? "");
    return {
      code: 0,
      stdout: JSON.stringify([
        ghPr(7, { headRepository: { nameWithOwner: "me/widget" } }),
        ghPr(8, { headRepository: { nameWithOwner: "stranger/widget" } }),
      ]),
      stderr: "",
    };
  };
  await warm(world);
  assert.deepEqual(asked.toSorted(), ["acme/widget", "me/widget"]);
  const badge = firstRow(world).pr;
  assert.equal(badge?.first.number, "#7");
  assert.equal(badge?.more, null);
});

test("a branch with only a closed PR shows the latest one, not every old one", async () => {
  const world = setup();
  world.fake.world.gh = async () => ({
    code: 0,
    stdout: JSON.stringify([ghPr(1, { state: "CLOSED" }), ghPr(2, { state: "MERGED" })]),
    stderr: "",
  });
  await warm(world);
  assert.equal(firstRow(world).pr?.first.number, "#2");
  assert.equal(firstRow(world).pr?.more, null);
});

test("without gh the list says so once and no row says anything", async () => {
  const world = setup();
  world.fake.world.gh = async () => {
    throw new Error("spawn gh ENOENT");
  };
  await warm(world);
  const model = world.sidebar.build();
  assert.equal(model.notice?.kind, "missing");
  assert.equal(firstRow(world).pr, null);
  assert.equal(firstRow(world).prFailure, null);
});

test("with gh signed out the notice carries the command that fixes it", async () => {
  const world = setup();
  world.fake.world.gh = async () => ({ code: 4, stdout: "", stderr: "To get started with GitHub CLI, please run:  gh auth login" });
  await warm(world);
  const notice = world.sidebar.build().notice;
  assert.deepEqual({ kind: notice?.kind, command: notice?.command }, { kind: "unauthenticated", command: "gh auth login" });
  assert.equal(firstRow(world).prFailure, null);
});

test("a failed refresh keeps the last PR marked stale, until the branch changes", async () => {
  const world = setup();
  world.fake.world.gh = async () => ({ code: 0, stdout: JSON.stringify([ghPr(5)]), stderr: "" });
  await warm(world);
  assert.equal(firstRow(world).pr?.first.number, "#5");

  world.fake.world.now += 61_000;
  world.fake.world.gh = async () => ({ code: 1, stdout: "", stderr: "error connecting to api.github.com" });
  world.sidebar.tick(world.fake.runner);
  await world.fake.settle();
  assert.equal(firstRow(world).pr?.first.number, "#5");
  assert.equal(firstRow(world).prFailure?.text, "PR may be stale");

  world.fake.world.now += 61_000;
  const [pane] = world.fake.world.panes;
  assert.ok(pane);
  world.fake.world.panes = [{ ...pane, branch: "other" }];
  world.sidebar.tick(world.fake.runner);
  await world.fake.settle();
  assert.equal(firstRow(world).pr, null);
  assert.equal(firstRow(world).prFailure?.text, "PR unavailable");
});

test("an answer that arrives after the branch changed is dropped", async () => {
  const world = setup();
  /** @type {(value: { code: number, stdout: string, stderr: string }) => void} */
  let answer = () => {};
  world.fake.world.gh = () => new Promise((resolve) => (answer = resolve));
  await warm(world);
  const [pane] = world.fake.world.panes;
  assert.ok(pane);
  world.fake.world.panes = [{ ...pane, branch: "other" }];
  world.sidebar.tick(world.fake.runner);
  answer({ code: 0, stdout: JSON.stringify([ghPr(9)]), stderr: "" });
  await world.fake.settle();
  assert.equal(firstRow(world).pr, null);
});

test("PRs are not asked for while the window is in the background, or when the setting is off", async () => {
  const hidden = setup();
  hidden.fake.world.window = { platform: "linux", active: false };
  await warm(hidden);
  assert.equal(hidden.fake.execs.filter((call) => call.command === "gh").length, 0);
  const off = setup({ settings: { pullRequests: false } });
  await warm(off);
  assert.equal(off.fake.execs.filter((call) => call.command === "gh").length, 0);
});

test("a remote that is not a known forge has no PR and no complaint", async () => {
  const world = setup({ remotes: ["git@git.example.org:team/app.git"] });
  await warm(world);
  assert.equal(world.fake.execs.filter((call) => call.command === "gh").length, 0);
  assert.equal(world.sidebar.build().notice, null);
});

// ---- machines

/** @param {string} state @param {string} [why] */
const machinesJson = (state, why = "") =>
  JSON.stringify({ machines: [{ name: "box", state, why, target: "me@box", keeps_running_after_logout: true }] });

test("a machine whose layout is loading shows a placeholder, and one whose layout is unavailable says so", async () => {
  const fake = createFakeHost();
  fake.world.machines = [
    { name: null, layout: "ready" },
    { name: "box", layout: "loading" },
  ];
  fake.world.hc = async () => ({ code: 0, stdout: machinesJson("connected"), stderr: "" });
  const sidebar = createSidebar(fake.host, DEFAULT_SETTINGS);
  sidebar.tick(fake.runner);
  await fake.settle();
  const placeholder = () => sidebar.build().machines.find((group) => group.machine === "box")?.placeholder;
  assert.equal(placeholder(), "loading");
  fake.world.machines = [
    { name: null, layout: "ready" },
    { name: "box", layout: "unavailable" },
  ];
  assert.equal(placeholder(), "unavailable");
  fake.world.machines = [
    { name: null, layout: "ready" },
    { name: "box", layout: "ready" },
  ];
  assert.equal(placeholder(), "new-space");
});

test("a machine that was rebuilt is repaired by removing its profile and adding it again", async () => {
  const fake = createFakeHost();
  fake.world.hc = async (args) =>
    args[1] === "ls"
      ? { code: 0, stdout: machinesJson("unreachable", 'a different core answers there ("x")'), stderr: "" }
      : { code: 0, stdout: "", stderr: "" };
  const sidebar = createSidebar(fake.host, DEFAULT_SETTINGS);
  sidebar.tick(fake.runner);
  await fake.settle();
  sidebar.machines.reconnect("box", fake.runner);
  await fake.settle();
  assert.deepEqual(fake.hcCalls.slice(1), [
    ["machine", "rm", "box"],
    ["machine", "add", "me@box", "--name", "box"],
  ]);
  assert.equal(sidebar.machines.repairs().box?.busy, false);
});

test("a repair that failed halfway is offered again from where it stopped", async () => {
  const fake = createFakeHost();
  let failAdd = true;
  fake.world.hc = async (args) => {
    if (args[1] === "ls") return { code: 0, stdout: machinesJson("unreachable", 'a different core answers there ("x")'), stderr: "" };
    if (args[1] === "add" && failAdd) return { code: 1, stdout: "", stderr: "ssh: connection refused" };
    return { code: 0, stdout: "", stderr: "" };
  };
  const sidebar = createSidebar(fake.host, DEFAULT_SETTINGS);
  sidebar.tick(fake.runner);
  await fake.settle();
  sidebar.machines.reconnect("box", fake.runner);
  await fake.settle();
  assert.equal(sidebar.machines.repairs().box?.error, "ssh: connection refused");
  assert.equal(sidebar.machines.repairs().box?.removed, true);
  failAdd = false;
  sidebar.machines.reconnect("box", fake.runner);
  await fake.settle();
  assert.deepEqual(fake.hcCalls.filter((args) => args[1] === "rm"), [["machine", "rm", "box"]]);
  assert.equal(sidebar.machines.repairs().box?.error, null);
});

test("when hc cannot be asked, what was known stays and the log says why", async () => {
  const fake = createFakeHost({ overrides: { hc: async () => Promise.reject(new Error("hc: not found")) } });
  const sidebar = createSidebar(fake.host, DEFAULT_SETTINGS);
  sidebar.tick(fake.runner);
  await fake.settle();
  assert.deepEqual(sidebar.machines.profiles(), []);
  assert.match(fake.warnings.join("\n"), /hc: not found/u);
});

// ---- projects and shared state

test("projects the upstream mod made are read, and later changes go to this mod's own key", () => {
  const fake = createFakeHost();
  fake.world.shared.set("better-sidebar.projects", { projects: [{ id: "p1", name: "Work" }], assigned: [], folded: [] });
  const sidebar = createSidebar(fake.host, DEFAULT_SETTINGS);
  assert.deepEqual(sidebar.projects().projects, [{ id: "p1", name: "Work" }]);
  sidebar.toggleProject("p1");
  assert.deepEqual(fake.world.shared.get("tsukimori-sidebar.projects"), {
    projects: [{ id: "p1", name: "Work" }],
    assigned: [],
    folded: ["p1"],
  });
  assert.deepEqual(fake.world.shared.get("better-sidebar.projects"), { projects: [{ id: "p1", name: "Work" }], assigned: [], folded: [] });
});

test("every space gets a colour published for Herdr's own menus, and the main space of each is published for the agents list", async () => {
  const world = setup();
  await warm(world);
  assert.deepEqual(world.fake.world.shared.get("space.colors"), { api: "ansi6" });
  assert.deepEqual(Object.keys(/** @type {object} */ (world.fake.world.shared.get("tsukimori-sidebar.space-parents"))), ["api"]);
});

test("the chosen sorts are read from shared state, with the setting as the default", () => {
  const fake = createFakeHost();
  const sidebar = createSidebar(fake.host, { ...DEFAULT_SETTINGS, spacesSort: "recent" });
  assert.equal(sidebar.build().spacesSort, "recent");
  sidebar.setSpacesSort("manual");
  assert.equal(sidebar.build().spacesSort, "manual");
});

// ---- settings

const SETTINGS_PATH = `/home/test/.config/herdr-app/mods/${MOD_NAME}/mod.json`;

test("settings come from the installed mod.json", async () => {
  const fake = createFakeHost();
  fake.world.files.set(SETTINGS_PATH, JSON.stringify({ settings: { pullRequests: false, git: { retryAfter: "1m" } } }));
  const settings = await readSettings(fake.host);
  assert.deepEqual({ pr: settings.pullRequests, retry: settings.gitRetryMs }, { pr: false, retry: 60_000 });
});

test("a missing file gives the defaults without a word", async () => {
  const fake = createFakeHost();
  assert.deepEqual(await readSettings(fake.host), DEFAULT_SETTINGS);
  assert.deepEqual(fake.warnings, []);
});

test("a bad value gives the defaults and names every problem in the log", async () => {
  const fake = createFakeHost();
  fake.world.files.set(SETTINGS_PATH, JSON.stringify({ settings: { pullRequests: "yes", agentName: "nope" } }));
  assert.deepEqual(await readSettings(fake.host), DEFAULT_SETTINGS);
  assert.match(fake.warnings.join("\n"), /pullRequests[\s\S]*agentName/u);
});

test("a file that is not JSON gives the defaults", async () => {
  const fake = createFakeHost();
  fake.world.files.set(SETTINGS_PATH, "{ nope");
  assert.deepEqual(await readSettings(fake.host), DEFAULT_SETTINGS);
  assert.equal(fake.warnings.length, 1);
});
