// Session panel: what the focused terminal's Claude Code session has done, and what its repo has
// planned.
//
// Timeline: a card for each prompt with its numbers and the shape of its work, and inside an open
// card an explorer of the commands, files, lookups, subagents and reply, where each row opens.
// Newest prompt first, and the newest one open (views/timeline.js).
// Plans: the open plans of the repo the terminal is in, from the repo and the plans store: what
// is in progress, planned or blocked first, then the most recently updated ideas, with when each
// was created and last updated, and under them the plans finished last.
//
// The panel reads Claude Code's transcripts and plan-conveyor's listing itself, in JavaScript
// (flows/service.js over host.js, with the pure parts in core/), so it needs no Python, no uv, no hook
// and nothing installed in Claude Code. Only the Plans tab runs something else: plan-conveyor's own
// plans.py, which it finds with the skill and a Python on the PATH, and is hidden without them.
//
// Follows the focused terminal: it looks up the terminal's shell pid and asks the service for the
// session running under it. A terminal on another machine is not supported yet.
//
// Reading is paced by core/polling.js: no sooner than every five seconds, later while nothing changes,
// and not at all while the panel is hidden.

import { h_flex, v_flex } from "gpui-base";
import { div, View } from "gpui-kit";
import {
  agents,
  checking,
  exec,
  focused,
  nextCommand,
  notify,
  openOverlay,
  props,
  terminals,
  theme,
  window,
} from "herdr";
import { isLostRead, nextPollDelay, POLL_MIN_MS } from "./core/polling.js";
import { callWindowView, openCallWindow } from "./views/call-window.js";
import { timelineView } from "./views/timeline.js";
import { answer, errorText, panel } from "./views/ui.js";

const CHECK_MS = 1500; // how often to look for a changed focus, which is cheap
const SLOW_READ_MS = 400; // a read slower than this shows the reading mark in the header
const SEEN_TERMINALS = 6; // how many terminals' last timelines are kept for coming back to
const NO_SESSION = "no running Claude Code session under that process"; // the service's words for it
const PLANS_MS = 20_000; // plans change rarely, and listing them costs half a second
const PLANS_MAX_MS = 120_000; // and not at all while they stay as they are
const TURNS = 15; // turns drawn at first, and added by each press of "older"
const LOCAL_TERMINAL = /^t[0-9a-z]+$/;
const GROUPS = ["in-progress", "planned", "blocked", "idea"]; // the order plans are listed in
// Not from the theme: its green is as pale as its amber, and the two dots read as one colour.
const READY = "#34d168";

/** @typedef {import("gpui-kit").Context} Cx */
/** @typedef {import("./views/types.js").Theme} Theme */
/** @typedef {import("./views/types.js").Turn} Turn */
/** @typedef {import("./views/types.js").Call} Call */
/** @typedef {import("./views/types.js").Plan} Plan */

// Why an `hc` command failed, in words: piped, hc prints its errors as {"error": {...}}.
/** @param {import("herdr").ExecResult} r */
function failure(r) {
  const line = r.stderr.trim().split("\n").pop() || r.stdout.trim().split("\n").pop() || "";
  try {
    return JSON.parse(line).error.message;
  } catch (_e) {
    return line || `exit code ${r.code}`;
  }
}

/**
 * @param {number} n
 * @param {string} word
 */
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
/**
 * @param {string} group
 * @param {number} n
 */
const groupLabel = (group, n) => (group === "idea" ? (n === 1 ? "idea" : "ideas") : group.replace("-", " "));

export default class SessionPanel extends View {
  /**
   * @param {unknown} _props
   * @param {import("gpui-kit").AsyncContext} cx
   */
  init(_props, cx) {
    // Opened from a call's row with that call to show, the mod is its window instead.
    /** @type {import("./views/call-window.js").CallWin | null} */
    this.window = props()?.call ? openCallWindow(props(), cx) : null;
    if (this.window) return;
    // The Plans tab is there for those with the skill it reads from; what was found last is kept.
    this.hasPlans = localStorage.getItem("has-plans") === "yes";
    /** @type {"timeline" | "plans"} */
    this.view = this.hasPlans && localStorage.getItem("view") === "plans" ? "plans" : "timeline"; // kept across reloads
    /** @type {import("./views/types.js").SessionData | null} */
    this.data = null; // the timeline for the focused terminal
    this.message = "Focus a terminal that runs Claude Code.";
    /** @type {string | null} */
    this.terminal = null; // whose session this.data is
    /** @type {Map<string | number, boolean>} */
    this.open = new Map(); // turn, section or call -> true/false, once the user has clicked it
    /** @type {Map<string, import("./views/types.js").Detail>} */
    this.details = new Map(); // call id -> {data} or {message}, read when its row is opened
    this.limit = TURNS;
    /** @type {string | null} */
    this.copied = null; // which copy button shows its tick
    this.busy = false;
    this.busySince = 0; // when the read in flight began
    this.readId = 0; // which read is current: a lost read that answers late must not clear a newer one's busy
    this.reading = false; // that read has taken long enough to say so, in the header
    /** @type {string | null} */
    this.problem = null; // why the last read failed, while the screen still shows the one before
    /** @type {Map<string, import("./views/types.js").SessionData>} */
    this.seen = new Map(); // terminal -> the last timeline read for it, shown again while it is read anew
    this.last = 0;
    this.every = POLL_MIN_MS; // the wait before the next read of the transcript, which grows while nothing changes
    /** @type {import("./views/types.js").Plans | null} */
    this.plans = null; // the plans of the focused terminal's repo
    this.plansMessage = "Focus a terminal in a repo.";
    /** @type {string | null} */
    this.plansFor = null; // the folder this.plans is for
    this.plansBusy = false;
    this.plansBusySince = 0;
    this.plansReadId = 0;
    this.plansAt = 0;
    this.plansEvery = PLANS_MS;
    /** @type {Set<string>} */
    this.openPlans = new Set(); // paths of the plans whose open questions are shown
    /** @type {string | null} */
    this.lastAgent = null; // the agent pane selected last, which Start falls back to
    if (checking()) return;
    cx.timer.every(CHECK_MS, (cx) => this.tick(cx));
    this.tick(cx);
    this.listen(cx);
    this.lookForPlans(cx);
  }

  /** @param {Cx} cx */
  lookForPlans(cx) {
    cx.spawn(async (cx) => {
      /** @type {import("./views/types.js").Answer<{ plans?: boolean }>} */
      let result;
      try {
        result = answer(await panel().installed());
      } catch (_e) {
        return; // the service does not reject; if it did, the tab would just stay as it was
      }
      if (!result.data) return;
      this.hasPlans = !!result.data.plans;
      localStorage.setItem("has-plans", this.hasPlans ? "yes" : "no");
      if (!this.hasPlans) this.view = "timeline";
      // Said once: a tab that isn't there can't say it itself.
      if (!this.hasPlans && !localStorage.getItem("plans-suggested")) {
        localStorage.setItem("plans-suggested", "yes");
        notify({
          title: "Plans tab hidden",
          body: "It lists plan-conveyor's plans. Install that skill, with `npx skills` or apm, to have it.",
          level: "info",
        });
      }
      cx.notify();
    });
  }

  // `session-panel.unfold`, `.fold`, `.latest`, `.output` and `.subagent`, from the palette, a key or
  // `herdr-app do`.
  /** @param {Cx} cx */
  listen(cx) {
    cx.spawn(async (cx) => {
      for (;;) this.command(await nextCommand(), cx);
    });
  }

  /**
   * @param {string} name
   * @param {Cx} cx
   */
  command(name, cx) {
    if (name === "unfold" || name === "fold") this.all(name === "unfold", cx);
    if (name === "output") {
      const last = (this.data?.turns ?? [])
        .flatMap((turn) => [...turn.calls].reverse())
        .find((c) => c.kind === "shell" && c.done);
      if (last) this.view_call(last);
    }
    if (name === "subagent") this.open_subagent(cx);
    if (name !== "latest") return;
    // The newest command and the newest changed file, opened.
    for (const kind of ["edit", "shell"]) {
      for (const turn of this.data?.turns ?? []) {
        const call = turn.calls.findLast((c) => c.kind === kind && c.done && !c.failed);
        if (!call) continue;
        this.reveal(turn, kind === "edit" ? "files" : "shell", call, cx);
        break;
      }
    }
  }

  /** @param {Cx} cx */
  tick(cx) {
    if (window()?.visible === false) return;
    const f = focused();
    const address = f?.terminal ?? null;
    const cwd = f?.cwd ?? null;
    if (agents().some((a) => a.address === address)) this.lastAgent = address;
    if (address !== this.terminal) {
      this.terminal = address;
      // What was last read for this terminal stays on screen while it is read again.
      this.data = (address && this.seen.get(address)) || null;
      this.problem = null;
      // With nothing to show yet, a terminal that is focused is being read, whatever the last one said.
      this.message = address ? "Reading the session…" : "Focus a terminal that runs Claude Code.";
      this.limit = TURNS;
      this.details.clear();
      this.last = 0;
      this.every = POLL_MIN_MS;
    }
    if (cwd !== this.plansFor) {
      this.plansFor = cwd;
      this.plans = null;
      this.plansAt = 0;
      this.plansEvery = PLANS_MS;
    }
    // A read the engine ended without an answer would leave `busy` set for good and the panel frozen on what it
    // last drew; give up on it, say so beside the timeline, and read again.
    if (this.busy && isLostRead(this.busySince, Date.now())) {
      this.readId += 1;
      this.busy = false;
      this.reading = false;
      this.problem = "The last read ended without an answer; reading again.";
      this.last = 0;
      cx.spawn(async () => panel().lost());
      cx.notify();
    }
    if (this.plansBusy && isLostRead(this.plansBusySince, Date.now())) {
      this.plansReadId += 1;
      this.plansBusy = false;
      this.plansAt = 0;
    }
    // A read that is quick leaves no mark; one that is not says so, beside what is already shown.
    if (this.busy && !this.reading && Date.now() - this.busySince >= SLOW_READ_MS) {
      this.reading = true;
      cx.notify();
    }
    if (this.view === "plans") {
      if (Date.now() - this.plansAt >= this.plansEvery) this.refreshPlans(cx);
    } else if (Date.now() - this.last >= this.every) {
      this.refresh(cx);
    }
  }

  /**
   * @param {"timeline" | "plans"} view
   * @param {Cx} cx
   */
  show(view, cx) {
    this.view = view;
    localStorage.setItem("view", view);
    this.last = 0;
    this.every = POLL_MIN_MS;
    this.plansAt = 0;
    this.plansEvery = PLANS_MS;
    cx.notify();
    this.tick(cx);
  }

  /**
   * Keeps what is shown for a terminal so that coming back to it is instant, for a few terminals at most.
   * @param {string} address
   */
  remember(address) {
    this.seen.delete(address);
    if (this.data) this.seen.set(address, this.data);
    for (const oldest of this.seen.keys()) {
      if (this.seen.size <= SEEN_TERMINALS) break;
      this.seen.delete(oldest);
    }
  }

  /** @param {Cx} cx */
  refresh(cx) {
    if (this.busy) return;
    const address = this.terminal;
    const terminal = address ? terminals().find((t) => t.address === address) : null;
    this.last = Date.now();
    if (!address || !terminal?.pid) {
      this.data = null;
      // A focused terminal with no process of its own (one that has exited) is not "nothing focused".
      this.message = address ? "No program runs in this terminal." : "Focus a terminal that runs Claude Code.";
      cx.notify();
      return;
    }
    if (!LOCAL_TERMINAL.test(address)) {
      this.message = "Terminals on another machine are not supported yet.";
      cx.notify();
      return;
    }
    this.busy = true;
    this.busySince = Date.now();
    const readId = ++this.readId;
    const limit = this.limit;
    const known = this.data?.stamp;
    cx.spawn(async (cx) => {
      /** @type {import("./views/types.js").Answer<import("./views/types.js").SessionData>} */
      let result;
      try {
        result = answer(await panel().session({ pid: terminal.pid, limit, known }));
      } catch (e) {
        result = { message: errorText(e) };
      }
      if (readId !== this.readId) return; // given up on while it ran
      this.busy = false;
      this.reading = false;
      if (this.terminal === address) {
        // Read again sooner while it changes, later while it does not (the status and facts count).
        const before = this.data && JSON.stringify([this.data.status, this.data.facts]);
        const after = result.data && JSON.stringify([result.data.status, result.data.facts]);
        this.every = nextPollDelay(this.every, !result.data?.unchanged || before !== after);
        if (result.data) {
          // An unchanged session comes back as its stamp alone: keep what is drawn.
          this.data =
            result.data.unchanged && this.data
              ? { ...this.data, status: result.data.status, facts: result.data.facts }
              : result.data;
          this.problem = null;
        } else if (result.message === NO_SESSION || !this.data) {
          this.data = null; // nothing runs here any more, or there was never anything to keep
          this.problem = null;
        } else {
          // A read that failed does not take the timeline off the screen; the header says so.
          this.problem = result.message ?? "The session could not be read.";
        }
        this.remember(address);
        this.read(this.stale(), cx);
        this.message =
          result.message === NO_SESSION
            ? "No Claude Code session runs in this terminal."
            : (result.message ?? this.message);
      }
      cx.notify();
    });
  }

  /** @param {Cx} cx */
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
    this.plansBusySince = Date.now();
    const plansReadId = ++this.plansReadId;
    cx.spawn(async (cx) => {
      /** @type {import("./views/types.js").Answer<import("./views/types.js").Plans>} */
      let result;
      try {
        result = answer(await panel().plans({ cwd }));
      } catch (e) {
        result = { message: errorText(e) };
      }
      if (plansReadId !== this.plansReadId) return;
      this.plansBusy = false;
      if (this.plansFor === cwd) {
        this.plansEvery = nextPollDelay(
          this.plansEvery,
          JSON.stringify(result.data) !== JSON.stringify(this.plans),
          PLANS_MS,
          PLANS_MAX_MS,
        );
        this.plans = result.data ?? null;
        this.plansMessage = result.message ?? this.plansMessage;
      }
      cx.notify();
    });
  }

  /**
   * @param {string | number} key
   * @param {boolean} fallback
   */
  isOpen(key, fallback) {
    return this.open.get(key) ?? fallback;
  }

  /**
   * @param {string | number} key
   * @param {boolean} open Whether it is open now.
   * @param {Cx} cx
   */
  toggle(key, open, cx) {
    this.open.set(key, !open);
    cx.notify();
  }

  /**
   * @param {boolean} open
   * @param {Cx} cx
   */
  all(open, cx) {
    for (const turn of this.data?.turns ?? []) this.open.set(turn.id, open);
    cx.notify();
  }

  /** @param {Cx} cx */
  older(cx) {
    this.limit += TURNS;
    this.last = 0;
    this.refresh(cx);
  }

  // Open or close a row that shows calls in full, reading what is not here yet.
  /**
   * @param {string | number} key
   * @param {boolean} open
   * @param {Call[]} calls
   * @param {Cx} cx
   */
  openCalls(key, open, calls, cx) {
    this.toggle(key, open, cx);
    if (!open) this.read(calls, cx);
  }

  // The newest subagent, opened, with the rest of its turn's tree closed around it.
  /** @param {Cx} cx */
  open_subagent(cx) {
    for (const turn of this.data?.turns ?? []) {
      const call =
        turn.calls.findLast((c) => c.kind === "agent" && c.done) ?? turn.calls.findLast((c) => c.kind === "agent");
      if (!call) continue;
      for (const section of ["shell", "files", "look", "other"]) this.open.set(`${turn.id}:${section}`, false);
      this.reveal(turn, "agent", call, cx);
      return;
    }
  }

  // Open the tree down to one call, from its segment in the strip.
  /**
   * @param {Turn} turn
   * @param {string} section
   * @param {Call} call
   * @param {Cx} cx
   */
  reveal(turn, section, call, cx) {
    this.open.set(turn.id, true);
    this.open.set(`${turn.id}:${section}`, true);
    if (call.kind === "edit" && !call.failed) {
      const file = turn.files.find((f) => f.calls.includes(call.id));
      if (file) {
        const cut = file.path.lastIndexOf("/");
        if (cut >= 0) this.open.set(`${turn.id}:dir:${file.path.slice(0, cut)}`, true);
        this.open.set(`${turn.id}:file:${file.path}`, true);
      }
    } else {
      this.open.set(call.id, true);
    }
    cx.notify();
    this.read([call], cx);
  }

  // Calls read while they ran, which have finished since.
  stale() {
    return (this.data?.turns ?? [])
      .flatMap((turn) => turn.calls)
      .flatMap((call) => [call, ...(call.agent?.calls ?? [])])
      .filter((call) => call.done && this.details.get(call.id)?.data?.done === false);
  }

  /**
   * @param {Call[]} calls
   * @param {Cx} cx
   */
  read(calls, cx) {
    const session = this.data?.session;
    const wanted = calls.filter((call) => {
      const found = this.details.get(call.id);
      return !found || found.message || (call.done && found.data?.done === false);
    });
    if (!session || !wanted.length) return;
    for (const call of wanted) if (!this.details.has(call.id)) this.details.set(call.id, {});
    cx.spawn(async (cx) => {
      /** @type {import("./views/types.js").Answer<{ calls?: import("./views/types.js").CallDetail[] }>} */
      let result;
      try {
        result = answer(await panel().call({ id: session, call: wanted.map((call) => call.id) }));
      } catch (e) {
        result = { message: errorText(e) };
      }
      /** @type {Map<string, import("./views/types.js").CallDetail>} */
      const found = new Map((result.data?.calls ?? []).map((d) => [d.id, d]));
      for (const call of wanted) {
        const data = found.get(call.id);
        this.details.set(call.id, data ? { data } : { message: result.message ?? "Not in the transcript." });
      }
      cx.notify();
    });
  }

  /**
   * @param {string} key
   * @param {string} value
   * @param {Cx} cx
   */
  copy(key, value, cx) {
    cx.write_to_clipboard(value);
    this.copied = key;
    cx.notify();
    cx.timer.after(1500, (cx) => {
      if (this.copied === key) this.copied = null;
      cx.notify();
    });
  }

  /** @param {Call} call */
  view_call(call) {
    openOverlay({
      mod: "session-panel",
      props: { session: this.data.session, call: call.id, title: call.desc || call.label },
      kind: "dialog",
      width: 1000,
      height: 720,
    });
  }

  /** @param {Cx} _cx */
  render(_cx) {
    const t = theme();
    if (this.window) return callWindowView(this.window, t);
    return v_flex()
      .id("session-panel")
      .size_full()
      .min_h(0)
      .bg(t.surface)
      .text_size(13)
      .text_color(t.foreground)
      .child(this.switcher(t))
      .child(this.view === "plans" ? this.plansView(t) : timelineView(this, t));
  }

  /** @param {Theme} t */
  switcher(t) {
    /**
     * @param {"timeline" | "plans"} view
     * @param {string} label
     */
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
      .when(this.hasPlans, (el) => el.child(button("plans", "Plans")));
  }

  /** @param {Theme} t */
  plansView(t) {
    if (!this.plans) {
      return div()
        .p(16)
        .text_color(t.dim)
        .child(this.plansBusy ? "Listing plans…" : this.plansMessage);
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
  /**
   * @param {Theme} t
   * @param {import("./views/types.js").FinishedPlan} p
   */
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
  /**
   * @param {Plan} p
   * @param {Cx} cx
   */
  start(p, cx) {
    const agent = this.target();
    if (!agent || !LOCAL_TERMINAL.test(agent.address)) {
      notify({ title: "Start plan", body: "Select an agent pane on this computer first.", level: "warning" });
      return;
    }
    if (agent.status === "working" || agent.status === "blocked") {
      notify({
        title: "Plan not started",
        body: `That agent is ${agent.status}. Press Start when it has finished.`,
        level: "warning",
      });
      return;
    }
    const address = agent.address;
    const text =
      `Start the plan ${p.path}. Run \`python3 ~/.agents/skills/plan-conveyor/scripts/plans.py guide clarify\` ` +
      "and follow it: ask me the plan's open questions one at a time.";
    cx.spawn(async (_cx) => {
      /** @type {string | null} */
      let failed = null;
      try {
        const r = await exec("hc", ["send", address, text], { timeout: 30_000 });
        if (r.code !== 0) failed = failure(r);
      } catch (e) {
        failed = errorText(e);
      }
      if (failed) notify({ title: "Plan not started", body: failed, level: "warning" });
      else
        notify({
          title: "Plan started",
          body: `${p.title}: sent to ${agent.title || agent.app || address}`,
          level: "success",
        });
    });
  }

  /**
   * @param {Theme} t
   * @param {Plan} p
   */
  plan(t, p) {
    // An in-progress plan's light says whether it can be worked on: solid green when no question is
    // open, a hollow amber ring while it waits for answers, so shape tells them apart too.
    const waiting = p.status === "in-progress" && p.questions > 0;
    const color =
      p.status === "in-progress"
        ? waiting
          ? t.working
          : READY
        : p.status === "planned"
          ? t.accent
          : p.status.startsWith("blocked")
            ? t.blocked
            : t.dim;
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
      .child(
        h_flex()
          .h(18)
          .items_center()
          .child(waiting ? dot.border_2().border_color(color) : dot.bg(color)),
      )
      // A fixed height: the line box of text this size would push the row apart.
      .when(questions.length > 0, (el) =>
        el.child(
          h_flex()
            .h(14)
            .items_center()
            .child(
              div()
                .text_size(17)
                .text_color(t.muted)
                .child(open ? "▾" : "▸"),
            ),
        ),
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
    const head = h_flex()
      .gap(8)
      .items_start()
      .px(14)
      .py(9)
      .hover((s) => s.bg(t.hover))
      .child(label)
      .child(start);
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
        .children(
          questions.map((q, i) =>
            h_flex()
              .id(`q-${p.file}-${i}`)
              .gap(8)
              .items_start()
              .child(div().text_color(t.dim).child("?"))
              .child(div().flex_1().min_w(0).child(q)),
          ),
        ),
    );
  }
}
