// The status line's glyphs, drawn with a Nerd Font where the machine has one. Where it hasn't, the
// panel's own icons or a short word stand in, so the same facts show on any machine.

import { h_flex } from "gpui-base";
import { div } from "gpui-kit";
import { fonts } from "herdr";
import { codeFont, icon } from "./ui.js";

// The names one install of CaskaydiaCove Nerd Font goes by, best first.
// Half a character of this font at the panel's sizes, the space between a glyph and its words.
export const AFTER_GLYPH = 3;

const FAMILIES = ["CaskaydiaCove Nerd Font", "CaskaydiaCove NF", "CaskaydiaCove Nerd Font Mono", "CaskaydiaCove NFM"];

// Each glyph: its codepoint, how wide it is drawn in ems, and what stands in for it: an icon of the
// panel's, or a word.
/** @type {Record<string, [code: number, width: number, instead: { icon?: string, word?: string }]>} */
const GLYPHS = {
  time: [0xf051b, 0.75, { icon: "clock" }],
  working: [0xf051b, 0.75, { icon: "running" }],
  agent_time: [0xf0674, 0.92, { icon: "spark" }], // the model at work, as against the clock on the wall
  prompt: [0xf075, 0.92, { icon: "prompt" }],
  agent: [0xf06a9, 0.92, { icon: "agent" }],
  terminal: [0xf120, 1.04, { icon: "terminal" }],
  edit: [0xf044, 0.92, { icon: "edit" }],
  tool: [0xf0ad, 0.92, { icon: "other" }],
  failed: [0xf00d, 0.58, { icon: "cross" }],
  up: [0xf062, 0.69, { icon: "up" }],
  down: [0xf063, 0.69, { icon: "down" }],
  idle: [0xf186, 0.69, { icon: "moon" }],
  branch: [0xe725, 0.58, { icon: "branch" }],
  python: [0xe73c, 0.76, { word: "py" }],
  node: [0xf0399, 0.75, { word: "node" }],
  rust: [0xe7a8, 0.8, { word: "rust" }],
  go: [0xe627, 0.65, { word: "go" }],
  effort: [0xf0eb, 0.64, {}],
  fast: [0xf0e7, 0.69, { word: "fast" }],
  context: [0xf09d1, 0.85, { icon: "context" }], // a brain: what the model holds in mind
  pie: [0xf0a9e, 0.83, {}], // and the seven after it, filling up
  battery: [0xf0079, 0.54, {}], // full; the nine after it hold 10% to 90%, and one further on none
  cache: [0xf1c0, 0.81, { icon: "flame" }],
  cold: [0xf1c0, 0.81, { icon: "snowflake" }],
  five_hour: [0xf252, 0.69, { word: "5h" }],
  seven_day: [0xf073, 0.81, { word: "7d" }],
};

/** @type {string | null | undefined} */
let family; // not yet looked for

export function nerdFont() {
  if (family === undefined) {
    const installed = new Set(fonts());
    family = FAMILIES.find((name) => installed.has(name)) ?? null;
  }
  return family;
}

export const monoFont = () => nerdFont() ?? codeFont();

// `step` picks a later glyph of a family, such as a fuller pie. A Nerd Font draws most glyphs
// wider than the one cell they take, so each gets a box of its drawn width.
/**
 * @param {string} name
 * @param {import("herdr").HexColour} color
 * @param {number} [size]
 * @param {number} [step]
 */
export function glyph(name, color, size = 11.5, step = 0) {
  const [code, width, instead] = GLYPHS[name];
  const font = nerdFont();
  if (font)
    return div()
      .flex_none()
      .w(Math.round(size * width))
      .font_family(font)
      .text_size(size)
      .text_color(color)
      .child(String.fromCodePoint(code + step));
  if (instead.icon) return icon(instead.icon, color, size);
  return div()
    .flex_none()
    .text_color(color)
    .child(instead.word ?? "");
}

/**
 * @param {number} share
 * @param {import("herdr").HexColour} color
 */
const percent = (share, color) =>
  div()
    .flex_none()
    .text_color(color)
    .child(`${Math.round(100 * share)}%`);

// How much is used, as a pie that fills up; the number where the font is missing.
/**
 * @param {number} share
 * @param {import("herdr").HexColour} color
 */
export function pie(share, color) {
  if (!nerdFont()) return percent(share, color);
  return glyph("pie", color, 12, Math.min(7, Math.max(0, Math.ceil(share * 8) - 1)));
}

// How much is left, as a battery that runs down.
/**
 * @param {number} share
 * @param {import("herdr").HexColour} color
 */
export function battery(share, color) {
  if (!nerdFont()) return percent(share, color);
  const step = share >= 0.95 ? 0 : share < 0.05 ? 21 : Math.min(9, Math.max(1, Math.round(share * 10)));
  return glyph("battery", color, 12, step);
}

// A glyph with its number, or with what draws one. The words are in the tooltip.
/**
 * @param {string} key
 * @param {string} name
 * @param {import("gpui-kit").Element | string} text
 * @param {string} tooltip
 * @param {import("herdr").HexColour} color
 * @param {import("herdr").HexColour} [glyphColor]
 */
export function fact(key, name, text, tooltip, color, glyphColor = color) {
  return h_flex()
    .id(key)
    .flex_none()
    .gap(AFTER_GLYPH)
    .items_center()
    .tooltip(tooltip)
    .child(glyph(name, glyphColor))
    .child(typeof text === "string" ? div().text_color(color).child(text) : text);
}
