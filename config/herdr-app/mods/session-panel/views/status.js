// What the status line shows, drawn for the panel as one wrapping row: chips for what the session
// runs on and stands in, then small meters for what is running out. The helper's `facts` says what is
// known; the rest simply isn't there.
import { div } from "gpui-kit";
import { h_flex } from "gpui-base";
import { codeFont, compact, duration, icon, money, tint } from "./ui.js";

const METER = 28; // px of a meter's bar

// Heavier models in warmer colours.
const modelColor = (t, model) => ({ haiku: t.dim, sonnet: t.ansi2, opus: t.ansi3, fable: t.ansi1, mythos: t.ansi1 })[model.split("-")[0]] ?? t.muted;
// How much of something is used up.
const heat = (t, used) => (used >= 80 ? t.ansi1 : used >= 50 ? t.ansi3 : t.ansi2);
// A context costs more as it grows, whatever share of the window it is.
const contextColor = (t, tokens) => (tokens >= 300_000 ? t.ansi1 : tokens >= 150_000 ? t.ansi3 : tokens >= 75_000 ? t.ansi2 : t.muted);
const left = (epoch) => duration(Math.max(0, epoch - Date.now() / 1000)).replace(/ \d\ds$/, "");

const chip = (t, key, tooltip, color) =>
  h_flex().id(key).flex_none().gap(4).items_center().px(6).py(1).rounded(5).bg(tint(color, "1c") ?? t.raised).text_color(color).tooltip(tooltip);

// A quantity after its glyph or short name, then a bar when it has a share to draw. What a glyph
// stands for is in the tooltip.
function meter(t, key, mark, text, share, color, tooltip) {
  return h_flex()
    .id(key)
    .flex_none()
    .gap(4)
    .items_center()
    .py(1)
    .tooltip(tooltip)
    .child(mark)
    .child(div().text_color(t.foreground).child(text))
    .when(share != null, (el) =>
      el.child(
        div()
          .h(4)
          .w(METER)
          .rounded(2)
          .bg(t.border)
          .child(div().h(4).rounded(2).bg(color).w(Math.max(2, Math.round(METER * Math.min(1, share))))),
      ),
    );
}

// What the session runs on, shown in the header beside its tokens.
export function modelChip(t, f) {
  const color = modelColor(t, f.model);
  return chip(t, "st-model", `Model${f.effort ? ` and effort` : ""}${f.fast ? ", fast mode" : ""}`, color)
    .child(div().font_semibold().child(f.model))
    .when(!!f.effort, (el) => el.child(div().text_color(t.muted).child(f.effort)))
    .when(f.fast, (el) => el.child(div().text_color(t.ansi3).child("fast")));
}

function standing(row, t, f) {
  if (f.branch) {
    const color = f.dirty ? t.ansi3 : t.ansi2;
    row.child(
      chip(t, "st-git", `Branch${f.ahead ? `, ${f.ahead} to push` : ""}${f.behind ? `, ${f.behind} to pull` : ""}${f.dirty ? `, ${f.dirty} files changed` : ", clean"}`, color)
        .child(icon("branch", color, 11))
        .child(div().child(f.branch))
        .when(f.ahead > 0, (el) => el.child(div().child(`↑${f.ahead}`)))
        .when(f.behind > 0, (el) => el.child(div().child(`↓${f.behind}`)))
        .when(f.dirty > 0, (el) => el.child(div().child(`●${f.dirty}`)))
        .when(f.added > 0, (el) => el.child(div().text_color(t.ansi2).child(`+${f.added}`)))
        .when(f.removed > 0, (el) => el.child(div().text_color(t.ansi1).child(`−${f.removed}`))),
    );
  }
  if (f.python) row.child(chip(t, "st-python", "The project's Python", t.ansi3).child(`py ${f.python}`));
  if (f.node) row.child(chip(t, "st-node", "Node", t.ansi2).child(`node ${f.node}`));
}

function running(row, t, f) {
  if (f.context) {
    const share = f.context_used == null ? null : f.context_used / 100;
    const text = f.context_used == null ? compact(f.context) : `${compact(f.context)} ${Math.round(f.context_used)}%`;
    row.child(meter(t, "st-context", icon("context", contextColor(t, f.context), 11), text, share, contextColor(t, f.context), "Context: the tokens the last call held"));
  }
  if (f.cache_expires) {
    const remaining = f.cache_expires - Date.now() / 1000;
    const warm = remaining > 0;
    const mark = icon(warm ? "flame" : "snowflake", warm ? t.ansi3 : t.ansi6, 11);
    row.child(meter(t, "st-cache", mark, warm ? left(f.cache_expires) : "cold", Math.max(0, remaining) / f.cache_seconds, t.ansi3, "Prompt cache: how long it lasts without another call"));
  }
  for (const [key, name, what] of [["five_hour", "5h", "5 hour"], ["seven_day", "7d", "weekly"]]) {
    const window = f.limits?.[key];
    if (!window) continue;
    const rest = 100 - window.used;
    row.child(meter(t, `st-${key}`, div().text_color(t.dim).child(name), `${rest}% left · ${left(window.resets)}`, rest / 100, heat(t, window.used), `What is left of the ${what} limit, and when it resets`));
  }
  if (f.usd > 0) {
    const tip = f.usd_estimated ? "Cost: the session at the API's list prices, worked out from the transcript" : "Cost: the session's, as Claude Code reckons it";
    row.child(meter(t, "st-cost", icon("coin", t.ansi2, 11), money(f.usd), null, null, tip));
  }
  if (f.seconds) {
    const api = f.api_seconds ? ` / ${duration(f.api_seconds)}` : "";
    row.child(meter(t, "st-time", icon("clock", t.dim, 11), `${duration(f.seconds)}${api}`, null, null, f.api_seconds ? "Time: the session, and the part of it spent waiting on the model" : "Time: from the first prompt to the latest work"));
  }
}

export function statusStrip(t, facts) {
  if (!facts) return div();
  const row = h_flex()
    .id("session-status")
    .flex_none()
    .flex_wrap()
    .items_center()
    .gap_x(10)
    .gap_y(5)
    .px(12)
    .py(7)
    .border_b(1)
    .border_color(t.border)
    .font_family(codeFont())
    .text_size(10.5);
  standing(row, t, facts);
  running(row, t, facts);
  return row;
}
