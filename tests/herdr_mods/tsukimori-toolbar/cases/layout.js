// Cases for the layout tree, the button definitions, the commands, the window's buttons and the menu's
// keys. Each case is `{ name, fn, args, expect }`: the function in core-functions.js, its JSON
// arguments, and the JSON it must answer. Expectations are worked out by hand from what the module says
// it does, never copied from its output. Plain data and no Node imports, because QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const PANEL_BODY = { id: "panel-body", active: "files", children: [{ id: "files" }, { id: "changes" }, { id: "prs" }] };

/** The estro layout, cut to what the toolbar reads: the panel, its stack, the sidebar and a centre. */
const LAYOUT = {
  id: "root",
  traffic_lights: [12, 16],
  children: [
    { id: "sidebar", size: { px: 268 }, children: [] },
    { id: "panel", hidden: false, children: [PANEL_BODY] },
    { id: "center", active: "main", children: [{ id: "main" }, { id: "browser" }] },
  ],
};

/** The same layout with the panel closed. */
const CLOSED = { ...LAYOUT, children: [LAYOUT.children[0], { id: "panel", hidden: true, children: [PANEL_BODY] }, LAYOUT.children[2]] };

const FILES = { type: "panel", container: "panel", stack: "panel-body", target: "files" };
const CHANGES = { type: "panel", container: "panel", stack: "panel-body", target: "changes" };

/** A panel button, as `parseButtons` returns it. */
const panelButton = (/** @type {string} */ id) => ({
  id,
  label: id,
  action: { type: "panel", container: "panel", stack: "panel-body", target: id },
});
const paletteButton = { id: "palette", label: "Commands", action: { type: "command", name: "app.palette", args: {} } };

/** @type {GoldenCase[]} */
export const cases = [
  // ---- layout-tree.js
  { name: "findNode finds a deep node by id", fn: "findNodeId", args: [LAYOUT, "panel-body"], expect: "panel-body" },
  { name: "findNode finds the root", fn: "findNodeId", args: [LAYOUT, "root"], expect: "root" },
  { name: "findNode answers nothing for an id the layout lacks", fn: "findNodeId", args: [LAYOUT, "nope"], expect: null },
  { name: "findNode copes with no layout", fn: "findNodeId", args: [null, "panel"], expect: null },
  { name: "findNode copes with a layout that is not a tree", fn: "findNodeId", args: [{ id: "root", children: "none" }, "panel"], expect: null },
  { name: "childIds lists a stack's children in order", fn: "childIds", args: [LAYOUT, "panel-body"], expect: ["files", "changes", "prs"] },
  { name: "childIds of a missing node is empty", fn: "childIds", args: [LAYOUT, "nope"], expect: [] },
  { name: "childIds skips a child with no id", fn: "childIds", args: [{ id: "s", children: [{ id: "a" }, { name: "b" }, "c", { id: "d" }] }, "s"], expect: ["a", "d"] },
  { name: "a panel is shown when its stack has it selected and the container is open", fn: "isPanelShown", args: [FILES, LAYOUT], expect: true },
  { name: "a panel the stack has not selected is not shown", fn: "isPanelShown", args: [CHANGES, LAYOUT], expect: false },
  { name: "no panel is shown while the container is hidden", fn: "isPanelShown", args: [FILES, CLOSED], expect: false },
  { name: "a panel of a layout without the container is not shown", fn: "isPanelShown", args: [FILES, { id: "root" }], expect: false },
  {
    name: "toggling the shown panel hides the container",
    fn: "planPanel",
    args: [FILES, LAYOUT, "toggle"],
    expect: ['layout.hide {"id":"panel"}'],
  },
  {
    name: "toggling another panel selects it and shows the container",
    fn: "planPanel",
    args: [CHANGES, LAYOUT, "toggle"],
    expect: ['layout.select {"stack":"panel-body","child":"changes"}', 'layout.show {"id":"panel"}'],
  },
  {
    name: "toggling a panel while the container is closed opens it",
    fn: "planPanel",
    args: [FILES, CLOSED, "toggle"],
    expect: ['layout.select {"stack":"panel-body","child":"files"}', 'layout.show {"id":"panel"}'],
  },
  {
    name: "showing the panel that is shown does not hide it",
    fn: "planPanel",
    args: [FILES, LAYOUT, "show"],
    expect: ['layout.select {"stack":"panel-body","child":"files"}', 'layout.show {"id":"panel"}'],
  },
  {
    name: "a panel action naming a child the stack lacks is refused",
    fn: "planPanel",
    args: [{ ...FILES, target: "nope" }, LAYOUT, "toggle"],
    expect: { error: 'the layout has no "nope" in "panel-body" inside "panel"' },
  },
  {
    name: "a panel action naming a container the layout lacks is refused",
    fn: "planPanel",
    args: [{ ...FILES, container: "drawer" }, LAYOUT, "toggle"],
    expect: { error: 'the layout has no "files" in "panel-body" inside "drawer"' },
  },
  {
    name: "a panel action naming a stack the layout lacks is refused",
    fn: "planPanel",
    args: [{ ...FILES, stack: "nope" }, LAYOUT, "show"],
    expect: { error: 'the layout has no "files" in "nope" inside "panel"' },
  },

  // ---- buttons.js
  {
    name: "no definitions give the two default panels, each shown only while its node exists",
    fn: "parseButtons",
    args: [null],
    expect: {
      buttons: [
        {
          id: "files",
          label: "Files",
          icon: "file",
          whenNode: "files",
          action: { type: "panel", container: "panel", stack: "panel-body", target: "files" },
        },
        {
          id: "changes",
          label: "Changes",
          icon: "changes",
          whenNode: "changes",
          action: { type: "panel", container: "panel", stack: "panel-body", target: "changes" },
        },
      ],
      problems: [],
    },
  },
  { name: "definitions that are not a list give no buttons and say so", fn: "parseButtons", args: [{ id: "x" }], expect: { buttons: [], problems: ["buttons must be a list"] } },
  { name: "an empty list is a toolbar with no buttons", fn: "parseButtons", args: [[]], expect: { buttons: [], problems: [] } },
  {
    name: "a command button keeps its label, tooltip, group and args",
    fn: "parseButtons",
    args: [
      [
        {
          id: "palette",
          label: "Commands",
          tooltip: "Open the command palette",
          group: "tools",
          icon: "mods/x/icon.svg",
          action: { type: "command", name: "app.palette", args: { section: "look" } },
        },
      ],
    ],
    expect: {
      buttons: [
        {
          id: "palette",
          label: "Commands",
          tooltip: "Open the command palette",
          group: "tools",
          icon: "mods/x/icon.svg",
          action: { type: "command", name: "app.palette", args: { section: "look" } },
        },
      ],
      problems: [],
    },
  },
  {
    name: "a button with no label is labelled by its id, and a command with no args has an empty object",
    fn: "parseButtons",
    args: [[{ id: "go", action: { type: "command", name: "tab.new" } }]],
    expect: { buttons: [{ id: "go", label: "go", action: { type: "command", name: "tab.new", args: {} } }], problems: [] },
  },
  {
    name: "a button with a when keeps its node",
    fn: "parseButtons",
    args: [[{ id: "prs", when: { node: "pull-requests" }, action: { type: "command", name: "x.y" } }]],
    expect: { buttons: [{ id: "prs", label: "prs", whenNode: "pull-requests", action: { type: "command", name: "x.y", args: {} } }], problems: [] },
  },
  {
    name: "a repeated id keeps the first definition and reports the second",
    fn: "parseButtons",
    args: [
      [
        { id: "a", label: "First", action: { type: "command", name: "x.y" } },
        { id: "a", label: "Second", action: { type: "command", name: "x.z" } },
      ],
    ],
    expect: {
      buttons: [{ id: "a", label: "First", action: { type: "command", name: "x.y", args: {} } }],
      problems: ['button "a" is defined twice; the first one is kept'],
    },
  },
  {
    name: "every unusable definition is left out and named",
    fn: "parseButtons",
    args: [
      [
        "text",
        { label: "No id", action: { type: "command", name: "x.y" } },
        { id: "", action: { type: "command", name: "x.y" } },
        { id: "no-action" },
        { id: "bad-type", action: { type: "sequence", actions: [] } },
        { id: "no-name", action: { type: "command" } },
        { id: "bad-args", action: { type: "command", name: "x.y", args: [1] } },
        { id: "half-panel", action: { type: "panel", container: "panel", stack: "panel-body" } },
        { id: "bad-when", when: "changes", action: { type: "command", name: "x.y" } },
        { id: "empty-when", when: {}, action: { type: "command", name: "x.y" } },
        { id: "fine", action: { type: "command", name: "x.y" } },
      ],
    ],
    expect: {
      buttons: [{ id: "fine", label: "fine", action: { type: "command", name: "x.y", args: {} } }],
      problems: [
        "button 1 is not an object",
        "button 2 has no id",
        "button 3 has no id",
        'button "no-action": has no action',
        'button "bad-type": the action type "sequence" is not "panel" or "command"',
        'button "no-name": a "command" action needs a name',
        'button "bad-args": the command\'s args must be an object',
        'button "half-panel": a "panel" action needs container, stack and target',
        'button "bad-when": when must be { "node": "<layout node id>" }',
        'button "empty-when": when must be { "node": "<layout node id>" }',
      ],
    },
  },
  {
    name: "a button whose when node exists and is open is shown",
    fn: "shownButtonIds",
    args: [[{ id: "changes", label: "Changes", whenNode: "panel-body" }], LAYOUT],
    expect: ["changes"],
  },
  {
    name: "a button whose when node is missing is not shown",
    fn: "shownButtonIds",
    args: [[{ id: "a", label: "A" }, { id: "b", label: "B", whenNode: "nope" }], LAYOUT],
    expect: ["a"],
  },
  {
    name: "a button whose when node is hidden is not shown",
    fn: "shownButtonIds",
    args: [[{ id: "a", label: "A", whenNode: "panel" }], CLOSED],
    expect: [],
  },
  { name: "a bundled icon is named without a path", fn: "iconPath", args: ["file"], expect: "mods/tsukimori-toolbar/icons/file.svg" },
  { name: "an icon with a slash is a path under the app's folder", fn: "iconPath", args: ["mods/branch-pr/icons/pull-request.svg"], expect: "mods/branch-pr/icons/pull-request.svg" },

  // ---- commands.js
  { name: "button:<id> runs that button", fn: "parseCommand", args: ["button:files"], expect: { kind: "button", id: "files" } },
  { name: "a button id may hold a colon", fn: "parseCommand", args: ["button:a:b"], expect: { kind: "button", id: "a:b" } },
  { name: "button: with no id is not a command", fn: "parseCommand", args: ["button:"], expect: null },
  { name: "overflow opens the menu", fn: "parseCommand", args: ["overflow"], expect: { kind: "overflow" } },
  { name: "next-panel steps forward", fn: "parseCommand", args: ["next-panel"], expect: { kind: "cycle", delta: 1 } },
  { name: "previous-panel steps back", fn: "parseCommand", args: ["previous-panel"], expect: { kind: "cycle", delta: -1 } },
  { name: "an unknown command is nothing", fn: "parseCommand", args: ["nope"], expect: null },
  { name: "commands are case sensitive", fn: "parseCommand", args: ["Overflow"], expect: null },
  { name: "the empty command is nothing", fn: "parseCommand", args: [""], expect: null },
  {
    name: "the next panel after the one shown is the next panel button",
    fn: "panelAfterId",
    args: [[panelButton("files"), paletteButton, panelButton("changes"), panelButton("prs")], LAYOUT, 1],
    expect: "changes",
  },
  {
    name: "the panel before the first wraps to the last",
    fn: "panelAfterId",
    args: [[panelButton("files"), paletteButton, panelButton("changes"), panelButton("prs")], LAYOUT, -1],
    expect: "prs",
  },
  {
    name: "the panel after the last wraps to the first",
    fn: "panelAfterId",
    args: [[panelButton("files"), panelButton("changes"), panelButton("prs")], { ...LAYOUT, children: [{ id: "panel", children: [{ ...PANEL_BODY, active: "prs" }] }] }, 1],
    expect: "files",
  },
  {
    name: "with the panel closed, forward lands on the first panel button",
    fn: "panelAfterId",
    args: [[panelButton("files"), panelButton("changes")], CLOSED, 1],
    expect: "files",
  },
  {
    name: "with the panel closed, back lands on the last panel button",
    fn: "panelAfterId",
    args: [[panelButton("files"), panelButton("changes")], CLOSED, -1],
    expect: "changes",
  },
  { name: "buttons that run commands are not panels to step through", fn: "panelAfterId", args: [[paletteButton], LAYOUT, 1], expect: null },
  { name: "no buttons, no next panel", fn: "panelAfterId", args: [[], LAYOUT, 1], expect: null },

  // ---- menu-keys.js
  { name: "down from nothing highlights the first row", fn: "menuKey", args: ["down", -1, 3], expect: { index: 0, act: "none" } },
  { name: "down from the last row wraps to the first", fn: "menuKey", args: ["down", 2, 3], expect: { index: 0, act: "none" } },
  { name: "up from the first row wraps to the last", fn: "menuKey", args: ["up", 0, 3], expect: { index: 2, act: "none" } },
  { name: "up from nothing highlights the last row", fn: "menuKey", args: ["up", -1, 3], expect: { index: 2, act: "none" } },
  { name: "home goes to the first row", fn: "menuKey", args: ["home", 2, 3], expect: { index: 0, act: "none" } },
  { name: "end goes to the last row", fn: "menuKey", args: ["end", 0, 3], expect: { index: 2, act: "none" } },
  { name: "enter on a highlighted row chooses it", fn: "menuKey", args: ["enter", 1, 3], expect: { index: 1, act: "choose" } },
  { name: "enter with nothing highlighted does nothing", fn: "menuKey", args: ["enter", -1, 3], expect: { index: -1, act: "none" } },
  { name: "escape closes the menu", fn: "menuKey", args: ["escape", 1, 3], expect: { index: 1, act: "close" } },
  { name: "escape closes an empty menu", fn: "menuKey", args: ["escape", -1, 0], expect: { index: -1, act: "close" } },
  { name: "arrows in an empty menu stay on nothing", fn: "menuKey", args: ["down", -1, 0], expect: { index: -1, act: "none" } },
  { name: "a letter is left to the window", fn: "menuKey", args: ["a", 0, 3], expect: null },
  { name: "a letter in an empty menu is left to the window", fn: "menuKey", args: ["a", -1, 0], expect: null },

  // ---- window-controls.js
  { name: "no window, no controls", fn: "windowControls", args: [null], expect: [] },
  {
    name: "a window the system draws controls for needs none",
    fn: "windowControls",
    args: [{ platform: "macos", titlebar: "none", buttons: false, maximized: false, fullscreen: false }],
    expect: [],
  },
  {
    name: "a window that wants controls gets minimize, maximize and close",
    fn: "windowControls",
    args: [{ platform: "windows", titlebar: "none", buttons: true, maximized: false, fullscreen: false }],
    expect: [
      { id: "minimize", icon: "minimize", label: "Minimize", command: "window.minimize" },
      { id: "maximize", icon: "maximize", label: "Maximize", command: "window.maximize" },
      { id: "close", icon: "close", label: "Close window", command: "window.close" },
    ],
  },
  {
    name: "a maximized window offers restore in the place of maximize",
    fn: "windowControls",
    args: [{ platform: "linux", titlebar: "none", buttons: true, maximized: true, fullscreen: false }],
    expect: [
      { id: "minimize", icon: "minimize", label: "Minimize", command: "window.minimize" },
      { id: "maximize", icon: "restore", label: "Restore", command: "window.maximize" },
      { id: "close", icon: "close", label: "Close window", command: "window.close" },
    ],
  },
  { name: "no window, the usual left padding", fn: "leftInset", args: [null, LAYOUT, 1], expect: 10 },
  {
    name: "linux needs no room for traffic lights",
    fn: "leftInset",
    args: [{ platform: "linux", titlebar: "none", buttons: true, maximized: false, fullscreen: false }, LAYOUT, 1],
    expect: 10,
  },
  {
    name: "macOS with a title bar needs none either",
    fn: "leftInset",
    args: [{ platform: "macos", titlebar: "system", buttons: false, maximized: false, fullscreen: false }, LAYOUT, 1],
    expect: 10,
  },
  {
    name: "macOS full screen has no traffic lights over the bar",
    fn: "leftInset",
    args: [{ platform: "macos", titlebar: "none", buttons: false, maximized: false, fullscreen: true }, LAYOUT, 1],
    expect: 10,
  },
  {
    name: "a sidebar that is wide enough already clears the traffic lights",
    fn: "leftInset",
    args: [{ platform: "macos", titlebar: "none", buttons: false, maximized: false, fullscreen: false }, LAYOUT, 1],
    expect: 10,
  },
  {
    name: "with the sidebar hidden the bar leaves room for the traffic lights",
    fn: "leftInset",
    args: [
      { platform: "macos", titlebar: "none", buttons: false, maximized: false, fullscreen: false },
      { ...LAYOUT, children: [{ id: "sidebar", hidden: true, size: { px: 268 } }] },
      1,
    ],
    expect: 76,
  },
  {
    name: "with no sidebar at all the bar leaves room too, scaled by the zoom",
    fn: "leftInset",
    args: [{ platform: "macos", titlebar: "none", buttons: false, maximized: false, fullscreen: false }, { id: "root", traffic_lights: [12, 16], children: [] }, 2],
    expect: 38,
  },
  {
    name: "a layout with no traffic_lights leaves the usual padding",
    fn: "leftInset",
    args: [{ platform: "macos", titlebar: "none", buttons: false, maximized: false, fullscreen: false }, { id: "root", children: [] }, 1],
    expect: 10,
  },
  { name: "uniqueStrings keeps each string once, in order", fn: "uniqueStrings", args: [["b", "a", "b", 3, null, "a", "c"]], expect: ["b", "a", "c"] },
  { name: "uniqueStrings of something that is not a list is empty", fn: "uniqueStrings", args: [{ 0: "a" }], expect: [] },
];
