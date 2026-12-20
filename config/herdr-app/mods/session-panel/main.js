// Session panel: what the focused terminal's Claude Code session has done, and what its repo has
// planned.
//
// Timeline: for each prompt, when it was sent, how long the work took, the files it changed with
// lines added and removed, the commands it ran, the subagents it started and the start of the
// final reply. Newest prompt first, and the newest one open.
// Plans: the open plans of the repo the terminal is in, from the repo and the plans store: what
// is in progress, planned or blocked first, then the most recently updated ideas, with when each
// was created and last updated, and under them the plans finished last.
//
// This mod only draws. session_data.py beside this file reads Claude Code's transcripts and
// plan-conveyor's listing and prints the JSON; its docstring says what is read, what is cached and
// where. It runs through uv on every OS, so the panel needs no hook and nothing installed in
// Claude Code.
//
// Follows the focused terminal: it looks up the terminal's shell pid and asks the helper for the
// session running under it. A terminal on another machine is not supported yet.

import { View, div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { agents, exec, appHome, checking, focused, notify, terminals, theme, window } from "herdr";

const CHECK_MS = 1500; // how often to look for a changed focus, which is cheap
const REFRESH_MS = 4000; // how often to read the transcript again while the timeline is shown
const PLANS_MS = 20_000; // plans change rarely, and listing them costs half a second
const TURNS = 40;
const SHOWN_COMMANDS = 4; // a long turn runs dozens, and listing them all buries its files and reply
const LOCAL_TERMINAL = /^t[0-9a-z]+$/;
const GROUPS = ["in-progress", "planned", "blocked", "idea"]; // the order plans are listed in
// Not from the theme: its green is as pale as its amber, and the two dots read as one colour.
const READY = "#34d168";

// uv picks a Python of at least the helper's floor on every OS. A bare `python` won't do: on
// Windows it can be a PowerShell shim, which exec cannot start.
function helper(...args) {
  const script = `${appHome()}/mods/session-panel/session_data.py`;
  return exec("uv", ["run", "--no-project", "--python", ">=3.11", "--color", "never", script, ...args], {
    timeout: 60_000,
  });
}

// The helper's last line of output as an object, or the reason it gave nothing.
function answer(r) {
  try {
    const data = JSON.parse(r.stdout.trim().split("\n").pop() || "{}");
    if (data.error) return { message: data.error };
    if (r.code === 0) return { data };
  } catch (_e) {
    // fall through to stderr
  }
  return { message: r.stderr.trim().split("\n").pop() || `exit code ${r.code}` };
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

// 940, 1.2k, 45k, 2.31M
function compact(n) {
  if (n < 1000) return String(n);
  if (n < 999_500) return `${(n / 1000).toFixed(n < 9950 ? 1 : 0)}k`;
  return `${(n / 1e6).toFixed(n < 9_995_000 ? 2 : 1)}M`;
}

// Everything the model read, cached or not, and everything it wrote.
function spent(tokens) {
  return `${compact(tokens.in + tokens.write + tokens.read)} in · ${compact(tokens.out)} out`;
}

const any = (tokens) => tokens.in + tokens.write + tokens.read + tokens.out > 0;

function totals(turn) {
  const added = turn.files.reduce((n, f) => n + f.added, 0);
  const removed = turn.files.reduce((n, f) => n + f.removed, 0);
  return { added, removed };
}

// Why an `hc` command failed, in words: piped, hc prints its errors as {"error": {...}}.
function failure(r) {
  const line = r.stderr.trim().split("\n").pop() || r.stdout.trim().split("\n").pop() || "";
  try {
    return JSON.parse(line).error.message;
  } catch (_e) {
    return line || `exit code ${r.code}`;
  }
}

const plural = (n, word) =>`${n} ${word}${n === 1 ? "" : "s"}`;
const groupLabel = (group, n) => (group === "idea" ? (n === 1 ? "idea" : "ideas") : group.replace("-", " "));

export default class SessionPanel extends View {
  init(_props, cx) {
    this.view = localStorage.getItem("view") === "plans" ? "plans" : "timeline"; // kept across reloads
    this.data = null; // the timeline for the focused terminal
    this.message = "Focus a terminal that runs Claude Code.";
    this.terminal = null; // whose session this.data is
    this.open = new Map(); // turn id -> true/false, once the user has clicked it
    this.busy = false;
    this.last = 0;
    this.plans = null; // the plans of the focused terminal's repo
    this.plansMessage = "Focus a terminal in a repo.";
    this.plansFor = null; // the folder this.plans is for
    this.plansBusy = false;
    this.plansAt = 0;
    this.openPlans = new Set(); // paths of the plans whose open questions are shown
    this.lastAgent = null; // the agent pane selected last, which Start falls back to
    if (checking()) return;
    cx.timer.every(CHECK_MS, (cx) => this.tick(cx));
    this.tick(cx);
  }

  tick(cx) {
    if (window()?.visible === false) return;
    const f = focused();
    const address = f?.terminal ?? null;
    const cwd = f?.cwd ?? null;
    if (agents().some((a) => a.address === address)) this.lastAgent = address;
    if (address !== this.terminal) {
      this.terminal = address;
      this.data = null;
      this.last = 0;
    }
    if (cwd !== this.plansFor) {
      this.plansFor = cwd;
      this.plans = null;
      this.plansAt = 0;
    }
    if (this.view === "plans") {
      if (Date.now() - this.plansAt >= PLANS_MS) this.refreshPlans(cx);
    } else if (Date.now() - this.last >= REFRESH_MS) {
      this.refresh(cx);
    }
  }

  show(view, cx) {
    this.view = view;
    localStorage.setItem("view", view);
    this.last = 0;
    this.plansAt = 0;
    cx.notify();
    this.tick(cx);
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
      let result;
      try {
        result = answer(await helper("session", "--pid", String(terminal.pid), "--limit", String(TURNS)));
      } catch (e) {
        result = { message: String(e?.message ?? e) };
      }
      this.busy = false;
      if (this.terminal === address) {
        this.data = result.data ?? null;
        this.message =
          result.message === "no running Claude Code session under that process"
            ? "No Claude Code session runs in this terminal."
            : (result.message ?? this.message);
      }
      cx.notify();
    });
  }

  refreshPlans(cx) {
    if (this.plansBusy) return;
    const cwd = this.plansFor;
    this.plansAt = Date.now();
    if (!cwd || (this.terminal && !LOCAL_TERMINAL.test(this.terminal))) {
      this.plans = null;
      this.plansMessage = cwd ? "Terminals on another machine are not supported yet." : "Focus a terminal in a repo.";
      cx.notify();
      return;
    }
    this.plansBusy = true;
    cx.spawn(async (cx) => {
      let result;
      try {
        result = answer(await helper("plans", "--cwd", cwd));
      } catch (e) {
        result = { message: String(e?.message ?? e) };
      }
      this.plansBusy = false;
      if (this.plansFor === cwd) {
        this.plans = result.data ?? null;
        this.plansMessage = result.message ?? this.plansMessage;
      }
      cx.notify();
    });
  }

  isOpen(turn, index) {
    return this.open.has(turn.id) ? this.open.get(turn.id) : index === 0;
  }

  render(_cx) {
    const t = theme();
    return v_flex()
      .id("session-panel")
      .size_full()
      .min_h(0)
      .bg(t.surface)
      .text_size(13)
      .text_color(t.foreground)
      .child(this.switcher(t))
      .child(this.view === "plans" ? this.plansView(t) : this.timelineView(t));
  }

  switcher(t) {
    const button = (view, label) => {
      const active = this.view === view;
      return div()
        .id(`view-${view}`)
        .px(10)
        .py(4)
        .rounded(6)
        .text_size(12)
        .text_color(active ? t.foreground : t.muted)
        .when(active, (el) => el.bg(t.raised))
        .cursor_pointer()
        .hover((s) => s.bg(t.hover))
        .on_click((_e, cx) => this.show(view, cx))
        .child(label);
    };
    return h_flex()
      .h(38)
      .px(10)
      .gap(4)
      .items_center()
      .border_b(1)
      .border_color(t.border)
      .child(button("timeline", "Timeline"))
      .child(button("plans", "Plans"));
  }

  timelineView(t) {
    if (!this.data) {
      return div().p(16).text_color(t.dim).child(this.busy ? "Reading the session…" : this.message);
    }
    const d = this.data;
    const header = h_flex()
      .h(32)
      .px(14)
      .gap(8)
      .items_center()
      .child(div().w(7).h(7).rounded(4).bg(d.status === "busy" ? t.working : t.idle))
      .child(div().flex_1().min_w(0).truncate().font_semibold().child(d.title ?? "Claude Code session"))
      .child(div().text_size(11.5).text_color(t.dim).child(`${d.prompts} prompts`));
    const list = v_flex()
      .id("session-turns")
      .flex_1()
      .min_h(0)
      .overflow_y_scrollbar()
      .children(d.turns.map((turn, i) => this.turn(t, turn, i)));
    const total = div().px(14).pb(6).text_size(11.5).text_color(t.dim).border_b(1).border_color(t.border);
    return v_flex()
      .flex_1()
      .min_h(0)
      .child(header)
      .when(any(d.tokens), (el) => el.child(total.child(`Session: ${spent(d.tokens)} tokens`)))
      .child(list);
  }

  turn(t, turn, index) {
    const open = this.isOpen(turn, index);
    const { added, removed } = totals(turn);
    const facts = [
      clock(turn.start),
      duration(turn.seconds),
      turn.files.length ? plural(turn.files.length, "file") : null,
      turn.commands.length ? plural(turn.commands.length, "command") : null,
      turn.subagents.length ? plural(turn.subagents.length, "subagent") : null,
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
      )
      .when(any(turn.tokens), (el) =>
        el.child(div().text_size(11.5).text_color(t.dim).child(`${spent(turn.tokens)} tokens`)),
      );
    const box = v_flex().id(`turn-box-${turn.id}`).border_b(1).border_color(t.border).child(head);
    return open ? box.child(this.details(t, turn)) : box;
  }

  details(t, turn) {
    const row = (key, ...children) => h_flex().id(key).gap(8).items_center().min_w(0).children(children);
    const body = v_flex().gap(6).px(14).pb(10).text_size(12);
    if (any(turn.tokens)) {
      const k = turn.tokens;
      body.child(
        div()
          .text_color(t.muted)
          .child(
            `${compact(k.in)} uncached · ${compact(k.write)} cache write · ${compact(k.read)} cache read · ${compact(k.out)} output`,
          ),
      );
      if (any(turn.agent_tokens)) {
        body.child(div().text_color(t.muted).child(`of which subagents: ${spent(turn.agent_tokens)}`));
      }
    }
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

  plansView(t) {
    if (!this.plans) {
      return div().p(16).text_color(t.dim).child(this.plansBusy ? "Listing plans…" : this.plansMessage);
    }
    const counts = Object.entries(this.plans.counts)
      .sort(([a], [b]) => GROUPS.indexOf(a) - GROUPS.indexOf(b))
      .map(([group, n]) => `${n} ${groupLabel(group, n)}`)
      .join(" · ");
    const header = h_flex()
      .h(32)
      .px(14)
      .items_center()
      .text_size(11.5)
      .text_color(t.dim)
      .child(div().flex_1().min_w(0).truncate().child(counts))
      .child(div().child(`${this.plans.plans.length} shown`));
    const list = v_flex()
      .id("session-plans")
      .flex_1()
      .min_h(0)
      .overflow_y_scrollbar()
      .children(this.plans.plans.map((p) => this.plan(t, p)));
    const finished = this.plans.finished ?? [];
    if (finished.length) {
      list.child(
        div().px(14).pt(14).pb(4).text_size(11.5).font_semibold().text_color(t.dim).child("Recently finished"),
      );
      for (const p of finished) list.child(this.finished(t, p));
    }
    return v_flex().flex_1().min_h(0).child(header).child(list);
  }

  // A plan that is done, often already retired from the tree: nothing to open or start.
  finished(t, p) {
    return v_flex()
      .id(`done-${p.file}`)
      .gap(3)
      .pl(30)
      .pr(14)
      .py(7)
      .border_b(1)
      .border_color(t.border)
      .child(div().h(18).truncate().text_color(t.muted).child(p.title))
      .child(div().text_size(11.5).text_color(t.dim).child([p.status, p.finished].filter(Boolean).join(" · ")));
  }

  // The agent Start types into: the focused one, else the agent pane selected last, else the one an
  // agent block shows. Selecting a shell or the panel itself therefore doesn't lose the target.
  target() {
    const list = agents();
    const f = focused();
    for (const address of [f?.terminal, this.lastAgent, f?.agent]) {
      const agent = list.find((a) => a.address === address);
      if (agent) return agent;
    }
    return null;
  }

  // Start a plan in the target agent: one line, which points the agent at the plan-conveyor
  // skill's `clarify` guide. The procedure for asking the open questions lives in the skill, so any
  // agent and any machine gets the same interview. It never types into an agent that is working.
  // That is checked here rather than with `hc send --if idle`, because hc keeps calling a finished
  // agent "done" after it has been looked at, and so refuses it. hc itself refuses a blocked agent
  // and waits for a draft the person has not finished.
  start(p, cx) {
    const agent = this.target();
    if (!agent || !LOCAL_TERMINAL.test(agent.address)) {
      notify({ title: "Start plan", body: "Select an agent pane on this computer first.", level: "warning" });
      return;
    }
    if (agent.status === "working" || agent.status === "blocked") {
      notify({ title: "Plan not started", body: `That agent is ${agent.status}. Press Start when it has finished.`, level: "warning" });
      return;
    }
    const address = agent.address;
    const text =
      `Start the plan ${p.path}. Run \`python3 ~/.agents/skills/plan-conveyor/scripts/plans.py guide clarify\` ` +
      "and follow it: ask me the plan's open questions one at a time.";
    cx.spawn(async (_cx) => {
      let failed = null;
      try {
        const r = await exec("hc", ["send", address, text], { timeout: 30_000 });
        if (r.code !== 0) failed = failure(r);
      } catch (e) {
        failed = String(e?.message ?? e);
      }
      if (failed) notify({ title: "Plan not started", body: failed, level: "warning" });
      else notify({ title: "Plan started", body: `${p.title}: sent to ${agent.title || agent.app || address}`, level: "success" });
    });
  }

  plan(t, p) {
    // An in-progress plan's light says whether it can be worked on: solid green when no question is
    // open, a hollow amber ring while it waits for answers, so shape tells them apart too.
    const waiting = p.status === "in-progress" && p.questions > 0;
    const color = p.status === "in-progress" ? (waiting ? t.working : READY) : p.status === "planned" ? t.accent : p.status.startsWith("blocked") ? t.blocked : t.dim;
    const dot = div().w(8).h(8).rounded(4);
    const facts = [
      p.status.startsWith("blocked") ? "blocked" : p.status,
      p.created ? `created ${p.created}` : null,
      p.updated ? `updated ${p.updated}` : null,
      p.questions ? plural(p.questions, "open question") : null,
      p.where === "store" ? "store" : null,
    ].filter(Boolean);
    const questions = p.open_questions ?? [];
    const open = this.openPlans.has(p.path);
    // The dot, title and facts open the questions; the Start button beside them is a separate target,
    // so pressing it does not also fold or unfold the row. The fold arrow sits under the dot, away
    // from Start, where it would read as that button's play glyph.
    const marks = v_flex()
      .w(8)
      .flex_none()
      .items_center()
      .gap(3)
      .child(h_flex().h(18).items_center().child(waiting ? dot.border_2().border_color(color) : dot.bg(color)))
      // A fixed height: the line box of text this size would push the row apart.
      .when(questions.length > 0, (el) =>
        el.child(h_flex().h(14).items_center().child(div().text_size(17).text_color(t.muted).child(open ? "▾" : "▸"))),
      );
    const label = h_flex()
      .id(`plan-${p.file}`)
      .flex_1()
      .min_w(0)
      .gap(8)
      .items_start()
      .when(questions.length > 0, (el) =>
        el.cursor_pointer().on_click((_e, cx) => {
          if (open) this.openPlans.delete(p.path);
          else this.openPlans.add(p.path);
          cx.notify();
        }),
      )
      .child(marks)
      .child(
        v_flex()
          .flex_1()
          .min_w(0)
          .gap(3)
          .child(div().h(18).truncate().text_color(t.foreground).child(p.title))
          .child(div().text_size(11.5).text_color(t.dim).child(facts.join(" · "))),
      );
    const start = div()
      .id(`start-${p.file}`)
      .px(8)
      .py(2)
      .rounded(5)
      .border_1()
      .border_color(t.border)
      .text_size(11)
      .text_color(t.muted)
      .cursor_pointer()
      .hover((s) => s.bg(t.raised))
      .on_click((_e, cx) => this.start(p, cx))
      .child("Start");
    const head = h_flex().gap(8).items_start().px(14).py(9).hover((s) => s.bg(t.hover)).child(label).child(start);
    const box = v_flex().id(`plan-box-${p.file}`).border_b(1).border_color(t.border).child(head);
    if (!open) return box;
    return box.child(
      v_flex()
        .gap(8)
        .pl(30)
        .pr(14)
        .pb(10)
        .text_size(12)
        .text_color(t.muted)
        .children(questions.map((q, i) => h_flex().id(`q-${p.file}-${i}`).gap(8).items_start().child(div().text_color(t.dim).child("?")).child(div().flex_1().min_w(0).child(q)))),
    );
  }
}
