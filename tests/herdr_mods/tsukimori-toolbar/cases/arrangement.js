// Cases for the saved arrangement: what it keeps, how the buttons are ordered and split between the
// toolbar and the ⋮, and what a drop or a pin writes. Several are the cases of the upstream mod's own
// tests (hidden actions sort alphabetically and can be pinned; a button dropped beside another) restated
// for this mod's functions. Expectations are worked out by hand. No Node imports: QuickJS loads this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

/** @param {string} id @param {string} [label] */
const b = (id, label = id) => ({ id, label });

const ABC = [b("a"), b("b"), b("c")];
const NONE = { order: [], hidden: [] };

/** @type {GoldenCase[]} */
export const cases = [
  // ---- what is kept
  { name: "nothing saved is an empty arrangement", fn: "normalisePreferences", args: [null], expect: NONE },
  {
    name: "a saved entry is cleaned: repeats and non-strings go, other keys go",
    fn: "normalisePreferences",
    args: [{ hidden: ["x", "x", null], order: ["a", 4, "a", "b"], pinned: ["old"] }],
    expect: { order: ["a", "b"], hidden: ["x"] },
  },
  { name: "a saved entry that is not an object is an empty arrangement", fn: "normalisePreferences", args: ["files"], expect: NONE },
  { name: "lists that are not lists are empty", fn: "normalisePreferences", args: [{ order: "a", hidden: { 0: "x" } }], expect: NONE },
  {
    name: "a layout's arrangement is its own entry",
    fn: "preferencesOf",
    args: [{ estro: { order: ["b"], hidden: ["a"] }, main: { order: ["c"], hidden: [] } }, "estro"],
    expect: { order: ["b"], hidden: ["a"] },
  },
  {
    name: "another layout starts with nothing",
    fn: "preferencesOf",
    args: [{ estro: { order: ["b"], hidden: ["a"] } }, "main"],
    expect: NONE,
  },
  { name: "saved state that is not an object is read as nothing", fn: "preferencesOf", args: ["junk", "estro"], expect: NONE },
  { name: "no saved state is read as nothing", fn: "preferencesOf", args: [null, "estro"], expect: NONE },
  {
    name: "writing a layout's arrangement leaves every other layout's as it was",
    fn: "withPreferences",
    args: [{ main: { order: ["c"], hidden: [] } }, "estro", { order: ["a"], hidden: ["b"] }],
    expect: { main: { order: ["c"], hidden: [] }, estro: { order: ["a"], hidden: ["b"] } },
  },
  {
    name: "writing over a layout's arrangement replaces it",
    fn: "withPreferences",
    args: [{ estro: { order: ["x"], hidden: ["y"] } }, "estro", { order: ["a"], hidden: [] }],
    expect: { estro: { order: ["a"], hidden: [] } },
  },
  {
    name: "writing where nothing usable was saved starts afresh",
    fn: "withPreferences",
    args: [[1, 2], "estro", { order: [], hidden: ["a"] }],
    expect: { estro: { order: [], hidden: ["a"] } },
  },

  // ---- order
  { name: "with no order the buttons stay as the layout wrote them", fn: "arrangedIds", args: [ABC, NONE], expect: ["a", "b", "c"] },
  { name: "ranked buttons come first, in rank order", fn: "arrangedIds", args: [ABC, { order: ["c", "a"], hidden: [] }], expect: ["c", "a", "b"] },
  { name: "an id nobody defines is ignored", fn: "arrangedIds", args: [ABC, { order: ["zzz", "b"], hidden: [] }], expect: ["b", "a", "c"] },
  {
    name: "a button added after the arrangement was saved goes last, in the layout's order",
    fn: "arrangedIds",
    args: [[b("a"), b("new1"), b("b"), b("new2")], { order: ["b", "a"], hidden: [] }],
    expect: ["b", "a", "new1", "new2"],
  },

  // ---- toolbar and ⋮
  {
    name: "hidden buttons go to the menu, alphabetically by label ignoring case, and the toolbar is cut to its room",
    fn: "partitionIds",
    args: [[b("z", "Zulu"), b("b", "beta"), b("a", "Alpha")], { order: [], hidden: ["z", "b"] }, 1],
    expect: { visible: ["a"], overflow: ["b", "z"] },
  },
  {
    name: "a button with no room goes to the menu though nobody hid it",
    fn: "partitionIds",
    args: [[b("a"), b("b"), b("c")], NONE, 2],
    expect: { visible: ["a", "b"], overflow: ["c"] },
  },
  {
    name: "room for none puts everything in the menu",
    fn: "partitionIds",
    args: [[b("z", "Zulu"), b("a", "Alpha"), b("m", "mid")], NONE, 0],
    expect: { visible: [], overflow: ["a", "m", "z"] },
  },
  {
    name: "more room than buttons shows every button that is not hidden",
    fn: "partitionIds",
    args: [ABC, { order: [], hidden: ["b"] }, 9],
    expect: { visible: ["a", "c"], overflow: ["b"] },
  },
  { name: "a negative room is none", fn: "partitionIds", args: [ABC, NONE, -3], expect: { visible: [], overflow: ["a", "b", "c"] } },
  { name: "a fraction of room is rounded down", fn: "partitionIds", args: [ABC, NONE, 1.9], expect: { visible: ["a"], overflow: ["b", "c"] } },
  {
    name: "the same label sorts by id",
    fn: "partitionIds",
    args: [[b("y", "Same"), b("x", "same"), b("w", "Other")], NONE, 0],
    expect: { visible: [], overflow: ["w", "x", "y"] },
  },
  {
    name: "the saved order decides which buttons make the cut",
    fn: "partitionIds",
    args: [ABC, { order: ["c"], hidden: [] }, 1],
    expect: { visible: ["c"], overflow: ["a", "b"] },
  },

  // ---- hide
  { name: "dropping a button on the menu hides it", fn: "hide", args: [NONE, "b"], expect: { order: [], hidden: ["b"] } },
  { name: "hiding twice hides once", fn: "hide", args: [{ order: ["a"], hidden: ["b"] }, "b"], expect: { order: ["a"], hidden: ["b"] } },
  { name: "hiding keeps the order, so the button returns to its place", fn: "hide", args: [{ order: ["c", "a", "b"], hidden: [] }, "a"], expect: { order: ["c", "a", "b"], hidden: ["a"] } },

  // ---- place
  {
    name: "a button dropped before the first goes first",
    fn: "place",
    args: [ABC, NONE, "c", ["a", "b", "c"], 0],
    expect: { order: ["c", "a", "b"], hidden: [] },
  },
  {
    name: "a button dropped after the last goes last",
    fn: "place",
    args: [ABC, NONE, "a", ["a", "b", "c"], 3],
    expect: { order: ["b", "c", "a"], hidden: [] },
  },
  {
    name: "a button dropped between two goes between them",
    fn: "place",
    args: [ABC, NONE, "a", ["a", "b", "c"], 2],
    expect: { order: ["b", "a", "c"], hidden: [] },
  },
  {
    name: "a button dropped in the gap before itself stays where it is",
    fn: "place",
    args: [ABC, NONE, "b", ["a", "b", "c"], 1],
    expect: { order: ["a", "b", "c"], hidden: [] },
  },
  {
    name: "a button dropped in the gap after itself stays where it is",
    fn: "place",
    args: [ABC, NONE, "b", ["a", "b", "c"], 2],
    expect: { order: ["a", "b", "c"], hidden: [] },
  },
  {
    name: "a button dropped far past the end goes last",
    fn: "place",
    args: [ABC, NONE, "a", ["a", "b", "c"], 99],
    expect: { order: ["b", "c", "a"], hidden: [] },
  },
  {
    name: "a hidden button placed on the toolbar is shown again, where it was dropped",
    fn: "place",
    args: [ABC, { order: [], hidden: ["b"] }, "b", ["a", "c"], 1],
    expect: { order: ["a", "b", "c"], hidden: [] },
  },
  {
    name: "a button squeezed out of the toolbar for room can be dropped on it",
    fn: "place",
    args: [ABC, NONE, "c", ["a", "b"], 0],
    expect: { order: ["c", "a", "b"], hidden: [] },
  },
  {
    name: "an id nobody defines is dropped from the order when it is written",
    fn: "place",
    args: [ABC, { order: ["gone", "c"], hidden: [] }, "a", ["c", "a", "b"], 0],
    expect: { order: ["a", "c", "b"], hidden: [] },
  },
  {
    name: "a button moves among the buttons of the toolbar and keeps the rank of the ones in the menu",
    fn: "place",
    args: [[b("a"), b("b"), b("c"), b("d")], { order: ["a", "b", "c", "d"], hidden: ["b"] }, "d", ["a", "c", "d"], 1],
    expect: { order: ["a", "b", "d", "c"], hidden: ["b"] },
  },
  {
    name: "after hiding two buttons the one pinned first is shown first, then one placed after it (the upstream's case)",
    fn: "place",
    args: [[b("z", "Zulu"), b("b", "beta"), b("a", "Alpha")], { order: ["b", "z", "a"], hidden: ["z"] }, "a", ["b"], 1],
    expect: { order: ["b", "a", "z"], hidden: ["z"] },
  },

  // ---- pin
  {
    name: "a pin brings a hidden button to the front and shows it",
    fn: "pin",
    args: [ABC, { order: [], hidden: ["c", "b"] }, "c"],
    expect: { order: ["c", "a", "b"], hidden: ["b"] },
  },
  {
    name: "a pin brings a button squeezed out of the toolbar to the front",
    fn: "pin",
    args: [ABC, { order: ["a", "b", "c"], hidden: [] }, "c"],
    expect: { order: ["c", "a", "b"], hidden: [] },
  },
  {
    name: "a pin on a button already first changes nothing",
    fn: "pin",
    args: [ABC, NONE, "a"],
    expect: { order: ["a", "b", "c"], hidden: [] },
  },
];
