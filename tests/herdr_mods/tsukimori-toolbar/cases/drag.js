// Cases for how much fits on the toolbar and for dragging a button: the sizes are the metrics of
// core/overflow.js (a character 7px, padding 16, an icon and its gap 19, a gap between buttons 6, a group
// separator 9, a square control 26), so each width below is worked out from them. The drag cases include
// the rule the upstream mod's tests hold: a quick press never drags, even if the pointer slips, and a
// press that is held still does not drag either. No Node imports: QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

/** @param {string} label @param {boolean} icon @param {string} [group] */
const button = (label, icon, group) => ({ id: label.toLowerCase(), label, icon: icon ? "x" : undefined, group });

// Widths: Files 16 + 19 + 5*7 = 70; Changes 16 + 19 + 7*7 = 84; PRs 16 + 19 + 3*7 = 56; Notes (no icon) 16 + 5*7 = 51.
const FILES = button("Files", true);
const CHANGES = button("Changes", true);
const PRS = button("PRs", true);

const at = (/** @type {number} */ x, /** @type {number} */ y = 15) => ({ x, y });

/** @type {GoldenCase[]} */
export const cases = [
  // ---- overflow.js: widths
  { name: "a button's width is its padding, its icon and its label", fn: "buttonWidth", args: [FILES], expect: 70 },
  { name: "a button with no icon is narrower by the icon", fn: "buttonWidth", args: [button("Notes", false)], expect: 51 },
  { name: "a longer label is wider by seven pixels a character", fn: "buttonWidth", args: [CHANGES], expect: 84 },

  // ---- overflow.js: how many fit
  { name: "one button fits in exactly its width", fn: "fitCount", args: [[FILES, CHANGES, PRS], 70], expect: 1 },
  { name: "one pixel less and none fits", fn: "fitCount", args: [[FILES, CHANGES, PRS], 69], expect: 0 },
  { name: "two fit in their widths and the gap between: 70 + 6 + 84", fn: "fitCount", args: [[FILES, CHANGES, PRS], 160], expect: 2 },
  { name: "one pixel less and only one fits", fn: "fitCount", args: [[FILES, CHANGES, PRS], 159], expect: 1 },
  { name: "all three fit in 160 + 6 + 56", fn: "fitCount", args: [[FILES, CHANGES, PRS], 222], expect: 3 },
  { name: "a lot of room fits them all and no more", fn: "fitCount", args: [[FILES, CHANGES, PRS], 5000], expect: 3 },
  { name: "a button that does not fit stops the count even if a later, smaller one would", fn: "fitCount", args: [[CHANGES, FILES], 80], expect: 0 },
  { name: "no buttons fit nothing", fn: "fitCount", args: [[], 500], expect: 0 },
  {
    name: "a change of group costs a separator: 70 + 6 + 9 + 84",
    fn: "fitCount",
    args: [[button("Files", true, "panels"), button("Changes", true, "tools")], 169],
    expect: 2,
  },
  {
    name: "a change of group costs a separator, so one pixel less fits one",
    fn: "fitCount",
    args: [[button("Files", true, "panels"), button("Changes", true, "tools")], 168],
    expect: 1,
  },
  {
    name: "buttons of one group need no separator",
    fn: "fitCount",
    args: [[button("Files", true, "panels"), button("Changes", true, "panels")], 160],
    expect: 2,
  },

  // ---- overflow.js: the room
  {
    name: "the room is the bar less its padding, the inset, and the + and the ⋮ with a gap each",
    fn: "toolbarSpace",
    args: [1000, { windowControls: 0, inset: 10 }],
    expect: 906,
  },
  {
    name: "three window buttons take three more squares and gaps",
    fn: "toolbarSpace",
    args: [1000, { windowControls: 3, inset: 10 }],
    expect: 810,
  },
  { name: "a bar too narrow for its fixed parts has no room, not a negative one", fn: "toolbarSpace", args: [100, { windowControls: 3, inset: 10 }], expect: 0 },
  { name: "a wider inset takes room", fn: "toolbarSpace", args: [1000, { windowControls: 0, inset: 76 }], expect: 840 },

  // ---- overflow.js: the menu
  { name: "an empty menu is as tall as one row", fn: "menuHeight", args: [0], expect: 42 },
  { name: "one row is 32px, with 5px padding above and below, and 2 more", fn: "menuHeight", args: [1], expect: 42 },
  { name: "two rows have 2px between them", fn: "menuHeight", args: [2], expect: 76 },
  { name: "twelve rows still fit", fn: "menuHeight", args: [12], expect: 416 },
  { name: "more rows scroll inside 420px", fn: "menuHeight", args: [40], expect: 420 },
  {
    name: "the menu opens right-aligned under the ⋮ (the upstream's case)",
    fn: "menuAnchor",
    args: [{ x: 1000, y: 10, width: 26, height: 26 }, null, 240],
    expect: { x: 786, y: 42 },
  },
  { name: "the menu never opens left of the window", fn: "menuAnchor", args: [{ x: 100, y: 10, width: 26, height: 26 }, null, 240], expect: { x: 0, y: 42 } },
  {
    name: "with only the bar known, the menu opens under its right edge",
    fn: "menuAnchor",
    args: [null, { x: 200, y: 0, width: 800, height: 42 }, 240],
    expect: { x: 750, y: 42 },
  },
  { name: "with nothing known the menu opens where the pointer is", fn: "menuAnchor", args: [null, null, 240], expect: null },

  // ---- drag.js: when a press becomes a drag
  { name: "a press that has not lasted is not ready, however far it moved", fn: "dragReady", args: [{ start: at(20), pressedAt: 0 }, at(60), 399, 400], expect: false },
  { name: "a press held for the delay and moved the distance is ready", fn: "dragReady", args: [{ start: at(20), pressedAt: 0 }, at(60), 400, 400], expect: true },
  { name: "a press held but moved too little is not ready", fn: "dragReady", args: [{ start: at(20), pressedAt: 0 }, at(28), 900, 400], expect: false },
  { name: "twelve pixels is far enough", fn: "dragReady", args: [{ start: at(20), pressedAt: 0 }, at(32), 400, 400], expect: true },
  { name: "eleven pixels is not", fn: "dragReady", args: [{ start: at(20), pressedAt: 0 }, at(31), 400, 400], expect: false },
  { name: "the distance counts both ways, so eight across and nine down is twelve", fn: "dragReady", args: [{ start: at(20, 15), pressedAt: 0 }, at(28, 24), 400, 400], expect: true },
  { name: "a shorter delay setting drags sooner", fn: "dragReady", args: [{ start: at(20), pressedAt: 1000 }, at(60), 1150, 150], expect: true },

  // ---- drag.js: the slot under the pointer
  { name: "the left half of the third button is the gap before it", fn: "slotAt", args: [2, { x: 100, y: 0, width: 100, height: 30 }, 149], expect: 2 },
  { name: "the exact middle still counts as the left half", fn: "slotAt", args: [2, { x: 100, y: 0, width: 100, height: 30 }, 150], expect: 2 },
  { name: "the right half of the third button is the gap after it", fn: "slotAt", args: [2, { x: 100, y: 0, width: 100, height: 30 }, 151], expect: 3 },
  { name: "the first button's left edge is the first gap", fn: "slotAt", args: [0, { x: 10, y: 0, width: 60, height: 30 }, 10], expect: 0 },

  // ---- drag.js: the copy that follows the pointer
  { name: "the copy sits a little right of the pointer", fn: "previewLeft", args: [500, 100, 1200, 120], expect: 412 },
  { name: "near the bar's right edge it moves to the pointer's left", fn: "previewLeft", args: [1250, 100, 1200, 120], expect: 1018 },
  { name: "it never starts left of the bar", fn: "previewLeft", args: [105, 100, 100, 120], expect: 0 },
  { name: "a short label's copy is 90px wide at least", fn: "previewWidth", args: ["Files", false], expect: 90 },
  { name: "an icon makes the copy wider", fn: "previewWidth", args: ["Changes", true], expect: 108 },
  { name: "a long label's copy stops at 200px", fn: "previewWidth", args: ["A very long button label indeed, longer", true], expect: 200 },

  // ---- drag.js: what a release does
  {
    name: "a quick press is a click even if the pointer slipped",
    fn: "dragRun",
    args: [{ id: "a", label: "A" }, { point: at(20), now: 0 }, [{ point: at(60), now: 100 }], 400],
    expect: { active: false, drop: { kind: "click" } },
  },
  {
    name: "a long press that did not move is a click",
    fn: "dragRun",
    args: [{ id: "a", label: "A" }, { point: at(20), now: 0 }, [{ point: at(22), now: 900 }], 400],
    expect: { active: false, drop: { kind: "click" } },
  },
  {
    name: "a slip is not a drag, but the same press held past the delay and moved is",
    fn: "dragRun",
    args: [{ id: "a", label: "A" }, { point: at(20), now: 0 }, [{ point: at(60), now: 100 }, { point: at(28), now: 500 }, { point: at(60), now: 520 }], 400],
    expect: { active: true, drop: { kind: "cancel" } },
  },
  {
    name: "a drag released over a gap places the button there",
    fn: "dragRun",
    args: [{ id: "a", label: "A" }, { point: at(20), now: 0 }, [{ point: at(180), now: 500, target: { kind: "slot", slot: 2 } }], 400],
    expect: { active: true, drop: { kind: "place", slot: 2 } },
  },
  {
    name: "a drag released over the ⋮ hides the button",
    fn: "dragRun",
    args: [{ id: "a", label: "A" }, { point: at(20), now: 0 }, [{ point: at(900), now: 500, target: { kind: "overflow" } }], 400],
    expect: { active: true, drop: { kind: "hide" } },
  },
  {
    name: "a drag released over nothing does nothing",
    fn: "dragRun",
    args: [{ id: "a", label: "A" }, { point: at(20), now: 0 }, [{ point: at(900), now: 500 }], 400],
    expect: { active: true, drop: { kind: "cancel" } },
  },
  {
    name: "aiming before the press is a drag is ignored, so a click on a button stays a click",
    fn: "dragRun",
    args: [{ id: "a", label: "A" }, { point: at(20), now: 0 }, [{ point: at(25), now: 100, target: { kind: "slot", slot: 1 } }], 400],
    expect: { active: false, drop: { kind: "click" } },
  },
  {
    name: "the target stays while the pointer moves on",
    fn: "dragRun",
    args: [
      { id: "a", label: "A" },
      { point: at(20), now: 0 },
      [{ point: at(180), now: 500, target: { kind: "slot", slot: 1 } }, { point: at(20), now: 600 }],
      400,
    ],
    expect: { active: true, drop: { kind: "place", slot: 1 } },
  },
  {
    name: "leaving every target clears it",
    fn: "dragRun",
    args: [
      { id: "a", label: "A" },
      { point: at(20), now: 0 },
      [{ point: at(180), now: 500, target: { kind: "slot", slot: 1 } }, { point: at(190), now: 520, target: null }],
      400,
    ],
    expect: { active: true, drop: { kind: "cancel" } },
  },
];
