// The toolbar's flows, on Node against a fake Host: what a button does, how the arrangement is kept, what
// the bar shows for a width, how a panel is brought back for a space, the commands, and the settings file.
import assert from "node:assert/strict";
import test from "node:test";
import { ARRANGEMENT_KEY } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/arrangement.js";
import { parseButtons } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/buttons.js";
import { HostError } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/errors.js";
import { DEFAULT_SETTINGS } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/settings.js";
import { runButton } from "../../../config/herdr-app/mods/tsukimori-toolbar/flows/actions.js";
import { hideButton, pinButton, placeButton } from "../../../config/herdr-app/mods/tsukimori-toolbar/flows/arrange.js";
import { createCommandHandler } from "../../../config/herdr-app/mods/tsukimori-toolbar/flows/commands.js";
import { createPanelMemory, PANELS_KEY } from "../../../config/herdr-app/mods/tsukimori-toolbar/flows/panel-sync.js";
import { MOD_NAME, readSettings } from "../../../config/herdr-app/mods/tsukimori-toolbar/flows/settings-file.js";
import { toolbarModel } from "../../../config/herdr-app/mods/tsukimori-toolbar/flows/toolbar-model.js";
import { createFakeHost, space } from "./support/fake-host.js";

/** The estro layout's own button definitions, as its props write them. */
const ESTRO_BUTTONS = [
  ["files", "Files", "file", "files"],
  ["changes", "Changes", "changes", "changes"],
  ["prs", "PRs", "mods/branch-pr/icons/pull-request.svg", "pull-requests"],
  ["issues", "Issues", "layouts/estro-issues.svg", "issues"],
  ["session", "Session", "mods/session-panel/session.svg", "session"],
].map(([id, label, icon, target]) => ({
  id,
  label,
  icon,
  group: "panels",
  action: { type: "panel", container: "panel", stack: "panel-body", target },
}));

const estro = () => parseButtons(ESTRO_BUTTONS).buttons;

/** @param {readonly { id: string }[]} list */
const ids = (list) => list.map((button) => button.id);

test("the estro definitions are all usable", () => {
  assert.deepEqual(parseButtons(ESTRO_BUTTONS).problems, []);
  assert.equal(estro().length, 5);
});

// ---- actions

test("a panel button opens its panel when another is on show", () => {
  const fake = createFakeHost();
  const [files] = estro();
  assert.ok(files);
  assert.equal(runButton(fake.host, files), true);
  assert.deepEqual(fake.calls, [
    { name: "layout.select", args: { stack: "panel-body", child: "files" } },
    { name: "layout.show", args: { id: "panel" } },
  ]);
  assert.equal(fake.node("panel-body")?.active, "files");
});

test("a panel button closes the panel that is on show", () => {
  const fake = createFakeHost();
  const changes = estro()[1];
  assert.ok(changes);
  runButton(fake.host, changes);
  assert.deepEqual(fake.calls, [{ name: "layout.hide", args: { id: "panel" } }]);
  assert.equal(fake.node("panel")?.hidden, true);
});

test("a panel the layout no longer has is reported once, naming the button, and nothing runs", () => {
  const fake = createFakeHost();
  const [broken] = parseButtons([
    { id: "board", label: "Board", action: { type: "panel", container: "panel", stack: "panel-body", target: "board" } },
  ]).buttons;
  assert.ok(broken);
  assert.equal(runButton(fake.host, broken), false);
  assert.deepEqual(fake.calls, []);
  assert.equal(fake.notices.length, 1);
  assert.match(fake.notices[0]?.body ?? "", /^Board: the layout has no "board" in "panel-body" inside "panel"$/u);
  assert.equal(fake.notices[0]?.level, "error");
});

test("a command button runs the command with a copy of its args", () => {
  const fake = createFakeHost();
  const [palette] = parseButtons([{ id: "p", action: { type: "command", name: "app.palette", args: { section: "look" } } }]).buttons;
  assert.ok(palette);
  runButton(fake.host, palette);
  assert.deepEqual(fake.calls, [{ name: "app.palette", args: { section: "look" } }]);
  const sent = fake.calls[0]?.args;
  assert.ok(palette.action.type === "command" && sent !== palette.action.args, "the layout's own object is not handed on");
});

test("a command Herdr refuses is reported, not thrown", () => {
  const fake = createFakeHost();
  fake.world.failRun = () => new HostError("tab.new: the layout is unavailable");
  const [go] = parseButtons([{ id: "go", label: "Go", action: { type: "command", name: "tab.new" } }]).buttons;
  assert.ok(go);
  assert.equal(runButton(fake.host, go), false);
  assert.match(fake.notices[0]?.body ?? "", /^Go: tab\.new: the layout is unavailable$/u);
});

test("a bug that is not the mod's own error is not swallowed", () => {
  const fake = createFakeHost();
  fake.world.failRun = () => new TypeError("a bug");
  const [go] = parseButtons([{ id: "go", action: { type: "command", name: "tab.new" } }]).buttons;
  assert.ok(go);
  assert.throws(() => runButton(fake.host, go), TypeError);
});

// ---- the arrangement

test("hiding, placing and pinning write the shown layout's entry in shared state", () => {
  const fake = createFakeHost();
  fake.world.shared.set(ARRANGEMENT_KEY, { main: { order: ["x"], hidden: [] } });
  hideButton(fake.host, "issues");
  assert.deepEqual(fake.world.shared.get(ARRANGEMENT_KEY), {
    main: { order: ["x"], hidden: [] },
    estro: { order: [], hidden: ["issues"] },
  });
  placeButton(fake.host, estro(), "session", ["files", "changes", "prs", "session"], 0);
  assert.deepEqual(fake.world.shared.get(ARRANGEMENT_KEY), {
    main: { order: ["x"], hidden: [] },
    estro: { order: ["session", "files", "changes", "prs", "issues"], hidden: ["issues"] },
  });
  pinButton(fake.host, estro(), "issues");
  assert.deepEqual(fake.world.shared.get(ARRANGEMENT_KEY), {
    main: { order: ["x"], hidden: [] },
    estro: { order: ["issues", "session", "files", "changes", "prs"], hidden: [] },
  });
});

test("each layout has its own arrangement", () => {
  const fake = createFakeHost();
  hideButton(fake.host, "files");
  fake.world.layoutName = "main";
  const model = toolbarModel(fake.host, estro(), 1200);
  assert.deepEqual(ids(model.visible), ["files", "changes", "prs", "issues", "session"]);
});

// ---- the bar

test("a wide bar shows every button and the ⋮ holds none", () => {
  const fake = createFakeHost();
  const model = toolbarModel(fake.host, estro(), 1200);
  assert.deepEqual(ids(model.visible), ["files", "changes", "prs", "issues", "session"]);
  assert.deepEqual(model.overflow, []);
  assert.deepEqual(model.controls, []);
});

test("a narrow bar moves what has no room to the ⋮, which lists it alphabetically", () => {
  const fake = createFakeHost();
  // The room is the width less 94 (padding, inset 10, the + and the ⋮ and their gaps): 70 + 6 + 84 + 6 + 56 = 222 holds three.
  const model = toolbarModel(fake.host, estro(), 94 + 222 + 10);
  assert.deepEqual(ids(model.visible), ["files", "changes", "prs"]);
  assert.deepEqual(ids(model.overflow), ["issues", "session"]);
});

test("a hidden button is in the ⋮ whatever the room", () => {
  const fake = createFakeHost();
  hideButton(fake.host, "changes");
  const model = toolbarModel(fake.host, estro(), 1200);
  assert.deepEqual(ids(model.visible), ["files", "prs", "issues", "session"]);
  assert.deepEqual(ids(model.overflow), ["changes"]);
  assert.deepEqual(ids(model.reachable), ["files", "changes", "prs", "issues", "session"]);
});

test("a button whose node is not in the layout is neither shown nor in the ⋮", () => {
  const fake = createFakeHost();
  const buttons = parseButtons([
    { id: "files", when: { node: "files" }, action: { type: "command", name: "x.y" } },
    { id: "ghost", when: { node: "no-such-node" }, action: { type: "command", name: "x.y" } },
  ]).buttons;
  const model = toolbarModel(fake.host, buttons, 1200);
  assert.deepEqual(ids(model.visible), ["files"]);
  assert.deepEqual(model.overflow, []);
});

test("the window's own buttons take room from the bar", () => {
  const fake = createFakeHost();
  fake.world.window = { platform: "windows", titlebar: "none", buttons: true, maximized: false, fullscreen: false };
  const model = toolbarModel(fake.host, estro(), 94 + 222 + 10);
  assert.deepEqual(
    model.controls.map((control) => control.id),
    ["minimize", "maximize", "close"],
  );
  assert.deepEqual(ids(model.visible), ["files"]); // 326 less 190 leaves 136: Files takes 70, and Changes would need 24 more
});

// ---- panel memory

/** A fake Herdr with one space shown, and the memory looking at it. */
function memoryWorld() {
  const fake = createFakeHost();
  fake.world.spaces = [space("a")];
  const memory = createPanelMemory(fake.host, { container: "panel", stack: "panel-body" });
  return { fake, memory };
}

test("the first look keeps what is on show and remembers it under the space and its folder", () => {
  const { fake, memory } = memoryWorld();
  memory.tick();
  assert.deepEqual(fake.calls, []);
  assert.deepEqual(JSON.parse(fake.world.storage.get(PANELS_KEY) ?? "null"), {
    '["panel","panel-body","a"]': "changes",
    '["panel","panel-body",null,"/work/a"]': "changes",
  });
});

test("switching to another space and back brings each one's panel back", () => {
  const { fake, memory } = memoryWorld();
  memory.tick();
  fake.world.spaces = [space("b"), { ...space("a"), active: false }];
  fake.world.now = 300;
  memory.tick(); // b is new: its panel is closed
  assert.deepEqual(fake.calls.map((call) => call.name), ["layout.hide"]);
  assert.equal(fake.node("panel")?.hidden, true);
  fake.world.now = 600;
  memory.tick(); // the layout shows it, and that is remembered for b
  fake.world.spaces = [{ ...space("b"), active: false }, space("a")];
  fake.world.now = 900;
  memory.tick(); // a had "changes" open
  assert.deepEqual(fake.calls.slice(1), [
    { name: "layout.select", args: { stack: "panel-body", child: "changes" } },
    { name: "layout.show", args: { id: "panel" } },
  ]);
  assert.equal(fake.node("panel")?.hidden, false);
});

test("a space that comes back after a reboot under a new id finds its panel by its folder", () => {
  const first = memoryWorld();
  first.memory.tick();
  const saved = first.fake.world.storage.get(PANELS_KEY);
  assert.ok(saved);
  // The next run of Herdr: the same folder under a new space id, with another panel on show.
  const second = createFakeHost();
  second.world.storage.set(PANELS_KEY, saved);
  second.world.spaces = [space("after-reboot", "/work/a")];
  const stack = second.node("panel-body");
  assert.ok(stack);
  stack.active = "files";
  createPanelMemory(second.host, { container: "panel", stack: "panel-body" }).tick();
  assert.deepEqual(second.calls, [
    { name: "layout.select", args: { stack: "panel-body", child: "changes" } },
    { name: "layout.show", args: { id: "panel" } },
  ]);
});

test("the folder is where the space's first terminal is now, not where it was made", () => {
  const { fake, memory } = memoryWorld();
  fake.world.panes = [{ tab: "a-t1", cwd: "/work/elsewhere" }];
  memory.tick();
  const keys = Object.keys(JSON.parse(fake.world.storage.get(PANELS_KEY) ?? "{}"));
  assert.ok(keys.includes('["panel","panel-body",null,"/work/elsewhere"]'));
});

test("a restore Herdr has not applied yet is waited for, then given up after a second", () => {
  const fake = createFakeHost({ applyLayout: false });
  fake.world.spaces = [space("a")];
  fake.world.storage.set(PANELS_KEY, JSON.stringify({ '["panel","panel-body","a"]': "files" }));
  const memory = createPanelMemory(fake.host, { container: "panel", stack: "panel-body" });
  memory.tick(); // asks for files
  assert.equal(fake.calls.length, 2);
  fake.world.now = 300;
  memory.tick(); // still "changes" on show: waits
  assert.equal(fake.calls.length, 2);
  assert.equal(JSON.parse(fake.world.storage.get(PANELS_KEY) ?? "{}")['["panel","panel-body","a"]'], "files");
  fake.world.now = 1000;
  memory.tick(); // never landed: what is on show is saved
  assert.equal(JSON.parse(fake.world.storage.get(PANELS_KEY) ?? "{}")['["panel","panel-body","a"]'], "changes");
});

test("damaged saved choices are a clean slate, not an error", () => {
  const fake = createFakeHost();
  fake.world.spaces = [space("a")];
  fake.world.storage.set(PANELS_KEY, "{not json");
  createPanelMemory(fake.host, { container: "panel", stack: "panel-body" }).tick();
  assert.ok(JSON.parse(fake.world.storage.get(PANELS_KEY) ?? "null"));
});

test("with no space, or no panel in the layout, nothing happens", () => {
  const fake = createFakeHost();
  const memory = createPanelMemory(fake.host, { container: "panel", stack: "panel-body" });
  memory.tick();
  fake.world.spaces = [space("a")];
  const missing = createPanelMemory(fake.host, { container: "drawer", stack: "panel-body" });
  missing.tick();
  assert.deepEqual(fake.calls, []);
  assert.equal(fake.world.storage.size, 0);
});

test("a command Herdr refuses while restoring is logged, and the tick goes on", () => {
  const fake = createFakeHost();
  fake.world.spaces = [space("a")];
  fake.world.storage.set(PANELS_KEY, JSON.stringify({ '["panel","panel-body","a"]': "files" }));
  fake.world.failRun = () => new HostError("layout unavailable");
  createPanelMemory(fake.host, { container: "panel", stack: "panel-body" }).tick();
  assert.deepEqual(fake.warnings, ["panel memory: layout unavailable"]);
});

// ---- commands

/** @param {ReturnType<typeof createFakeHost>} fake */
function commands(fake) {
  const buttons = estro();
  let opened = 0;
  const handle = createCommandHandler({ host: fake.host, buttons: () => buttons, openMenu: () => (opened += 1) });
  return { handle, opened: () => opened };
}

test("button:<id> does what clicking the button does", () => {
  const fake = createFakeHost();
  commands(fake).handle("button:files");
  assert.deepEqual(fake.calls.map((call) => call.name), ["layout.select", "layout.show"]);
  assert.equal(fake.node("panel-body")?.active, "files");
});

test("button:<id> reaches a button that was dropped on the ⋮", () => {
  const fake = createFakeHost();
  hideButton(fake.host, "issues");
  commands(fake).handle("button:issues");
  assert.equal(fake.node("panel-body")?.active, "issues");
});

test("button:<id> for a button the layout lacks says so", () => {
  const fake = createFakeHost();
  commands(fake).handle("button:nope");
  assert.deepEqual(fake.calls, []);
  assert.equal(fake.notices[0]?.body, 'There is no button "nope" in this layout');
});

test("overflow opens the menu", () => {
  const fake = createFakeHost();
  const { handle, opened } = commands(fake);
  handle("overflow");
  assert.equal(opened(), 1);
});

test("next-panel and previous-panel step through the panel buttons in the toolbar's order, wrapping", () => {
  const fake = createFakeHost();
  const { handle } = commands(fake);
  handle("next-panel");
  assert.equal(fake.node("panel-body")?.active, "pull-requests");
  handle("next-panel");
  handle("next-panel");
  assert.equal(fake.node("panel-body")?.active, "session");
  handle("next-panel");
  assert.equal(fake.node("panel-body")?.active, "files");
  handle("previous-panel");
  assert.equal(fake.node("panel-body")?.active, "session");
});

test("next-panel opens the panel when it is closed, and never closes it", () => {
  const fake = createFakeHost();
  const panel = fake.node("panel");
  assert.ok(panel);
  panel.hidden = true;
  const { handle } = commands(fake);
  handle("next-panel");
  assert.equal(fake.node("panel")?.hidden, false);
  assert.equal(fake.node("panel-body")?.active, "files");
  handle("next-panel");
  assert.equal(fake.node("panel")?.hidden, false);
});

test("the order panels are stepped through follows what the person arranged, hidden ones too", () => {
  const fake = createFakeHost();
  placeButton(fake.host, estro(), "session", ["files", "changes", "prs", "issues", "session"], 0);
  hideButton(fake.host, "changes");
  const { handle } = commands(fake);
  handle("next-panel"); // from changes, which is on show, to whatever follows it in the arranged order
  assert.equal(fake.node("panel-body")?.active, "pull-requests");
});

test("a command nobody knows is logged", () => {
  const fake = createFakeHost();
  commands(fake).handle("frobnicate");
  assert.deepEqual(fake.warnings, ['unknown command "frobnicate"']);
  assert.deepEqual(fake.calls, []);
});

// ---- settings

const MOD_JSON = `/home/test/.config/herdr-app/mods/${MOD_NAME}/mod.json`;

test("the settings block of the installed mod.json is read", async () => {
  const fake = createFakeHost();
  fake.world.files.set(MOD_JSON, JSON.stringify({ place: "none", settings: { drag: { delay: "250ms" }, menu: { width: 300 } } }));
  assert.deepEqual(await readSettings(fake.host), { dragDelayMs: 250, menuWidth: 300 });
  assert.deepEqual(fake.warnings, []);
});

test("a mod.json with no settings gives the defaults, silently", async () => {
  const fake = createFakeHost();
  fake.world.files.set(MOD_JSON, '{ "place": "none" }');
  assert.deepEqual(await readSettings(fake.host), DEFAULT_SETTINGS);
  assert.deepEqual(fake.warnings, []);
});

test("a missing mod.json gives the defaults, silently", async () => {
  const fake = createFakeHost();
  assert.deepEqual(await readSettings(fake.host), DEFAULT_SETTINGS);
  assert.deepEqual(fake.warnings, []);
});

test("a mod.json that is not JSON gives the defaults and a warning", async () => {
  const fake = createFakeHost();
  fake.world.files.set(MOD_JSON, "{ nope");
  assert.deepEqual(await readSettings(fake.host), DEFAULT_SETTINGS);
  assert.match(fake.warnings[0] ?? "", /could not be read/u);
});

test("a bad setting gives the defaults and one warning listing every problem", async () => {
  const fake = createFakeHost();
  fake.world.files.set(MOD_JSON, JSON.stringify({ settings: { menu: { width: 10 }, drag: { delay: "soon" } } }));
  assert.deepEqual(await readSettings(fake.host), DEFAULT_SETTINGS);
  assert.equal(fake.warnings.length, 1);
  assert.match(fake.warnings[0] ?? "", /"drag\.delay"/u);
  assert.match(fake.warnings[0] ?? "", /"menu\.width"/u);
});

test("a Windows app folder is read with forward slashes", async () => {
  const fake = createFakeHost();
  fake.world.appHome = "C:\\Users\\me\\.config\\herdr-app";
  fake.world.files.set(`C:/Users/me/.config/herdr-app/mods/${MOD_NAME}/mod.json`, JSON.stringify({ settings: { menu: { width: 200 } } }));
  assert.equal((await readSettings(fake.host)).menuWidth, 200);
});
