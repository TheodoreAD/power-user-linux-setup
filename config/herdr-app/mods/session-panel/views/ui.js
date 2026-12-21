// What the panel's views share: icons, numbers, colours and the one data service.

import { h_flex } from "gpui-base";
import { div, svg } from "gpui-kit";
import { settings } from "herdr";
import { createPanelService } from "../flows/service.js";
import { createHost } from "../host.js";

export const codeFont = () => settings().font_family ?? "JetBrains Mono";

// What a caught value says: an Error's message, or whatever else was thrown, as text.
/** @param {unknown} e */
export const errorText = (e) => String(/** @type {{ message?: unknown } | null | undefined} */ (e)?.message ?? e);

// What the panel reads, as one object: the transcripts, git and plan-conveyor's listing, read in this
// mod's own JavaScript (flows/service.js) over the machine through host.js. Made at the first use, never
// at load, so that `herdr-app check` touches nothing. The call window is another instance of the mod
// and has a service of its own; the two share only the cache files they write.
/** @type {ReturnType<typeof createPanelService> | null} */
let service = null;

export function panel() {
  service ??= createPanelService(createHost());
  return service;
}

// What the service said as the view's data, or the reason it gave nothing. The caller says what the data
// is, as only it knows which question it asked: nothing here knows its shape.
/**
 * @template T
 * @param {unknown} result
 * @returns {import("./types.js").Answer<T>}
 */
export function answer(result) {
  const said = /** @type {{ error?: unknown } | null} */ (result);
  if (said?.error) return { message: String(said.error) };
  return { data: /** @type {T} */ (result) };
}

/**
 * @param {string} name
 * @param {import("herdr").HexColour} color
 * @param {number} [size]
 */
export function icon(name, color, size = 13) {
  return svg(`mods/session-panel/icons/${name}.svg`).size(size).flex_none().text_color(color);
}

/**
 * An icon with its number. The words are in the tooltip.
 * @param {string} key
 * @param {string} name
 * @param {import("gpui-kit").Element | string} text
 * @param {string} tooltip
 * @param {import("herdr").HexColour} color
 * @param {import("herdr").HexColour} [iconColor]
 */
export function stat(key, name, text, tooltip, color, iconColor = color) {
  return h_flex()
    .id(key)
    .flex_none()
    .gap(3)
    .items_center()
    .tooltip(tooltip)
    .child(icon(name, iconColor, 12))
    .child(div().text_color(color).child(text));
}

/**
 * @param {string} key
 * @param {string} name
 * @param {string} tooltip
 * @param {import("./types.js").Theme} t
 * @param {(cx: import("gpui-kit").Context) => void} onClick
 */
export function iconButton(key, name, tooltip, t, onClick) {
  return h_flex()
    .id(key)
    .flex_none()
    .size(20)
    .rounded(5)
    .items_center()
    .justify_center()
    .cursor_pointer()
    .tooltip(tooltip)
    .hover((s) => s.bg(t.hover))
    .on_click((_e, cx) => {
      cx.stop_propagation();
      onClick(cx);
    })
    .child(icon(name, t.muted, 12));
}

// `color` at an opacity given as two hex digits, or nothing when it isn't written as hex.
/**
 * @param {string | null | undefined} color
 * @param {string} alpha
 * @returns {import("herdr").HexColour | null}
 */
export const tint = (color, alpha) =>
  // The test says it is `#rrggbb`, which the checker can't follow into the `slice`.
  /^#[0-9a-f]{6}([0-9a-f]{2})?$/i.test(color ?? "")
    ? /** @type {import("herdr").HexColour} */ (color.slice(0, 7) + alpha)
    : null;

// Each kind of tool call: its icon and its colour.
/** @type {Record<import("./types.js").Kind, string>} The name of each kind's icon file. */
export const KIND_ICON = {
  shell: "terminal",
  edit: "edit",
  read: "read",
  search: "search",
  web: "web",
  agent: "agent",
  ask: "ask",
  other: "other",
};
/**
 * @param {import("./types.js").Theme} t
 * @param {string} kind A call's kind, or a section's first.
 */
export function kindColor(t, kind) {
  return (
    /** @type {Record<string, import("herdr").HexColour>} */ ({
      shell: t.ansi3,
      edit: t.ansi2,
      read: t.ansi4,
      search: t.ansi4,
      web: t.ansi6,
      agent: t.ansi5,
      ask: t.ansi6,
    })[kind] ?? t.dim
  );
}

/** @param {number | null | undefined} seconds */
export function duration(seconds) {
  if (seconds == null) return "";
  const s = Math.round(seconds);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m${String(s % 60).padStart(2, "0")}s`;
  if (s < 86400) return `${Math.floor(s / 3600)}h${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}m`;
  return `${Math.floor(s / 86400)}d${Math.floor((s % 86400) / 3600)}h`;
}

// The one colour of the status lines' numbers.
/** @param {import("./types.js").Theme} t */
export const valueColor = (t) => tint(t.foreground, "cc") ?? t.foreground;

// A number as the status lines draw it: its units and signs fainter than its digits, which also sets
// apart the parts of `1h09m` without a space.
/**
 * @param {string} text
 * @param {import("herdr").HexColour} color
 * @param {import("herdr").HexColour} [dollar]
 */
export function figure(text, color, dollar) {
  const faint = tint(color, "77") ?? color;
  const parts = text.match(/[\d.]+|\$|[^\d.$]+/g) ?? [];
  /** @param {string} part */
  const shade = (part) => (/\d/.test(part) ? color : part === "$" ? (dollar ?? faint) : faint);
  return h_flex()
    .flex_none()
    .children(parts.map((part) => div().text_color(shade(part)).child(part)));
}

// An amount of money, its dollar sign in green.
/**
 * @param {import("./types.js").Theme} t
 * @param {number} usd
 */
export const price = (t, usd) => figure(money(usd), valueColor(t), t.ansi2);

// The one colour of the glyphs that stand for time: muted, but not lost on the ground.
/** @param {import("./types.js").Theme} t */
export const timeColor = (t) => tint(t.ansi4, "d9") ?? t.ansi4;

// A token count for the status lines, where a decimal is more than anyone reads: 940, 1k, 45k, 2M.
/** @param {number} n */
export function whole(n) {
  if (n < 1000) return String(n);
  if (n < 999_500) return `${Math.round(n / 1000)}k`;
  return `${Math.round(n / 1e6)}M`;
}

/** @param {number | null | undefined} epoch Seconds. */
export function clock(epoch) {
  return epoch == null ? "" : new Date(epoch * 1000).toTimeString().slice(0, 5);
}

/** @param {number} n */
const two = (n) => String(n).padStart(2, "0");
/** @param {Date} d */
const monthDay = (d) => `${two(d.getMonth() + 1)}/${two(d.getDate())}`;
/** @param {Date} d */
const hourMinute = (d) => `${two(d.getHours())}:${two(d.getMinutes())}`;

// When something happened, as short as still says it: the time today, else the date before it, with
// the year when that isn't this one.
/**
 * @param {number} epoch Seconds.
 * @param {number} [now] Milliseconds.
 */
export function dated(epoch, now = Date.now()) {
  const d = new Date(epoch * 1000);
  const today = new Date(now);
  if (d.toDateString() === today.toDateString()) return hourMinute(d);
  const year = d.getFullYear() === today.getFullYear() ? "" : `${d.getFullYear()}/`;
  return `${year}${monthDay(d)} ${hourMinute(d)}`;
}

/** @param {number} epoch Seconds. */
export function exactly(epoch) {
  const d = new Date(epoch * 1000);
  return `${d.toDateString().slice(0, 3)} ${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${hourMinute(d)}:${two(d.getSeconds())}`;
}

// 940, 1.2k, 45k, 2.31M
/** @param {number} n */
export function compact(n) {
  if (n < 1000) return String(n);
  if (n < 999_500) return `${(n / 1000).toFixed(n < 9950 ? 1 : 0)}k`;
  return `${(n / 1e6).toFixed(n < 9_995_000 ? 2 : 1)}M`;
}

// A cost at list prices: cents while they matter, whole dollars after.
/** @param {number} usd */
export const money = (usd) => (usd < 0.01 ? "<$0.01" : usd < 10 ? `$${usd.toFixed(2)}` : `$${Math.round(usd)}`);

// Everything the model read, cached or not.
/** @param {import("./types.js").Tokens} tokens */
export const input = (tokens) => tokens.in + tokens.write + tokens.read;
/** @param {import("./types.js").Tokens} tokens */
export const total = (tokens) => input(tokens) + tokens.out;

/** @param {unknown} text */
export function hash(text) {
  let n = 2166136261;
  for (const c of String(text)) n = Math.imul(n ^ c.charCodeAt(0), 16777619);
  return n >>> 0;
}
