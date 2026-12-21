// The views, host.js and main.js together, on Node: the mod's own files, unchanged, loaded beside
// stand-ins for Herdr's modules (support/stubs/), over the fake world of support/fake-host.js. A test
// reads the tree the mod drew and calls the handlers it registered the way the window would.
//
// What this cannot show is how any of it LOOKS and how it FEELS: that the text widths the overflow
// estimates are close, that a drag follows the pointer, that the theme is right. Only the running window
// shows those; AGENTS.md says so, so a green run here is not read as proof of them.
import assert from "node:assert/strict";
import test from "node:test";
import { ARRANGEMENT_KEY } from "../../../config/herdr-app/mods/tsukimori-toolbar/core/arrangement.js";
import { MOD_NAME } from "../../../config/herdr-app/mods/tsukimori-toolbar/flows/settings-file.js";
import { createFakeHost, ESTRO_BUTTON_PROPS, space } from "./support/fake-host.js";
import { byId, called, createCx, fire, idsOf, loadMod, textOf } from "./support/view-world.js";

const MEMORY = { container: "panel", stack: "panel-body" };
const MOD_JSON = `/home/test/.config/herdr-app/mods/${MOD_NAME}/mod.json`;

/** @param {{ checking?: boolean, window?: import("../../../config/herdr-app/mods/tsukimori-toolbar/core/window-controls.js").WindowInfo | null, settings?: object }} [options] */
async function toolbar(/** @type {import("node:test").TestContext} */ t, options = {}) {
  const fake = createFakeHost();
  fake.world.spaces = [space("a")];
  fake.world.props = { buttons: ESTRO_BUTTON_PROPS, rememberPanels: MEMORY };
  fake.world.window = options.window ?? null;
  fake.world.checking = options.checking ?? false;
  if (options.settings) fake.world.files.set(MOD_JSON, JSON.stringify({ settings: options.settings }));
  const View = await loadMod(t, fake);
  const world = createCx();
  const view = new View();
  view.init(undefined, world.cx);
  await world.settle();
  const render = () => view.render(world.cx).node;
  /** Reports a size to the bar, as Herdr does after layout, and draws again. */
  const resize = (/** @type {number} */ width) => {
    fire(byId(render(), "tsukimori-toolbar"), "on_size_change", { width, height: 42 }, world.cx);
    return render();
  };
  return { fake, world, view, render, resize };
}

const BUTTONS = ["button-files", "button-changes", "button-prs", "button-issues", "button-session"];
const buttonIds = (/** @type {import("./support/stubs/gpui-kit/index.js").Node} */ tree) => idsOf(tree).filter((id) => id.startsWith("button-"));
const at = (/** @type {number} */ x, /** @type {number} */ y = 15) => ({ x, y });

test("the bar draws the +, the five panel buttons in the layout's order and the ⋮", async (t) => {
  const { render } = await toolbar(t);
  const tree = render();
  assert.deepEqual(buttonIds(tree), BUTTONS);
  const ids = idsOf(tree);
  assert.ok(ids.indexOf("new-tab") < ids.indexOf("button-files"));
  assert.ok(ids.indexOf("button-session") < ids.indexOf("toolbar-more"));
  assert.deepEqual(
    BUTTONS.map((id) => textOf(byId(tree, id) ?? "")),
    ["Files", "Changes", "PRs", "Issues", "Session"],
  );
  assert.ok(!ids.some((id) => id.startsWith("window-")), "the system draws the window's buttons here");
});

test("the panel on show is drawn selected, and the others are not", async (t) => {
  const { render } = await toolbar(t);
  const tree = render();
  assert.deepEqual(called(byId(tree, "button-changes"), "bg"), ["#selected"]);
  assert.deepEqual(called(byId(tree, "button-files"), "bg"), ["#chrome"]);
});

test("a click on a panel button opens its panel, and a click on the one on show closes it", async (t) => {
  const { fake, render, world } = await toolbar(t);
  const files = byId(render(), "button-files");
  fire(files, "on_mouse_down:left", { position: at(20) }, world.cx);
  fire(files, "on_mouse_up:left", { position: at(20) }, world.cx);
  fire(files, "on_click", {}, world.cx);
  assert.equal(fake.node("panel-body")?.active, "files");
  fire(byId(render(), "button-files"), "on_click", {}, world.cx);
  assert.equal(fake.node("panel")?.hidden, true);
});

test("the + opens Herdr's new-tab menu", async (t) => {
  const { fake, render, world } = await toolbar(t);
  fire(byId(render(), "new-tab"), "on_click", {}, world.cx);
  assert.deepEqual(fake.overlays, [{ mod: "new-menu", kind: "popup", width: 250, height: 512 }]);
});

test("a press that does not last is a click even if the pointer slips, and saves nothing", async (t) => {
  const { fake, render, world } = await toolbar(t);
  const prs = byId(render(), "button-prs");
  fire(prs, "on_mouse_down:left", { position: at(20) }, world.cx);
  fake.world.now = 100;
  fire(prs, "on_mouse_move", { position: at(60), bounds: { x: 0, y: 0, width: 56, height: 26 } }, world.cx);
  assert.ok(!idsOf(render()).includes("drag-preview"));
  fire(prs, "on_mouse_up:left", { position: at(60) }, world.cx);
  fire(prs, "on_click", {}, world.cx);
  assert.equal(fake.node("panel-body")?.active, "pull-requests");
  assert.equal(fake.world.shared.get(ARRANGEMENT_KEY), undefined);
});

test("a button held, dragged and dropped on the ⋮ is hidden, and the click after the drop does nothing", async (t) => {
  const { fake, render, world } = await toolbar(t);
  fire(byId(render(), "button-session"), "on_mouse_down:left", { position: at(800) }, world.cx);
  fake.world.now = 500;
  const more = { position: at(1100), bounds: { x: 1080, y: 0, width: 26, height: 29 } };
  fire(byId(render(), "toolbar-more"), "on_mouse_move", more, world.cx);
  const dragging = render();
  assert.ok(idsOf(dragging).includes("drag-preview"));
  assert.deepEqual(called(byId(dragging, "toolbar-more"), "bg"), ["#selected"], "the ⋮ shows it will take it");
  assert.equal(called(byId(dragging, "button-session"), "opacity")[0], 0.35, "the dragged button dims");
  fire(byId(render(), "toolbar-more"), "on_mouse_up:left", more, world.cx);
  assert.deepEqual(fake.world.shared.get(ARRANGEMENT_KEY), { estro: { order: [], hidden: ["session"] } });
  assert.deepEqual(buttonIds(render()), BUTTONS.slice(0, 4));
  assert.ok(!idsOf(render()).includes("drag-preview"));
  fire(byId(render(), "toolbar-more"), "on_click", {}, world.cx);
  assert.deepEqual(fake.overlays, [], "the click that ends a drag is not a click");
  fake.world.now = 900;
  fire(byId(render(), "toolbar-more"), "on_click", {}, world.cx);
  assert.equal(fake.overlays.length, 1);
});

test("a button dropped in a gap is placed there, the line shows where, and the order is saved", async (t) => {
  const { fake, render, world } = await toolbar(t);
  fire(byId(render(), "button-session"), "on_mouse_down:left", { position: at(800) }, world.cx);
  fake.world.now = 500;
  const left = { position: at(30), bounds: { x: 10, y: 0, width: 70, height: 26 } };
  fire(byId(render(), "button-files"), "on_mouse_move", left, world.cx);
  const dragging = render();
  assert.ok(idsOf(dragging).includes("drop-line-before"));
  assert.ok(byId(byId(dragging, "button-files"), "drop-line-before"), "the line stands on Files' left edge");
  fire(byId(render(), "button-files"), "on_mouse_up:left", left, world.cx);
  assert.deepEqual(buttonIds(render()), ["button-session", "button-files", "button-changes", "button-prs", "button-issues"]);
  assert.deepEqual(fake.world.shared.get(ARRANGEMENT_KEY), {
    estro: { order: ["session", "files", "changes", "prs", "issues"], hidden: [] },
  });
});

test("the right half of the last button is the gap after it", async (t) => {
  const { fake, render, world } = await toolbar(t);
  fire(byId(render(), "button-files"), "on_mouse_down:left", { position: at(20) }, world.cx);
  fake.world.now = 500;
  const right = { position: at(900), bounds: { x: 840, y: 0, width: 80, height: 26 } };
  fire(byId(render(), "button-session"), "on_mouse_move", right, world.cx);
  assert.ok(byId(byId(render(), "button-session"), "drop-line-after"));
  fire(byId(render(), "button-session"), "on_mouse_up:left", right, world.cx);
  assert.deepEqual(buttonIds(render()), ["button-changes", "button-prs", "button-issues", "button-session", "button-files"]);
});

test("leaving the bar in the middle of a drag drops nothing", async (t) => {
  const { fake, render, world } = await toolbar(t);
  fire(byId(render(), "button-session"), "on_mouse_down:left", { position: at(800) }, world.cx);
  fake.world.now = 500;
  fire(byId(render(), "button-files"), "on_mouse_move", { position: at(30), bounds: { x: 10, y: 0, width: 70, height: 26 } }, world.cx);
  fire(byId(render(), "tsukimori-toolbar"), "on_hover", false, world.cx);
  fire(byId(render(), "button-files"), "on_mouse_up:left", { position: at(30) }, world.cx);
  assert.equal(fake.world.shared.get(ARRANGEMENT_KEY), undefined);
  assert.deepEqual(buttonIds(render()), BUTTONS);
  assert.ok(!idsOf(render()).includes("drag-preview"));
});

test("the delay setting in mod.json decides how soon a press can drag", async (t) => {
  const { fake, render, world } = await toolbar(t, { settings: { drag: { delay: "100ms" } } });
  fire(byId(render(), "button-session"), "on_mouse_down:left", { position: at(800) }, world.cx);
  fake.world.now = 150;
  fire(byId(render(), "toolbar-more"), "on_mouse_move", { position: at(1100), bounds: { x: 1080, y: 0, width: 26, height: 29 } }, world.cx);
  assert.ok(idsOf(render()).includes("drag-preview"));
});

test("a narrow bar sends what has no room to the ⋮, and the menu is handed those and where to open", async (t) => {
  const { fake, render, resize, world } = await toolbar(t);
  const tree = resize(94 + 222 + 10);
  assert.deepEqual(buttonIds(tree), ["button-files", "button-changes", "button-prs"]);
  assert.match(byId(tree, "toolbar-more")?.tooltip ?? "", /2 not on the bar/u);
  const more = byId(render(), "toolbar-more");
  fire(more, "on_mouse_down:left", { position: at(1010), bounds: { x: 1000, y: 10, width: 26, height: 26 } }, world.cx);
  fire(more, "on_click", {}, world.cx);
  assert.deepEqual(fake.overlays, [
    {
      mod: "tsukimori-toolbar",
      kind: "popup",
      width: 240,
      height: 76,
      at: { x: 786, y: 42 },
      props: { menu: true, width: 240, buttons: ESTRO_BUTTON_PROPS, overflow: ["issues", "session"] },
    },
  ]);
});

test("the zoom divides the bar's reported width before the room is worked out", async (t) => {
  const { fake, resize } = await toolbar(t);
  fake.world.zoom = 2;
  assert.deepEqual(buttonIds(resize(2 * (94 + 222 + 10))), ["button-files", "button-changes", "button-prs"]);
});

test("the window's own buttons are drawn when Herdr says to, and run their commands", async (t) => {
  const { fake, render, world } = await toolbar(t, {
    window: { platform: "windows", titlebar: "none", buttons: true, maximized: false, fullscreen: false },
  });
  const tree = render();
  assert.deepEqual(
    idsOf(tree).filter((id) => id.startsWith("window-")),
    ["window-minimize", "window-maximize", "window-close"],
  );
  assert.equal(byId(tree, "window-maximize")?.tooltip, "Maximize");
  fire(byId(tree, "window-maximize"), "on_click", {}, world.cx);
  fire(byId(tree, "window-close"), "on_click", {}, world.cx);
  assert.deepEqual(
    fake.calls.map((call) => call.name),
    ["window.maximize", "window.close"],
  );
  fake.world.window = { platform: "windows", titlebar: "none", buttons: true, maximized: true, fullscreen: false };
  assert.equal(byId(render(), "window-maximize")?.tooltip, "Restore");
});

test("a command arriving by key reaches every button, and the ⋮", async (t) => {
  const { fake, world } = await toolbar(t);
  fake.sendCommand("button:session");
  await world.settle();
  assert.equal(fake.node("panel-body")?.active, "session");
  fake.sendCommand("next-panel");
  await world.settle();
  assert.equal(fake.node("panel-body")?.active, "files");
  fake.sendCommand("overflow");
  await world.settle();
  assert.equal(fake.overlays.length, 1);
});

test("the ⋮ opened from the keyboard before the pointer has crossed the bar is centered, not left at the pointer", async (t) => {
  const { fake, world } = await toolbar(t);
  fake.sendCommand("overflow");
  await world.settle();
  const [opened] = fake.overlays;
  assert.equal(opened?.kind, "dialog", "with no anchor measured, a popup would open wherever the pointer is");
  assert.equal("at" in (opened ?? {}), false);
});

test("the ⋮ opened from the keyboard after the pointer crossed it is a popup under it", async (t) => {
  const { fake, render, world } = await toolbar(t);
  const more = byId(render(), "toolbar-more");
  fire(more, "on_mouse_move", { position: at(1010), bounds: { x: 1000, y: 10, width: 26, height: 26 } }, world.cx);
  fake.sendCommand("overflow");
  await world.settle();
  assert.equal(fake.overlays[0]?.kind, "popup");
  assert.deepEqual(fake.overlays[0]?.at, { x: 786, y: 42 });
});

test("a command that fails does not end the keyboard's loop", async (t) => {
  const { fake, world } = await toolbar(t);
  fake.world.failRun = () => new TypeError("a bug in a handler");
  fake.sendCommand("button:files");
  await world.settle();
  assert.match(fake.notices[0]?.body ?? "", /a bug in a handler/u);
  fake.world.failRun = undefined;
  fake.sendCommand("button:files");
  await world.settle();
  assert.equal(fake.node("panel-body")?.active, "files");
});

test("the panel each space had open is looked at on a timer, never in render", async (t) => {
  const { fake, render, world } = await toolbar(t);
  assert.deepEqual(
    world.timers.map((timer) => timer.ms),
    [300],
  );
  assert.ok(fake.world.storage.get("panels"), "the first look is at init");
  render();
  assert.equal(fake.calls.length, 0, "a render issues no layout command");
  fake.world.spaces = [space("b")];
  fake.world.now = 300;
  world.timers[0]?.body(world.cx);
  assert.deepEqual(
    fake.calls.map((call) => call.name),
    ["layout.hide"],
    "b is a space the mod has not seen: its panel is closed",
  );
});

test("rememberPanels: false turns the memory off", async (t) => {
  const fake = createFakeHost();
  fake.world.spaces = [space("a")];
  fake.world.props = { buttons: ESTRO_BUTTON_PROPS, rememberPanels: false };
  const View = await loadMod(t, fake);
  const world = createCx();
  new View().init(undefined, world.cx);
  assert.deepEqual(world.timers, []);
  assert.equal(fake.world.storage.size, 0);
});

test("a check draws the bar and starts nothing", async (t) => {
  const { render, world, fake } = await toolbar(t, { checking: true });
  assert.deepEqual(world.timers, []);
  assert.equal(world.tasks.length, 0);
  assert.equal(fake.world.storage.size, 0);
  assert.deepEqual(buttonIds(render()), BUTTONS);
});

test("a button definition that cannot be used is left out and logged once", async (t) => {
  const fake = createFakeHost();
  fake.world.props = { buttons: [{ id: "ok", action: { type: "command", name: "x.y" } }, { id: "bad" }], rememberPanels: false };
  const View = await loadMod(t, fake);
  const world = createCx();
  const view = new View();
  view.init(undefined, world.cx);
  assert.deepEqual(buttonIds(view.render(world.cx).node), ["button-ok"]);
  assert.deepEqual(fake.warnings, ['button "bad": has no action']);
});

// ---- the ⋮ menu

/** @param {string[]} overflow */
async function menu(/** @type {import("node:test").TestContext} */ t, overflow) {
  const fake = createFakeHost();
  fake.world.props = { menu: true, width: 240, buttons: ESTRO_BUTTON_PROPS, overflow, overlay: "overlay-7" };
  const View = await loadMod(t, fake);
  const world = createCx();
  const view = new View();
  view.init(undefined, world.cx);
  const render = () => view.render(world.cx).node;
  return { fake, world, render };
}

test("the menu lists the buttons it was handed, with a pin each, at the width and height it was given", async (t) => {
  const { render } = await menu(t, ["issues", "session"]);
  const tree = render();
  assert.deepEqual(
    idsOf(tree).filter((id) => id.startsWith("menu-") || id.startsWith("pin-")),
    ["menu-issues", "pin-issues", "menu-session", "pin-session"],
  );
  assert.deepEqual(called(tree, "w"), [240]);
  assert.deepEqual(called(tree, "h"), [76]);
  assert.equal(textOf(byId(tree, "menu-issues") ?? ""), "Issues");
});

test("a click on a row closes the menu and does what the button does", async (t) => {
  const { fake, render, world } = await menu(t, ["issues"]);
  fire(byId(render(), "menu-issues"), "on_click", {}, world.cx);
  assert.deepEqual(fake.closed, ["overlay-7"]);
  assert.equal(fake.node("panel-body")?.active, "issues");
});

test("the pin brings the button to the front of the toolbar and closes the menu", async (t) => {
  const { fake, render, world } = await menu(t, ["issues"]);
  fire(byId(render(), "pin-issues"), "on_click", {}, world.cx);
  assert.deepEqual(fake.closed, ["overlay-7"]);
  assert.deepEqual(fake.world.shared.get(ARRANGEMENT_KEY), {
    estro: { order: ["issues", "files", "changes", "prs", "session"], hidden: [] },
  });
  assert.equal(fake.calls.length, 0, "pinning does not open the panel");
});

test("the keyboard reaches every row: arrows move, Enter runs, Escape closes", async (t) => {
  const { fake, render, world } = await menu(t, ["issues", "session"]);
  const key = (/** @type {string} */ name) => fire(byId(render(), "toolbar-menu"), "on_key_down", { key: name }, world.cx);
  key("down");
  assert.deepEqual(called(byId(render(), "menu-issues"), "bg"), ["#hover"]);
  key("down");
  assert.deepEqual(called(byId(render(), "menu-session"), "bg"), ["#hover"]);
  key("down");
  assert.deepEqual(called(byId(render(), "menu-issues"), "bg"), ["#hover"], "past the last row wraps to the first");
  key("up");
  key("enter");
  assert.equal(fake.node("panel-body")?.active, "session");
  assert.deepEqual(fake.closed, ["overlay-7"]);
  key("escape");
  assert.deepEqual(fake.closed, ["overlay-7", "overlay-7"]);
});

test("a key the menu does not use is left to the window", async (t) => {
  const { fake, render, world } = await menu(t, ["issues"]);
  let stopped = 0;
  const cx = { ...world.cx, stop_propagation: () => (stopped += 1) };
  fire(byId(render(), "toolbar-menu"), "on_key_down", { key: "a" }, cx);
  assert.equal(stopped, 0);
  assert.deepEqual(fake.closed, []);
});

test("with nothing hidden the menu says so", async (t) => {
  const { render } = await menu(t, []);
  const tree = render();
  assert.equal(textOf(tree), "Nothing is hidden");
  assert.deepEqual(called(tree, "h"), [42]);
});

test("a menu row for a button the layout no longer has is not drawn", async (t) => {
  const { render } = await menu(t, ["session", "gone"]);
  assert.deepEqual(
    idsOf(render()).filter((id) => id.startsWith("menu-")),
    ["menu-session"],
  );
});
