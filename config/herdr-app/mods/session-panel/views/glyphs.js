// The status line's glyphs, drawn with a Nerd Font where the machine has one. Where it hasn't, the
// panel's own icons or a short word stand in, so the same facts show on any machine.
import { div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { fonts } from "herdr";
import { codeFont, icon } from "./ui.js";

// The names one install of CaskaydiaCove Nerd Font goes by, best first.
const FAMILIES = ["CaskaydiaCove Nerd Font", "CaskaydiaCove NF", "CaskaydiaCove Nerd Font Mono", "CaskaydiaCove NFM"];

// Each glyph: its codepoint, then what stands in for it: an icon of the panel's, or a word.
const GLYPHS = {
  time: [0xf051b, { icon: "clock" }],
  working: [0xf051b, { icon: "running" }],
  prompt: [0xf075, { icon: "prompt" }],
  agent: [0xf06a9, { icon: "agent" }],
  terminal: [0xf120, { icon: "terminal" }],
  edit: [0xf044, { icon: "edit" }],
  tool: [0xf0ad, { icon: "other" }],
  failed: [0xf00d, { icon: "cross" }],
  up: [0xf062, { icon: "up" }],
  down: [0xf063, { icon: "down" }],
  idle: [0xf186, { icon: "moon" }],
  branch: [0xe725, { icon: "branch" }],
  python: [0xe73c, { word: "py" }],
  node: [0xf0399, { word: "node" }],
  rust: [0xe7a8, { word: "rust" }],
  go: [0xe627, { word: "go" }],
  effort: [0xf0eb, {}],
  fast: [0xf0e7, { word: "fast" }],
  context: [0xf09d1, { icon: "context" }], // a brain: what the model holds in mind
  pie: [0xf0a9e, {}], // and the seven after it, filling up
  battery: [0xf0079, {}], // full; the nine after it hold 10% to 90%, and one further on none
  cache: [0xf1c0, { icon: "flame" }],
  cold: [0xf1c0, { icon: "snowflake" }],
  five_hour: [0xf252, { word: "5h" }],
  seven_day: [0xf073, { word: "7d" }],
};

let family; // not yet looked for

export function nerdFont() {
  if (family === undefined) {
    const installed = new Set(fonts());
    family = FAMILIES.find((name) => installed.has(name)) ?? null;
  }
  return family;
}

export const monoFont = () => nerdFont() ?? codeFont();

// `step` picks a later glyph of a family, such as a fuller pie. A Nerd Font's glyphs are drawn
// wider than the one cell they take, so each gets a box that leaves them room.
export function glyph(name, color, size = 11.5, step = 0) {
  const [code, instead] = GLYPHS[name];
  const font = nerdFont();
  if (font) return div().flex_none().w(Math.round(size * 1.25)).font_family(font).text_size(size).text_color(color).child(String.fromCodePoint(code + step));
  if (instead.icon) return icon(instead.icon, color, size);
  return div().flex_none().text_color(color).child(instead.word ?? "");
}

const percent = (share, color) => div().flex_none().text_color(color).child(`${Math.round(100 * share)}%`);

// How much is used, as a pie that fills up; the number where the font is missing.
export function pie(share, color) {
  if (!nerdFont()) return percent(share, color);
  return glyph("pie", color, 12, Math.min(7, Math.max(0, Math.ceil(share * 8) - 1)));
}

// How much is left, as a battery that runs down.
export function battery(share, color) {
  if (!nerdFont()) return percent(share, color);
  const step = share >= 0.95 ? 0 : share < 0.05 ? 21 : Math.min(9, Math.max(1, Math.round(share * 10)));
  return glyph("battery", color, 12, step);
}

// A glyph with its number. The words are in the tooltip.
export function fact(key, name, text, tooltip, color, glyphColor = color) {
  return h_flex().id(key).flex_none().gap(4).items_center().tooltip(tooltip).child(glyph(name, glyphColor)).child(div().text_color(color).child(text));
}
