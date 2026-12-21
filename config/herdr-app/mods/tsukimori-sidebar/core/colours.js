// The colour each space is drawn in, shared with Herdr's own space menus through shared state
// (`space.colors`): one strong hue per space, dealt out evenly, kept while the space lives. The sidebar
// draws a space's name on a faint wash of its colour.

import { isRecord } from "./json.js";

const PALETTE = ["ansi6", "ansi3", "ansi4", "ansi5", "ansi2", "ansi1"];

/** What a stored colour name looks like: one strong colour per hue, light and dark alike. */
export const AVATAR_COLOURS = Object.freeze({
  ansi6: "#22a99a",
  ansi3: "#e3814f",
  ansi4: "#5b8def",
  ansi5: "#8b7cf6",
  ansi2: "#3fae6a",
  ansi1: "#d9649a",
});

/**
 * @param {unknown} value shared `space.colors`
 * @returns {Record<string, string>} the entries that are names or hex colours
 */
export function readColours(value) {
  /** @type {Record<string, string>} */
  const found = {};
  if (!isRecord(value)) return found;
  for (const [id, colour] of Object.entries(value)) if (typeof colour === "string" && colour !== "") found[id] = colour;
  return found;
}

/**
 * Gives every space a colour, the one least used so far, and forgets the colours of spaces that closed.
 * The default space "~" is left without one.
 * @param {Readonly<Record<string, string>>} colours
 * @param {readonly { id: string, name: string }[]} spaces
 * @returns {{ colours: Record<string, string>, changed: boolean }}
 */
export function dealColours(colours, spaces) {
  const ids = new Set(spaces.map((space) => space.id));
  /** @type {Record<string, string>} */
  const kept = {};
  for (const [id, colour] of Object.entries(colours)) if (ids.has(id)) kept[id] = colour;
  let changed = Object.keys(kept).length !== Object.keys(colours).length;
  for (const space of spaces) {
    if (kept[space.id] !== undefined || space.name === "~") continue;
    const uses = (/** @type {string} */ colour) => Object.values(kept).filter((value) => value === colour).length;
    kept[space.id] = PALETTE.reduce(
      (best, colour) => (uses(colour) < uses(best) ? colour : best),
      PALETTE[0] ?? "ansi6",
    );
    changed = true;
  }
  return { colours: kept, changed };
}

/**
 * @param {string | undefined} name a stored colour: a theme name such as "ansi3", or `#rrggbb`
 * @param {Readonly<Record<string, string>>} theme
 * @returns {string | undefined} the colour to fill with
 */
export function fillOf(name, theme) {
  const colour = name ?? "ansi6";
  if (colour.startsWith("#")) return colour;
  return /** @type {Record<string, string>} */ (AVATAR_COLOURS)[colour] ?? theme[colour];
}

/**
 * @param {string | undefined} fill
 * @returns {`#${string}` | null} the fill at 19% (hex 30), or null when it is not an `#rrggbb` colour
 */
export function washOf(fill) {
  return /^#[0-9a-f]{6}/iu.test(fill ?? "") ? `#${(fill ?? "").slice(1, 7)}30` : null;
}
