// Session panel: the Claude Code session in the focused terminal, as a prompt timeline. For each
// prompt: when it was sent, how long the work took, the files it changed with lines added and
// removed, the commands it ran, the subagents it started and the start of the final reply. Newest
// prompt first, and the newest one open.
//
// This mod only draws. session_data.py beside this file reads Claude Code's transcripts and
// prints the JSON; its docstring says what is read, what is cached and where. It runs through uv
// on every OS, so the panel needs no hook and nothing installed in Claude Code.
//
// Follows the focused terminal: it looks up the terminal's shell pid and asks the helper for the
// session running under it. A terminal on another machine is not supported yet.

import { View, div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { exec, appHome, checking, focused, terminals, theme, window } from "herdr";

const CHECK_MS = 1500; // how often to look for a changed focus, which is cheap
const REFRESH_MS = 4000; // how often to read the transcript again while the window is shown
const TURNS = 40;
const SHOWN_COMMANDS = 4; // a long turn runs dozens, and listing them all buries its files and reply
const LOCAL_TERMINAL = /^t[0-9a-z]+$/;

// uv picks a Python of at least the helper's floor on every OS. A bare `python` won't do: on
// Windows it can be a PowerShell shim, which exec cannot start.
function helper(...args) {
  const script = `${appHome()}/mods/session-panel/session_data.py`;
  return exec("uv", ["run", "--no-project", "--python", ">=3.11", "--color", "never", script, ...args], {
    timeout: 30_000,
  });
}

function duration(seconds) {
  if (seconds == null) return "";
  const s = Math.round(seconds);
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${String(s % 60).padStart(2, "0")}s`;
  return `${Math.floor(s / 3600)}h ${String(Math.floor((s % 3600) / 60)).padStart(2, "0")}m`;
}

function clock(epoch) {
  return epoch == null ? "" : new Date(epoch * 1000).toTimeString().slice(0, 5);
}

function totals(turn) {
  const added = turn.files.reduce((n, f) => n + f.added, 0);
  const removed = turn.files.reduce((n, f) => n + f.removed, 0);
  return { added, removed };
}

export default class SessionPanel extends View {
  init(_props, cx) {
    this.data = null; // the helper's answer for the focused terminal
    this.message = "Focus a terminal that runs Claude Code.";
    this.terminal = null; // whose session this.data is
    this.open = new Map(); // turn id -> true/false, once the user has clicked it
    this.busy = false;
    this.last = 0;
    if (checking()) return;
    cx.timer.every(CHECK_MS, (cx) => this.tick(cx));
    this.tick(cx);
  }

  tick(cx) {
    if (window()?.visible === false) return;
    const address = focused()?.terminal ?? null;
    if (address !== this.terminal) {
      this.terminal = address;
      this.data = null;
      this.refresh(cx);
    } else if (Date.now() - this.last >= REFRESH_MS) {
      this.refresh(cx);
    }
  }

  refresh(cx) {
    if (this.busy) return;
    const address = this.terminal;
    const terminal = address ? terminals().find((t) => t.address === address) : null;
    this.last = Date.now();
    if (!address || !terminal?.pid) {
      this.message = "Focus a terminal that runs Claude Code.";
      cx.notify();
      return;
    }
    if (!LOCAL_TERMINAL.test(address)) {
      this.message = "Terminals on another machine are not supported yet.";
      cx.notify();
      return;
    }
    this.busy = true;
    cx.spawn(async (cx) => {
      let data = null;
      let message = null;
      try {
        const r = await helper("session", "--pid", String(terminal.pid), "--limit", String(TURNS));
        const answer = JSON.parse(r.stdout.trim().split("\n").pop() || "{}");
        if (answer.error) message = answer.error === "no running Claude Code session under that process"
          ? "No Claude Code session runs in this terminal."
          : answer.error;
        else if (r.code === 0) data = answer;
        else message = (r.stderr.trim().split("\n").pop() || `exit code ${r.code}`);
      } catch (e) {
        message = String(e?.message ?? e);
      }
      this.busy = false;
      if (this.terminal === address) {
        this.data = data;
        this.message = message ?? this.message;
      }
      cx.notify();
    });
  }

  isOpen(turn, index) {
    return this.open.has(turn.id) ? this.open.get(turn.id) : index === 0;
  }

  render(_cx) {
    const t = theme();
    const root = v_flex().id("session-panel").size_full().min_h(0).bg(t.surface).text_size(13).text_color(t.foreground);
    if (!this.data) {
      return root.p(16).text_color(t.dim).child(this.busy ? "Reading the session…" : this.message);
    }
    const d = this.data;
    const header = h_flex()
      .h(36)
      .px(14)
      .gap(8)
      .items_center()
      .border_b(1)
      .border_color(t.border)
      .child(div().w(7).h(7).rounded(4).bg(d.status === "busy" ? t.working : t.idle))
      .child(div().flex_1().min_w(0).truncate().font_semibold().child(d.title ?? "Claude Code session"))
      .child(div().text_size(11.5).text_color(t.dim).child(`${d.prompts} prompts`));
    const list = v_flex()
      .id("session-turns")
      .flex_1()
      .min_h(0)
      .overflow_y_scrollbar()
      .children(d.turns.map((turn, i) => this.turn(t, turn, i)));
    return root.child(header).child(list);
  }

  turn(t, turn, index) {
    const open = this.isOpen(turn, index);
    const { added, removed } = totals(turn);
    const facts = [
      clock(turn.start),
      duration(turn.seconds),
      turn.files.length ? `${turn.files.length} file${turn.files.length === 1 ? "" : "s"}` : null,
      turn.commands.length ? `${turn.commands.length} command${turn.commands.length === 1 ? "" : "s"}` : null,
      turn.subagents.length ? `${turn.subagents.length} subagent${turn.subagents.length === 1 ? "" : "s"}` : null,
    ].filter(Boolean);
    const head = v_flex()
      .id(`turn-${turn.id}`)
      .gap(3)
      .px(14)
      .py(9)
      .cursor_pointer()
      .hover((s) => s.bg(t.hover))
      .on_click((_e, cx) => {
        this.open.set(turn.id, !open);
        cx.notify();
      })
      .child(div().text_color(t.foreground).when(!open, (el) => el.truncate()).child(turn.prompt))
      .child(
        h_flex()
          .gap(8)
          .text_size(11.5)
          .text_color(t.dim)
          .child(div().child(facts.join(" · ")))
          .when(added + removed > 0, (el) =>
            el
              .child(div().text_color(t.ansi2).child(`+${added}`))
              .child(div().text_color(t.ansi1).child(`−${removed}`)),
          ),
      );
    const box = v_flex().id(`turn-box-${turn.id}`).border_b(1).border_color(t.border).child(head);
    return open ? box.child(this.details(t, turn)) : box;
  }

  details(t, turn) {
    const row = (key, ...children) => h_flex().id(key).gap(8).items_center().min_w(0).children(children);
    const body = v_flex().gap(6).px(14).pb(10).text_size(12);
    for (const [i, f] of turn.files.entries()) {
      body.child(
        row(
          `f${turn.id}-${i}`,
          div().flex_1().min_w(0).truncate().text_color(t.muted).child(f.path),
          div().text_color(t.ansi2).child(`+${f.added}`),
          div().text_color(t.ansi1).child(`−${f.removed}`),
        ),
      );
    }
    for (const [i, c] of turn.commands.slice(0, SHOWN_COMMANDS).entries()) {
      body.child(
        row(
          `c${turn.id}-${i}`,
          div().text_color(t.dim).child(c.tool === "PowerShell" ? ">" : "$"),
          div().flex_1().min_w(0).truncate().text_color(t.muted).child(c.text),
        ),
      );
    }
    const more = turn.commands.length - SHOWN_COMMANDS;
    if (more > 0) body.child(div().text_color(t.dim).child(`+${more} more command${more === 1 ? "" : "s"}`));
    for (const [i, s] of turn.subagents.entries()) {
      body.child(row(`a${turn.id}-${i}`, div().text_color(t.dim).child("↳"), div().flex_1().min_w(0).truncate().text_color(t.muted).child(s)));
    }
    if (turn.reply) body.child(div().pt(2).text_color(t.foreground).child(turn.reply));
    return body;
  }
}
