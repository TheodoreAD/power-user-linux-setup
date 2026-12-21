// Cases for the settings block of mod.json and the durations it takes. No Node imports: QuickJS loads
// this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const DEFAULTS = { dragDelayMs: 400, menuWidth: 240 };

/** @type {GoldenCase[]} */
export const cases = [
  { name: "a number is milliseconds", fn: "parseDuration", args: [400], expect: 400 },
  { name: "text with ms", fn: "parseDuration", args: ["400ms"], expect: 400 },
  { name: "text with seconds", fn: "parseDuration", args: ["1s"], expect: 1000 },
  { name: "a fraction of a second", fn: "parseDuration", args: ["1.5s"], expect: 1500 },
  { name: "minutes, with spaces around", fn: "parseDuration", args: [" 2m "], expect: 120000 },
  { name: "a space between the number and the unit is fine", fn: "parseDuration", args: ["250 ms"], expect: 250 },
  { name: "zero would never wait, so it is not a duration", fn: "parseDuration", args: [0], expect: null },
  { name: "zero with a unit is not one either", fn: "parseDuration", args: ["0ms"], expect: null },
  { name: "a negative number is not one", fn: "parseDuration", args: [-5], expect: null },
  { name: "a unit is required in text", fn: "parseDuration", args: ["10"], expect: null },
  { name: "hours are not a unit here", fn: "parseDuration", args: ["1h"], expect: null },
  { name: "words are not a duration", fn: "parseDuration", args: ["soon"], expect: null },
  { name: "a boolean is not a duration", fn: "parseDuration", args: [true], expect: null },

  { name: "no settings are the defaults", fn: "loadSettings", args: [null], expect: DEFAULTS },
  { name: "an empty block is the defaults", fn: "loadSettings", args: [{}], expect: DEFAULTS },
  {
    name: "both settings can be given",
    fn: "loadSettings",
    args: [{ drag: { delay: "1s" }, menu: { width: 300 } }],
    expect: { dragDelayMs: 1000, menuWidth: 300 },
  },
  { name: "one setting leaves the other at its default", fn: "loadSettings", args: [{ menu: { width: 180 } }], expect: { dragDelayMs: 400, menuWidth: 180 } },
  { name: "the narrowest menu is 120px", fn: "loadSettings", args: [{ menu: { width: 120 } }], expect: { dragDelayMs: 400, menuWidth: 120 } },
  { name: "a menu narrower than 120px is refused", fn: "loadSettings", args: [{ menu: { width: 119 } }], expect: { issues: ['"menu.width" must be a whole number of px, at least 120'] } },
  { name: "a fractional width is refused", fn: "loadSettings", args: [{ menu: { width: 240.5 } }], expect: { issues: ['"menu.width" must be a whole number of px, at least 120'] } },
  { name: "a width given as text is refused", fn: "loadSettings", args: [{ menu: { width: "300" } }], expect: { issues: ['"menu.width" must be a whole number of px, at least 120'] } },
  { name: "a delay that is not a duration is refused", fn: "loadSettings", args: [{ drag: { delay: "soon" } }], expect: { issues: ['"drag.delay" must be a duration such as 400, "400ms" or "1s"'] } },
  { name: "a setting that does not exist is named", fn: "loadSettings", args: [{ tabs: { max_width: 200 } }], expect: { issues: ['"tabs" is not a setting'] } },
  { name: "a key that does not exist inside a group is named", fn: "loadSettings", args: [{ menu: { height: 200 } }], expect: { issues: ['"menu.height" is not a setting'] } },
  { name: "a group that is not an object is refused", fn: "loadSettings", args: [{ drag: 5 }], expect: { issues: ['"drag" must be an object'] } },
  { name: "settings that are not an object are refused", fn: "loadSettings", args: ["fast"], expect: { issues: ['"settings" must be an object'] } },
  {
    name: "every problem is reported together, unknown keys first",
    fn: "loadSettings",
    args: [{ drag: { delay: "soon", slide: 1 }, menu: { width: 50 }, theme: "x" }],
    expect: {
      issues: [
        '"theme" is not a setting',
        '"drag.slide" is not a setting',
        '"drag.delay" must be a duration such as 400, "400ms" or "1s"',
        '"menu.width" must be a whole number of px, at least 120',
      ],
    },
  },
];
