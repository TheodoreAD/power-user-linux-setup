// The header's two rows: what the session did and where it stands, then what it runs on and what is
// running out. It holds what the status line holds. The helper's `facts` says what is known; the rest
// simply isn't there.
import { div } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { AFTER_GLYPH, battery, fact, glyph, monoFont, pie } from "./glyphs.js";
import { compact, duration, input, kindColor, money, timed, tint, total } from "./ui.js";

// Heavier models in warmer colours.
const modelColor = (t, model) => ({ haiku: t.dim, sonnet: t.ansi2, opus: t.ansi3, fable: t.ansi1, mythos: t.ansi1 })[model.split("-")[0]] ?? t.muted;
// How much of something is used up.
const heat = (t, used) => (used >= 80 ? t.ansi1 : used >= 50 ? t.ansi3 : t.ansi2);
// A context costs more as it grows, whatever share of the window it is.
const contextColor = (t, tokens) => (tokens >= 300_000 ? t.ansi1 : tokens >= 150_000 ? t.ansi3 : tokens >= 75_000 ? t.ansi2 : t.muted);
const left = (epoch) => duration(Math.max(0, epoch - Date.now() / 1000)).replace(/(?<=[a-z])\d\ds$/, "");

const line = (key) => h_flex().id(key).flex_wrap().items_center().gap_x(13).gap_y(4);
const group = (key, tooltip) => h_flex().id(key).flex_none().gap(AFTER_GLYPH).items_center().tooltip(tooltip);
// Things that belong together, on a ground of their own.
const pill = (t, key, tooltip, color) =>
  group(key, tooltip)
    .px(7)
    .py(1)
    .gap(7)
    .rounded(5)
    .bg(tint(color, "1c") ?? t.raised);
const pair = (mark, color, text) => h_flex().flex_none().gap(AFTER_GLYPH).items_center().child(mark).child(div().text_color(color).child(text));

function counts(row, t, d, f) {
  if (f.seconds) {
    const tip = f.api_seconds ? "Time: the session, and the part of it spent waiting on the model" : "Time: from the first prompt to the latest work";
    const times = h_flex().gap(5).items_center().child(timed(duration(f.seconds), t.muted));
    if (f.api_seconds) times.child(div().text_color(t.dim).child("/")).child(timed(duration(f.api_seconds), t.muted));
    row.child(fact("st-time", "time", times, tip, t.muted, t.dim));
  }
  if (f.usd > 0) {
    const tip = f.usd_estimated ? "Cost: the session at the API's list prices, worked out from the transcript" : "Cost: the session's, as Claude Code reckons it";
    row.child(group("st-cost", tip).child(div().text_color(t.ansi2).child(money(f.usd))));
  }
  row.child(fact("s-prompts", "prompt", String(d.prompts), "Prompts", t.muted, t.dim));
  const some = (key, name, n, tooltip, kind) => {
    if (n > 0) row.child(fact(key, name, String(n), tooltip, t.muted, kindColor(t, kind)));
  };
  some("s-agents", "agent", d.totals.subagents, "Subagents", "agent");
  some("s-commands", "terminal", d.totals.commands, "Commands run in a terminal", "shell");
  some("s-files", "edit", d.totals.files, "Files changed", "edit");
  some("s-calls", "tool", d.totals.calls, "Tool calls, not counting the subagents' own", "other");
}

function place(row, t, f) {
  if (f.branch) {
    const color = f.dirty ? t.ansi3 : t.ansi2;
    const tip = `Branch${f.ahead ? `, ${f.ahead} to push` : ""}${f.behind ? `, ${f.behind} to pull` : ""}${f.dirty ? `, ${f.dirty} files changed` : ", clean"}`;
    row.child(
      pill(t, "st-git", tip, color)
        .child(pair(glyph("branch", color), color, f.branch))
        .when(f.ahead > 0, (el) => el.child(div().text_color(color).child(`↑${f.ahead}`)))
        .when(f.behind > 0, (el) => el.child(div().text_color(color).child(`↓${f.behind}`)))
        .when(f.dirty > 0, (el) => el.child(div().text_color(color).child(`●${f.dirty}`)))
        .when(f.added > 0, (el) => el.child(div().text_color(t.ansi2).child(`+${f.added}`)))
        .when(f.removed > 0, (el) => el.child(div().text_color(t.ansi1).child(`−${f.removed}`))),
    );
  }
  const toolchains = [
    ["python", t.ansi3, "The project's Python"],
    ["node", t.ansi2, "Node"],
    ["rust", t.ansi1, "Rust"],
    ["go", t.ansi6, "Go"],
  ];
  for (const [name, color, what] of toolchains) {
    if (f[name]) row.child(fact(`st-${name}`, name, f[name], what, t.muted, color));
  }
}

function model(row, t, f) {
  if (!f.model) return;
  const color = modelColor(t, f.model);
  const chip = pill(t, "st-model", `Model${f.effort ? " and effort" : ""}${f.fast ? ", fast mode" : ""}`, color).child(div().font_semibold().text_color(color).child(f.model));
  if (f.effort) chip.child(pair(glyph("effort", t.ansi3, 10.5), t.muted, f.effort));
  if (f.fast) chip.child(glyph("fast", t.ansi3, 10.5));
  row.child(chip);
}

// What is running out: the context filling, the cache cooling, the limits draining.
function running(row, t, f) {
  if (f.context) {
    const color = contextColor(t, f.context);
    const used = f.context_used;
    const share = used == null ? "" : `, ${Math.round(used)}% of the window`;
    row.child(
      group("st-context", `Context: the tokens the last call held${share}`)
        .child(glyph("context", color, 12))
        .child(div().text_color(t.foreground).child(compact(f.context)))
        .when(used != null, (el) => el.child(pie(used / 100, color))),
    );
  }
  if (f.cache_expires) {
    const warm = f.cache_expires > Date.now() / 1000;
    row.child(
      group("st-cache", "Prompt cache: how long it lasts without another call")
        .child(glyph(warm ? "cache" : "cold", warm ? t.ansi3 : t.ansi6))
        .child(warm ? timed(left(f.cache_expires), t.foreground) : div().text_color(t.foreground).child("cold")),
    );
  }
  for (const [name, what] of [["five_hour", "5 hour"], ["seven_day", "weekly"]]) {
    const window = f.limits?.[name];
    if (!window) continue;
    const rest = 100 - window.used;
    row.child(
      group(`st-${name}`, `${rest}% of the ${what} limit is left; it resets in ${left(window.resets)}`)
        .child(glyph(name, t.dim))
        .child(battery(rest / 100, heat(t, window.used)))
        .child(timed(left(window.resets), t.foreground)),
    );
  }
}

// What the model has read, and what it has written. Each kind of input has a colour of its own.
function tokens(row, t, k) {
  if (!total(k)) return;
  const kind = (key, color, n, word, tooltip) =>
    group(key, tooltip).child(div().w(6).h(6).rounded(3).bg(color)).child(div().text_color(t.muted).child(compact(n))).child(div().text_color(t.dim).child(word));
  row
    .child(
      pill(t, "s-input", "Tokens read by the model", null)
        .flex_shrink(1)
        .min_w(0)
        .flex_wrap()
        .gap(8)
        .child(fact("s-in", "up", compact(input(k)), "Tokens read, cached or not", t.foreground, t.dim))
        .child(kind("s-cached", tint(t.ansi4, "70") ?? t.dim, k.read, "cached", "Read back from the prompt cache, the cheap way"))
        .child(kind("s-stored", t.ansi5, k.write, "stored", "Read and saved to the prompt cache, for later calls"))
        .child(kind("s-new", t.ansi3, k.in, "new", "Read at full price and not cached")),
    )
    .child(pill(t, "s-output", "Tokens written by the model", null).child(fact("s-out", "down", compact(k.out), "Tokens written by the model", t.foreground, t.ansi2)));
}

export function headerRows(t, d) {
  const f = d.facts ?? {};
  const work = line("st-work");
  counts(work, t, d, f);
  place(work, t, f);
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
