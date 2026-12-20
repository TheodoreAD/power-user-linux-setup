// What the status line shows, drawn for the panel: a row of what the session runs on and stands in,
// then small meters for what is running out. The helper's `facts` says what is known; the rest of
// each row simply isn't there.
import { div } from "gpui-kit";
import { h_flex, v_flex } from "gpui-base";
import { codeFont, compact, duration, icon, money, tint } from "./ui.js";

const METER = 44; // px of a meter's bar

// Heavier models in warmer colours.
const modelColor = (t, model) => ({ haiku: t.dim, sonnet: t.ansi2, opus: t.ansi3, fable: t.ansi1, mythos: t.ansi1 })[model.split("-")[0]] ?? t.muted;
// How much of something is used up.
const heat = (t, used) => (used >= 80 ? t.ansi1 : used >= 50 ? t.ansi3 : t.ansi2);
// A context costs more as it grows, whatever share of the window it is.
const contextColor = (t, tokens) => (tokens >= 300_000 ? t.ansi1 : tokens >= 150_000 ? t.ansi3 : tokens >= 75_000 ? t.ansi2 : t.muted);
const left = (epoch) => duration(Math.max(0, epoch - Date.now() / 1000)).replace(/ \d\ds$/, "");

const chip = (t, key, tooltip, color) =>
  h_flex().id(key).flex_none().gap(4).items_center().px(6).py(1).rounded(5).bg(tint(color, "1c") ?? t.raised).text_color(color).tooltip(tooltip);

// A named quantity with a bar under its value, when it has a share to draw.
function meter(t, key, name, text, share, color, tooltip) {
  const column = v_flex()
    .id(key)
    .flex_none()
    .gap(2)
    .tooltip(tooltip)
    .child(
      h_flex()
        .gap(4)
        .child(div().text_color(t.dim).child(name))
        .child(div().text_color(t.foreground).child(text)),
    );
  if (share == null) return column.child(div().h(3));
  return column.child(
    div()
      .h(3)
      .w(METER)
      .rounded(2)
      .bg(t.border)
      .child(div().h(3).rounded(2).bg(color).w(Math.max(2, Math.round(METER * Math.min(1, share))))),
  );
}

function standing(t, f) {
  const row = h_flex().flex_wrap().gap(6).items_center();
  if (f.model) {
    const color = modelColor(t, f.model);
    row.child(
      chip(t, "st-model", `Model${f.effort ? ` and effort` : ""}${f.fast ? ", fast mode" : ""}`, color)
        .child(div().font_semibold().child(f.model))
        .when(!!f.effort, (el) => el.child(div().text_color(t.muted).child(f.effort)))
        .when(f.fast, (el) => el.child(div().text_color(t.ansi3).child("fast"))),
    );
  }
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
  return row;
}

function running(t, f) {
  const row = h_flex().flex_wrap().gap_x(14).gap_y(4).items_end();
  if (f.context) {
    const share = f.context_used == null ? null : f.context_used / 100;
    const text = f.context_used == null ? compact(f.context) : `${compact(f.context)} ${Math.round(f.context_used)}%`;
    row.child(meter(t, "st-context", "context", text, share, contextColor(t, f.context), "Tokens the last call held"));
  }
  if (f.cache_expires) {
    const remaining = f.cache_expires - Date.now() / 1000;
    row.child(meter(t, "st-cache", "cache", remaining > 0 ? left(f.cache_expires) : "cold", Math.max(0, remaining) / f.cache_seconds, t.ansi6, "How long the prompt cache lasts without another call"));
  }
  for (const [key, name, what] of [["five_hour", "5h", "5 hour"], ["seven_day", "7d", "weekly"]]) {
    const window = f.limits?.[key];
    if (!window) continue;
    const rest = 100 - window.used;
    row.child(meter(t, `st-${key}`, name, `${rest}% left · ${left(window.resets)}`, rest / 100, heat(t, window.used), `What is left of the ${what} limit, and when it resets`));
  }
  if (f.usd > 0) {
    const tip = f.usd_estimated ? "The session at the API's list prices, worked out from the transcript" : "The session's cost, as Claude Code reckons it";
    row.child(meter(t, "st-cost", "cost", `${f.usd_estimated ? "≈" : ""}${money(f.usd)}`, null, null, tip));
  }
  if (f.seconds) {
    const api = f.api_seconds ? ` / ${duration(f.api_seconds)}` : "";
    row.child(meter(t, "st-time", "time", `${duration(f.seconds)}${api}`, null, null, f.api_seconds ? "The session, and the part spent waiting on the model" : "From its first prompt to now"));
  }
  return row;
}

export function statusStrip(t, facts) {
  if (!facts) return div();
  return v_flex()
    .id("session-status")
    .flex_none()
    .px(12)
    .py(7)
    .gap(7)
    .border_b(1)
    .border_color(t.border)
    .font_family(codeFont())
    .text_size(10.5)
    .child(standing(t, facts))
    .child(running(t, facts));
}
