// The header's two rows: what the session did and where it stands, then what it runs on and what is
// running out. It holds what the status line holds. The service's `facts` says what is known; the rest
// simply isn't there.
//
// Everything stands in a pill with what it belongs to. Numbers have one colour and their units a
// fainter one, so colour is left to mean something: in a glyph, the model's name and git.

import { h_flex, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { AFTER_GLYPH, battery, fact, glyph, monoFont, pie } from "./glyphs.js";
import { duration, figure, input, kindColor, price, timeColor, tint, total, valueColor, whole } from "./ui.js";

/** @typedef {import("herdr").HexColour} Colour */
/** @typedef {import("./types.js").Theme} Theme */
/** @typedef {import("gpui-kit").Element} Element */
/** @typedef {import("./types.js").Facts} Facts */

// Heavier models in warmer colours.
/**
 * @param {Theme} t
 * @param {string} model
 */
const modelColor = (t, model) =>
  /** @type {Record<string, Colour>} */ ({
    haiku: t.dim,
    sonnet: t.ansi2,
    opus: t.ansi3,
    fable: t.ansi1,
    mythos: t.ansi1,
  })[model.split("-")[0]] ?? t.muted;
// How much of something is used up.
/**
 * @param {Theme} t
 * @param {number} used Percent.
 */
const heat = (t, used) => (used >= 80 ? t.ansi1 : used >= 50 ? t.ansi3 : t.ansi2);
// A context costs more as it grows, whatever share of the window it is.
/**
 * @param {Theme} t
 * @param {number} tokens
 */
const contextColor = (t, tokens) =>
  tokens >= 300_000 ? t.ansi1 : tokens >= 150_000 ? t.ansi3 : tokens >= 75_000 ? t.ansi2 : t.muted;
/** @param {number} epoch Seconds. */
const left = (epoch) => duration(Math.max(0, epoch - Date.now() / 1000)).replace(/(?<=[a-z])\d\ds$/, "");

/** @param {string} key */
const line = (key) => h_flex().id(key).flex_wrap().items_center().gap_x(6).gap_y(4);
/**
 * @param {string} key
 * @param {string} tooltip
 */
const group = (key, tooltip) => h_flex().id(key).flex_none().gap(AFTER_GLYPH).items_center().tooltip(tooltip);
// Things that belong together, on a ground of their own. Each says what it is itself.
/**
 * @param {Theme} t
 * @param {string} key
 */
const pill = (t, key) => h_flex().id(key).flex_none().gap(8).items_center().px(7).py(1).rounded(5).bg(t.raised);
/**
 * @param {Element} mark
 * @param {Colour} color
 * @param {string} text
 */
const pair = (mark, color, text) =>
  h_flex().flex_none().gap(AFTER_GLYPH).items_center().child(mark).child(div().text_color(color).child(text));

/**
 * @param {Element} row
 * @param {Theme} t
 * @param {Facts} f
 */
function spent(row, t, f) {
  if (!f.seconds && !(f.usd > 0)) return;
  const box = pill(t, "p-spent");
  const value = valueColor(t);
  if (f.seconds)
    box.child(
      fact(
        "st-time",
        "time",
        figure(duration(f.seconds), value),
        "Wall clock: from the first prompt to the latest work",
        value,
        timeColor(t),
      ),
    );
  if (f.api_seconds)
    box.child(
      fact(
        "st-agent-time",
        "agent_time",
        figure(duration(f.api_seconds), value),
        "Agent time: the part spent waiting on the model",
        value,
        timeColor(t),
      ),
    );
  if (f.usd > 0) {
    const tip = f.usd_estimated
      ? "Cost: the session at the API's list prices, worked out from the transcript"
      : "Cost: the session's, as Claude Code reckons it";
    box.child(group("st-cost", tip).child(price(t, f.usd)));
  }
  row.child(box);
}

/**
 * @param {Element} row
 * @param {Theme} t
 * @param {import("./types.js").SessionData} d
 */
function done(row, t, d) {
  const box = pill(t, "p-done");
  const value = valueColor(t);
  /**
   * @param {string} key
   * @param {string} name
   * @param {number} n
   * @param {string} tooltip
   * @param {Colour} color
   */
  const some = (key, name, n, tooltip, color) => {
    if (n > 0) box.child(fact(key, name, String(n), tooltip, value, color));
  };
  some("s-prompts", "prompt", d.prompts, "Prompts", t.dim);
  some("s-agents", "agent", d.totals.subagents, "Subagents", kindColor(t, "agent"));
  some("s-commands", "terminal", d.totals.commands, "Commands run in a terminal", kindColor(t, "shell"));
  some("s-files", "edit", d.totals.files, "Files changed", kindColor(t, "edit"));
  some("s-calls", "tool", d.totals.calls, "Tool calls, not counting the subagents' own", kindColor(t, "other"));
  row.child(box);
}

/**
 * @param {Element} row
 * @param {Theme} t
 * @param {Facts} f
 */
function git(row, t, f) {
  if (!f.branch) return;
  const color = f.dirty ? t.ansi3 : t.ansi2;
  const tip = `Branch${f.ahead ? `, ${f.ahead} to push` : ""}${f.behind ? `, ${f.behind} to pull` : ""}${f.dirty ? `, ${f.dirty} files changed` : ", clean"}`;
  row.child(
    pill(t, "st-git")
      .tooltip(tip)
      .child(pair(glyph("branch", color), color, f.branch))
      .when(f.ahead > 0, (el) => el.child(div().text_color(color).child(`↑${f.ahead}`)))
      .when(f.behind > 0, (el) => el.child(div().text_color(color).child(`↓${f.behind}`)))
      .when(f.dirty > 0, (el) => el.child(div().text_color(color).child(`●${f.dirty}`)))
      .when(f.added > 0, (el) => el.child(div().text_color(t.ansi2).child(`+${f.added}`)))
      .when(f.removed > 0, (el) => el.child(div().text_color(t.ansi1).child(`−${f.removed}`))),
  );
}

/**
 * @param {Element} row
 * @param {Theme} t
 * @param {Facts} f
 */
function toolchains(row, t, f) {
  const known = /** @type {[name: "python" | "node" | "rust" | "go", color: Colour, what: string][]} */ ([
    ["python", t.ansi3, "The project's Python"],
    ["node", t.ansi2, "Node"],
    ["rust", t.ansi1, "Rust"],
    ["go", t.ansi6, "Go"],
  ]).filter(([name]) => f[name]);
  if (!known.length) return;
  const box = pill(t, "p-toolchains");
  for (const [name, color, what] of known) box.child(fact(`st-${name}`, name, f[name], what, valueColor(t), color));
  row.child(box);
}

/**
 * @param {Element} row
 * @param {Theme} t
 * @param {Facts} f
 */
function model(row, t, f) {
  if (!f.model) return;
  const color = modelColor(t, f.model);
  const box = pill(t, "st-model")
    .tooltip(`Model${f.effort ? " and effort" : ""}${f.fast ? ", fast mode" : ""}`)
    .child(div().font_semibold().text_color(color).child(f.model));
  if (f.effort) box.child(pair(glyph("effort", t.ansi3, 10.5), valueColor(t), f.effort));
  if (f.fast) box.child(glyph("fast", t.ansi3, 10.5));
  row.child(box);
}

// What is running out, a pill each: the context filling, the cache cooling, the limits draining.
/**
 * @param {Element} row
 * @param {Theme} t
 * @param {Facts} f
 */
function running(row, t, f) {
  const value = valueColor(t);
  if (f.context) {
    const color = contextColor(t, f.context);
    const used = f.context_used;
    const share = used == null ? "" : `, ${Math.round(used)}% of the window`;
    row.child(
      pill(t, "st-context")
        .gap(AFTER_GLYPH)
        .tooltip(`Context: the tokens the last call held${share}`)
        .child(glyph("context", color, 12))
        .child(figure(whole(f.context), value))
        .when(used != null, (el) => el.child(pie(used / 100, color))),
    );
  }
  if (f.cache_expires) {
    const warm = f.cache_expires > Date.now() / 1000;
    row.child(
      pill(t, "st-cache")
        .gap(AFTER_GLYPH)
        .tooltip("Prompt cache: how long it lasts without another call")
        .child(glyph(warm ? "cache" : "cold", warm ? t.ansi3 : t.ansi6))
        .child(warm ? figure(left(f.cache_expires), value) : div().text_color(value).child("cold")),
    );
  }
  const limits = /** @type {["five_hour" | "seven_day", string][]} */ ([
    ["five_hour", "5 hour"],
    ["seven_day", "weekly"],
  ]).filter(([name]) => f.limits?.[name]);
  if (!limits.length) return;
  const box = pill(t, "p-limits");
  for (const [name, what] of limits) {
    const window = f.limits[name];
    const rest = 100 - window.used;
    box.child(
      group(`st-${name}`, `${rest}% of the ${what} limit is left; it resets in ${left(window.resets)}`)
        .child(glyph(name, timeColor(t)))
        .child(battery(rest / 100, heat(t, window.used)))
        .child(figure(left(window.resets), value)),
    );
  }
  row.child(box);
}

// What the model has read, and what it has written. Each kind of input has a colour of its own.
/**
 * @param {Element} row
 * @param {Theme} t
 * @param {import("./types.js").Tokens} k
 */
function tokens(row, t, k) {
  if (!total(k)) return;
  const value = valueColor(t);
  /**
   * @param {string} key
   * @param {Colour} color
   * @param {number} n
   * @param {string} word
   * @param {string} tooltip
   */
  const kind = (key, color, n, word, tooltip) =>
    group(key, tooltip)
      .child(div().w(6).h(6).rounded(3).bg(color))
      .child(figure(whole(n), value))
      .child(div().text_color(t.dim).child(word));
  row
    .child(
      pill(t, "s-input")
        .flex_shrink(1)
        .min_w(0)
        .flex_wrap()
        .child(fact("s-in", "up", figure(whole(input(k)), value), "Tokens read, cached or not", value, t.dim))
        .child(
          kind(
            "s-cached",
            tint(t.ansi4, "70") ?? t.dim,
            k.read,
            "cached",
            "Read back from the prompt cache, the cheap way",
          ),
        )
        .child(kind("s-stored", t.ansi5, k.write, "stored", "Read and saved to the prompt cache, for later calls"))
        .child(kind("s-new", t.ansi3, k.in, "new", "Read at full price and not cached")),
    )
    .child(
      pill(t, "s-output").child(
        fact("s-out", "down", figure(whole(k.out), value), "Tokens written by the model", value, t.ansi2),
      ),
    );
}

/**
 * @param {Theme} t
 * @param {import("./types.js").SessionData} d
 */
export function headerRows(t, d) {
  const f = d.facts ?? {};
  const work = line("st-work");
  spent(work, t, f);
  done(work, t, d);
  git(work, t, f);
  toolchains(work, t, f);
  const spend = line("st-spend");
  model(spend, t, f);
  running(spend, t, f);
  tokens(spend, t, d.tokens);
  return v_flex()
    .id("session-status")
    .flex_none()
    .gap(5)
    .px(12)
    .pb(7)
    .border_b(1)
    .border_color(t.border)
    .font_family(monoFont())
    .text_size(10.5)
    .child(work)
    .child(spend);
}
