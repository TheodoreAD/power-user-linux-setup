// The Timeline tab: one card per prompt, newest first, and inside an open card a tree of what the
// agent did, in which every row opens. `panel` is the mod's view, which holds what is open and the
// details already read.

import { h_flex, TextView, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { agents } from "herdr";
import { AFTER_GLYPH, fact, glyph, monoFont } from "./glyphs.js";
import { codeChip, languageTag, scriptView, toggle } from "./script.js";
import { creatureFor, sprig } from "./sprigs.js";
import { headerRows } from "./status.js";
import {
  clock,
  codeFont,
  compact,
  dated,
  duration,
  exactly,
  figure,
  icon,
  iconButton,
  input,
  KIND_ICON,
  kindColor,
  money,
  price,
  stat,
  timeColor,
  tint,
  total,
  valueColor,
  whole,
} from "./ui.js";

/** @typedef {import("../main.js").default} Panel */
/** @typedef {import("./types.js").Theme} Theme */
/** @typedef {import("./types.js").Turn} Turn */
/** @typedef {import("./types.js").Call} Call */
/** @typedef {import("./types.js").FileChange} FileChange */
/** @typedef {import("gpui-kit").Element} Element */
/** @typedef {import("gpui-kit").Context} Cx */
/** @typedef {import("herdr").HexColour} Colour */

// A long list shows its first and last rows, and an open one wherever it is, with `⋯` for the rest.
const HEAD_ROWS = 3;
const TAIL_ROWS = 3;
const FILE_ROWS = 6; // files are in folder order, so there is no newest end to keep
const INLINE_LINES = 14; // lines of an output shown in place; the dialog has the rest
const INLINE_ASKED = 8; // and of what was asked: a script would otherwise bury what it printed
const INLINE_CHARS = 420; // the same for one very long line, which wraps into many
const INLINE_DIFF = 40;
const REPLY_ROWS = 12; // of a reply shown until the rest is asked for
const ROW_CHARS = 100; // about what one row of a reply holds
const SEGMENTS = 20; // of a file's change bar
const FULL_CHANGE = 1000; // lines that fill it
const PATH_CHARS = 46; // of a path in a row, keeping its end
const IDLE_GAP = 120; // seconds between two turns worth saying
const RIBBON_RUNS = 60; // the newest runs of tool calls drawn in one ribbon

// In the order a turn shows them: what was handed off first, as it is the most of a turn's work.
const SECTIONS = [
  { key: "agent", title: "Subagents", icon: "agent", kinds: ["agent"] },
  { key: "shell", title: "Commands", icon: "terminal", kinds: ["shell"] },
  { key: "files", title: "Files", icon: "folder", kinds: ["edit"] },
  { key: "look", title: "Explored", icon: "search", kinds: ["read", "search", "web"] },
  { key: "other", title: "Other", icon: "other", kinds: ["ask", "other"] },
];
/** @param {string} kind */
const sectionOf = (kind) => SECTIONS.find((s) => s.kinds.includes(kind));

/**
 * @param {Panel} panel
 * @param {Theme} t
 */
export function timelineView(panel, t) {
  if (!panel.data) {
    return div()
      .p(16)
      .text_color(t.dim)
      .child(panel.busy ? "Reading the session…" : panel.message);
  }
  const d = panel.data;
  const status = agents().find((a) => a.address === panel.terminal)?.status;
  const list = v_flex()
    .id("session-turns")
    .flex_1()
    .min_h(0)
    .overflow_y_scrollbar()
    .pb(12)
    .children(d.turns.map((turn, i) => turnBlock(panel, t, turn, i, status)));
  if (d.prompts > d.turns.length) {
    list.child(
      h_flex()
        .id("older")
        .mx(12)
        .mt(10)
        .h(26)
        .rounded(8)
        .border_1()
        .border_color(t.border)
        .border_dashed()
        .justify_center()
        .items_center()
        .gap(5)
        .cursor_pointer()
        .hover((s) => s.bg(t.hover))
        .text_size(11.5)
        .text_color(t.dim)
        .on_click((_e, cx) => panel.older(cx))
        .child(icon("unfold", t.dim, 11))
        .child(`${d.prompts - d.turns.length} older`),
    );
  }
  return v_flex()
    .flex_1()
    .min_h(0)
    .child(header(panel, t, d))
    .child(headerRows(t, d))
    .child(list);
}

// The session's state is not shown here: the creature in the window's own title already says it.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {import("./types.js").SessionData} d
 */
function header(panel, t, d) {
  return (
    h_flex()
      .px(12)
      .pt(8)
      .pb(6)
      .gap(8)
      .items_center()
      .child(
        div()
          .flex_1()
          .min_w(0)
          .truncate()
          .font_semibold()
          .child(d.title ?? "Claude Code session"),
      )
      // The timeline stays where it is while the session is read again; only this mark says so.
      .when(panel.problem !== null, (el) =>
        el.child(
          h_flex()
            .id("read-problem")
            .flex_none()
            .tooltip(`Could not read the session just now: ${panel.problem}`)
            .child(icon("cross", t.dim, 11)),
        ),
      )
      .when(panel.reading && panel.problem === null, (el) =>
        el.child(
          h_flex()
            .id("reading")
            .flex_none()
            .tooltip("Reading the session…")
            .child(icon("running", t.dim, 11)),
        ),
      )
      .child(iconButton("unfold-all", "unfold", "Open every turn", t, (cx) => panel.all(true, cx)))
      .child(iconButton("fold-all", "fold", "Close every turn", t, (cx) => panel.all(false, cx)))
  );
}

// The creature a turn's cost picks, saying on hover what it stands for.
/** @param {Turn} turn */
function spentCreature(turn) {
  const k = turn.tokens;
  const cached = input(k) ? Math.round((100 * k.read) / input(k)) : 0;
  const tip = `${money(turn.usd)} at list prices: ${creatureFor(turn.usd).name}. ${compact(input(k))} tokens read, ${cached}% of them from the cache, ${compact(k.out)} written`;
  return h_flex().id(`creature-${turn.id}`).flex_none().tooltip(tip).child(sprig(turn.usd));
}

// What separates a turn from the one before it, and says what it was: its creature, when it began,
// what it cost, what it did, and how long nothing happened before it.
/**
 * @param {Panel} _panel
 * @param {Theme} t
 * @param {Turn} turn
 * @param {Turn | undefined} older
 * @param {boolean} running
 */
function delimiter(_panel, t, turn, older, running) {
  const idle = older?.start != null && turn.start != null ? turn.start - (older.start + (older.seconds ?? 0)) : 0;
  return h_flex()
    .px(14)
    .pt(10)
    .pb(4)
    .gap_x(9)
    .gap_y(3)
    .flex_wrap()
    .items_center()
    .font_family(monoFont())
    .text_size(10.5)
    .text_color(valueColor(t))
    .child(spentCreature(turn))
    .when(turn.start != null, (el) =>
      el.child(div().id(`when-${turn.id}`).flex_none().tooltip(exactly(turn.start)).child(dated(turn.start))),
    )
    .when(turn.usd > 0, (el) => el.child(price(t, turn.usd)))
    .children(turnStats(t, turn, running))
    .child(div().flex_1().min_w(12).h(1).bg(t.border))
    .when(idle >= IDLE_GAP, (el) =>
      el.child(
        fact(
          `idle-${turn.id}`,
          "idle",
          figure(duration(idle), valueColor(t)),
          "Quiet since the turn before",
          valueColor(t),
          timeColor(t),
        ),
      ),
    );
}

/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Turn} turn
 * @param {number} index
 * @param {import("herdr").Status | undefined} status
 */
function turnBlock(panel, t, turn, index, status) {
  const open = panel.isOpen(turn.id, index === 0);
  const running = index === 0 && status === "working";
  const older = panel.data.turns[index + 1];
  const head = v_flex()
    .id(`turn-${turn.id}`)
    .gap(6)
    .px(10)
    .pt(8)
    .pb(open && turn.reply ? 4 : 8)
    .cursor_pointer()
    .when(!open, (el) => el.hover((s) => s.bg(t.hover)))
    .on_click((_e, cx) => panel.toggle(turn.id, open, cx))
    .child(
      h_flex()
        .gap(6)
        .items_start()
        .child(
          h_flex()
            .h(19)
            .items_center()
            .child(icon(open ? "down-chevron" : "right", t.dim, 11)),
        )
        .child(
          div()
            .flex_1()
            .min_w(0)
            .font_medium()
            .when(!open, (el) => el.truncate())
            .child(open ? turn.full : turn.prompt),
        ),
    );
  const card = v_flex()
    .id(`card-${turn.id}`)
    .mx(10)
    .rounded(10)
    .border_1()
    .border_color(running ? t.working : t.border)
    .bg(t.background)
    .overflow_hidden()
    .child(head);
  // Prompt and reply read as one exchange; the line under them opens what was done.
  if (open && turn.reply) card.child(replied(panel, t, turn));
  if (turn.calls.length) {
    card.child(div().w_full().h(1).bg(t.border));
    // The ribbon has a band of its own, from edge to edge.
    card.child(
      div()
        .w_full()
        .pl(27)
        .pr(10)
        .py(7)
        .bg(t.raised)
        .when(open, (el) => el.border_b(1).border_color(t.border))
        .child(ribbon(panel, t, turn)),
    );
    if (open) card.child(tree(panel, t, turn));
  }
  return v_flex()
    .id(`turn-box-${turn.id}`)
    .flex_none()
    .child(delimiter(panel, t, turn, older, running))
    .child(card);
}

// The start of a long reply: its lines until they would fill REPLY_ROWS rows of the panel, or null
// when all of it is hardly more than that.
/** @param {string} text */
function clipped(text) {
  const lines = text.split("\n");
  /** @param {string} line */
  const tall = (line) => Math.max(1, Math.ceil(line.length / ROW_CHARS));
  if (lines.reduce((rows, line) => rows + tall(line), 0) <= REPLY_ROWS + 3) return null;
  const kept = [];
  let room = REPLY_ROWS;
  for (const line of lines) {
    if (room <= 0) break;
    kept.push(tall(line) > room ? `${line.slice(0, room * ROW_CHARS)}…` : line);
    room -= tall(line);
  }
  let start = kept.join("\n").trimEnd();
  // A code block cut in two is closed, or it would swallow what follows.
  if ((start.match(/^\s*```/gm) ?? []).length % 2) start += "\n```";
  return { start, hidden: lines.length - kept.length };
}

// The last reply, set as the prompt is, with its own mark where the prompt has its chevron.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Turn} turn
 */
function replied(panel, t, turn) {
  const key = `${turn.id}:reply`;
  const long = clipped(turn.reply);
  const open = !long || panel.isOpen(key, false);
  const said = [markdown(open ? `reply-${turn.id}` : `reply-start-${turn.id}`, open ? turn.reply : long.start)];
  if (long) {
    const label = open ? "fewer" : long.hidden ? `${long.hidden} more lines` : "the rest";
    said.push(ellipsis(t, `clip-${turn.id}`, open ? "⌃" : "⋯", label, (cx) => panel.toggle(key, open, cx)).pl(0));
  }
  return h_flex()
    .id(`reply-box-${turn.id}`)
    .px(10)
    .pb(8)
    .gap(6)
    .items_start()
    .child(
      h_flex()
        .h(19)
        .flex_none()
        .items_center()
        .child(icon("reply", t.dim, 11)),
    )
    .child(
      v_flex()
        .flex_1()
        .min_w(0)
        .text_size(12.5)
        .children(said)
        .children(earlier(panel, t, turn)),
    );
}

/**
 * @param {Theme} t
 * @param {Turn} turn
 * @param {boolean} running
 */
function turnStats(t, turn, running) {
  /** @param {string} kind */
  const count = (kind) => turn.calls.filter((c) => c.kind === kind).length;
  const commands = count("shell");
  const subagents = count("agent");
  // A failed command is shown beside the count of commands it is part of; a failed edit or read has no
  // such neighbour, so those stay together further on.
  const failedCommands = turn.calls.filter((c) => c.failed && c.kind === "shell").length;
  const failedOthers = turn.calls.filter((c) => c.failed && c.kind !== "shell").length;
  const added = turn.files.reduce((n, f) => n + f.added, 0);
  const removed = turn.files.reduce((n, f) => n + f.removed, 0);
  const k = turn.tokens;
  const value = valueColor(t);
  /** @type {Element[]} */
  const stats = [];
  if (turn.seconds != null) {
    stats.push(
      fact(
        `t-time-${turn.id}`,
        running ? "working" : "time",
        figure(duration(turn.seconds), value),
        running ? "Working" : "How long it took",
        value,
        running ? t.working : timeColor(t),
      ),
    );
  }
  if (subagents)
    stats.push(fact(`t-agent-${turn.id}`, "agent", String(subagents), "Subagents", value, kindColor(t, "agent")));
  if (commands)
    stats.push(fact(`t-cmd-${turn.id}`, "terminal", String(commands), "Commands", value, kindColor(t, "shell")));
  if (failedCommands) {
    stats.push(
      fact(
        `t-cmdfail-${turn.id}`,
        "failed",
        String(failedCommands),
        "Commands that failed, of those counted",
        value,
        t.ansi1,
      ),
    );
  }
  if (turn.files.length) {
    stats.push(
      h_flex()
        .id(`t-files-${turn.id}`)
        .gap(AFTER_GLYPH)
        .items_center()
        .tooltip("Files changed, lines added and removed")
        .child(glyph("edit", kindColor(t, "edit")))
        .child(div().text_color(value).child(String(turn.files.length)))
        .child(
          div()
            .pl(3)
            .child(lineCounts(t, added, removed)),
        ),
    );
  }
  if (failedOthers) {
    stats.push(fact(`t-fail-${turn.id}`, "failed", String(failedOthers), "Other calls that failed", value, t.ansi1));
  }
  if (total(k) > 0) {
    const tip = `Tokens: ${compact(k.read)} cache read, ${compact(k.write)} cache write, ${compact(k.in)} new, ${compact(k.out)} out`;
    const by = total(turn.agent_tokens) > 0 ? `; ${compact(total(turn.agent_tokens))} of them by subagents` : "";
    stats.push(
      h_flex()
        .id(`t-tokens-${turn.id}`)
        .gap(3)
        .items_center()
        .tooltip(tip + by)
        .child(glyph("up", t.dim, 10))
        .child(figure(whole(input(k)), value))
        .child(div().w(4))
        .child(glyph("down", t.dim, 10))
        .child(figure(whole(k.out), value)),
    );
  }
  return stats;
}

// The shape of a turn's work: one segment per run of calls of the same kind, wider for longer
// runs. A click opens the run's first call.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Turn} turn
 */
function ribbon(panel, t, turn) {
  /** @type {{ kind: import("./types.js").Kind, failed: boolean, calls: Call[] }[]} */
  const runs = [];
  for (const call of turn.calls) {
    const last = runs[runs.length - 1];
    if (last && last.kind === call.kind && last.failed === call.failed) last.calls.push(call);
    else runs.push({ kind: call.kind, failed: call.failed, calls: [call] });
  }
  return h_flex()
    .flex_wrap()
    .gap(2)
    .children(
      runs.slice(-RIBBON_RUNS).map((run, i) =>
        div()
          .id(`run-${turn.id}-${i}`)
          .flex_none()
          .h(10)
          .w(Math.min(64, 8 + 5 * (run.calls.length - 1)))
          .rounded(2)
          .bg(run.failed ? t.ansi1 : kindColor(t, run.kind))
          .cursor_pointer()
          .tooltip(
            run.calls.length > 1
              ? `${run.calls.length} × ${run.calls[0].tool}${run.failed ? ", failed" : ""}`
              : `${run.calls[0].tool}: ${run.calls[0].desc || run.calls[0].label}`,
          )
          .on_click((_e, cx) => {
            cx.stop_propagation();
            const call = run.calls[0];
            panel.reveal(turn, sectionOf(call.kind).key, call, cx);
          }),
      ),
    );
}

// A line of the explorer: a chevron when it opens, an icon, what it is, and what trails it.
/**
 * @param {string} key
 * @param {Theme} t
 * @param {object} spec
 * @param {boolean | null} [spec.open] Null when the row does not open.
 * @param {string} spec.name The icon.
 * @param {Colour} spec.color
 * @param {Element} spec.main
 * @param {Element[]} [spec.trailing]
 * @param {(cx: Cx) => void} [spec.onClick]
 */
function row(key, t, { open = null, name, color, main, trailing = [], onClick }) {
  return (
    h_flex()
      .id(key)
      .min_h(23)
      .px(4)
      .py(1)
      .gap(6)
      .items_start()
      .min_w(0)
      .rounded(5)
      .when(!!onClick, (el) =>
        el
          .cursor_pointer()
          .hover((s) => s.bg(t.hover))
          .on_click((_e, cx) => onClick(cx)),
      )
      .child(
        h_flex()
          .w(10)
          .h(21)
          .flex_none()
          .items_center()
          .when(open !== null, (el) => el.child(icon(open ? "down-chevron" : "right", t.dim, 10))),
      )
      .child(
        h_flex()
          .h(21)
          .flex_none()
          .items_center()
          .child(icon(name, color, 12)),
      )
      // Not centered: what takes several lines starts level with the icon, so its first line's middle is
      // the icon's. A line is 19px, and the py makes that middle the middle of the 21px beside it.
      .child(h_flex().flex_1().min_w(0).min_h(21).py(1).gap(6).items_start().child(main))
      .children(trailing.map((each) => h_flex().h(21).flex_none().items_center().child(each)))
  );
}

// Indented under a guide line, the way a file tree draws depth.
/**
 * @param {Theme} t
 * @param {Element[]} children
 */
const branch = (t, children) => v_flex().ml(9).pl(7).border_l(1).border_color(t.border).min_w(0).children(children);

/**
 * @param {Theme} t
 * @param {string | number} text
 */
const badge = (t, text) =>
  div().flex_none().px(5).rounded(7).bg(t.raised).text_size(10.5).text_color(t.muted).child(String(text));

/**
 * @param {string} key
 * @param {string} text
 */
const markdown = (key, text) =>
  div()
    .id(key)
    .py(2)
    .min_w(0)
    .child(TextView.markdown(`md-${key}`, text).w_full().min_w(0).scrollable(false).selectable(true));

// What was said in the turn before its last reply, folded under it, newest first.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Turn} turn
 */
function earlier(panel, t, turn) {
  const said = turn.earlier ?? [];
  if (!said.length) return [];
  const key = `${turn.id}:earlier`;
  const open = panel.isOpen(key, false);
  const count = said.length === 1 ? "1 earlier reply" : `${said.length} earlier replies`;
  const nodes = [ellipsis(t, `more-${key}`, open ? "⌃" : "⋯", count, (cx) => panel.toggle(key, open, cx)).pl(0)];
  if (open) {
    said.forEach((reply, i) => {
      nodes.push(
        v_flex()
          .id(`said-${turn.id}-${i}`)
          .min_w(0)
          .pl(8)
          .border_l(1)
          .border_color(t.border)
          .text_color(t.muted)
          .child(div().text_size(10.5).text_color(t.dim).child(clock(reply.at)))
          .child(markdown(`said-${turn.id}-${i}-text`, reply.text)),
      );
    });
  }
  return nodes;
}

/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Turn} turn
 */
function tree(panel, t, turn) {
  const body = v_flex().px(8).pt(2).pb(6).text_size(12).min_w(0);
  for (const section of SECTIONS) {
    let calls = turn.calls.filter((c) => section.kinds.includes(c.kind));
    // A file that was changed has its row from the turn's file list; only failed edits need one here.
    if (section.key === "files") calls = calls.filter((c) => c.failed);
    const count = section.key === "files" ? turn.files.length + calls.length : calls.length;
    if (!count) continue;
    const key = `${turn.id}:${section.key}`;
    const open = panel.isOpen(key, true);
    body.child(
      row(`sec-${key}`, t, {
        open,
        name: section.icon,
        color: kindColor(t, section.kinds[0]),
        main: h_flex().gap(6).items_center().child(div().font_medium().child(section.title)).child(badge(t, count)),
        onClick: (cx) => panel.toggle(key, open, cx),
      }),
    );
    if (!open) continue;
    const allKey = `${turn.id}:all-${section.key}`;
    if (section.key === "files") {
      const files = [...turn.files].sort(
        (a, b) => folderOf(a.path).localeCompare(folderOf(b.path)) || a.path.localeCompare(b.path),
      );
      const keep = visible(files, FILE_ROWS, 0, (f) => panel.isOpen(`${turn.id}:file:${f.path}`, false));
      const all = panel.isOpen(allKey, false);
      const nodes = [
        ...folders(
          panel,
          t,
          turn,
          files.filter((_f, i) => all || keep[i]),
        ),
        ...calls.map((c) => callNode(panel, t, c)),
      ];
      const hidden = keep.filter((k) => !k).length;
      if (hidden) nodes.push(all ? fewer(panel, t, allKey) : more(panel, t, allKey, 0, hidden));
      body.child(branch(t, nodes));
      continue;
    }
    body.child(
      branch(
        t,
        truncated(panel, t, allKey, calls, (c) => callNode(panel, t, c)),
      ),
    );
  }
  return body;
}

// Which rows a shortened list keeps. A gap of a single row is kept too: its `⋯` would take as much
// room as the row.
/**
 * @template T
 * @param {T[]} items
 * @param {number} head
 * @param {number} tail
 * @param {(item: T) => boolean} isOpen
 */
function visible(items, head, tail, isOpen) {
  const keep = items.map((item, i) => i < head || i >= items.length - tail || isOpen(item));
  return keep.map((kept, i) => kept || (keep[i - 1] !== false && keep[i + 1] !== false));
}

/**
 * @param {Theme} t
 * @param {string} key
 * @param {string} mark
 * @param {string} label
 * @param {(cx: Cx) => void} onClick
 */
function ellipsis(t, key, mark, label, onClick) {
  return h_flex()
    .id(key)
    .h(18)
    .pl(20)
    .gap(6)
    .items_center()
    .rounded(5)
    .cursor_pointer()
    .hover((s) => s.bg(t.hover))
    .text_size(11)
    .text_color(t.dim)
    .on_click((_e, cx) => onClick(cx))
    .child(mark)
    .child(label);
}

/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {string} allKey
 * @param {number} n
 * @param {number} hidden
 */
const more = (panel, t, allKey, n, hidden) =>
  ellipsis(t, `more-${allKey}-${n}`, "⋯", `${hidden} more`, (cx) => panel.toggle(allKey, false, cx));
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {string} allKey
 */
const fewer = (panel, t, allKey) => ellipsis(t, `less-${allKey}`, "⌃", "fewer", (cx) => panel.toggle(allKey, true, cx));

// The rows of a list of calls: all of them once asked for, else its two ends and what is open.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {string} allKey
 * @param {Call[]} calls
 * @param {(call: Call) => Element} draw
 */
function truncated(panel, t, allKey, calls, draw) {
  const keep = visible(calls, HEAD_ROWS, TAIL_ROWS, (call) => panel.isOpen(call.id, false));
  const all = panel.isOpen(allKey, false);
  /** @type {Element[]} */
  const nodes = [];
  let hidden = 0;
  let gaps = 0;
  const close = () => {
    if (hidden) nodes.push(more(panel, t, allKey, gaps++, hidden));
    hidden = 0;
  };
  calls.forEach((call, i) => {
    if (all || keep[i]) {
      close();
      nodes.push(draw(call));
    } else hidden += 1;
  });
  close();
  if (all && keep.includes(false)) nodes.push(fewer(panel, t, allKey));
  return nodes;
}

/** @param {string} path */
const folderOf = (path) => path.slice(0, Math.max(0, path.lastIndexOf("/")));

// These changed files under their folders.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Turn} turn
 * @param {FileChange[]} shown
 */
function folders(panel, t, turn, shown) {
  /** @type {Map<string, (FileChange & { name: string })[]>} */
  const grouped = new Map();
  for (const f of shown) {
    const folder = folderOf(f.path);
    if (!grouped.has(folder)) grouped.set(folder, []);
    grouped.get(folder).push({ ...f, name: f.path.slice(f.path.lastIndexOf("/") + 1) });
  }
  /** @type {Element[]} */
  const nodes = [];
  for (const [folder, files] of grouped) {
    const rows = files.map((f) => fileNode(panel, t, turn, f));
    if (!folder) {
      nodes.push(...rows);
      continue;
    }
    const key = `${turn.id}:dir:${folder}`;
    const open = panel.isOpen(key, true);
    nodes.push(
      row(`dir-${key}`, t, {
        open,
        name: "folder",
        color: t.dim,
        // Cut from the left: the end of a path says more than its start.
        main: div()
          .flex_1()
          .min_w(0)
          .truncate()
          .text_color(t.muted)
          .child(folder.length > 48 ? `…${folder.slice(-47)}` : folder),
        onClick: (cx) => panel.toggle(key, open, cx),
      }),
    );
    if (open) nodes.push(branch(t, rows));
  }
  return nodes;
}

// Lines added and removed; a side with none says nothing.
/**
 * @param {Theme} t
 * @param {number} added
 * @param {number} removed
 */
function lineCounts(t, added, removed) {
  return h_flex()
    .flex_none()
    .gap(4)
    .font_family(monoFont())
    .when(added > 0, (el) => el.child(div().text_color(t.ansi2).child(`+${added}`)))
    .when(removed > 0, (el) => el.child(div().text_color(t.ansi1).child(`−${removed}`)));
}

// How large a change is, on one scale for every file: every segment is filled at FULL_CHANGE lines.
// The count grows with lines to the power 0.4, so 1, 10, 100 and 1000 lines all look different; the
// green and red segments are the shares of added and removed lines.
/**
 * @param {Theme} t
 * @param {string} key
 * @param {number} added
 * @param {number} removed
 */
function changeBar(t, key, added, removed) {
  const lines = added + removed;
  const sides = Number(added > 0) + Number(removed > 0);
  const filled = lines ? Math.max(sides, Math.round(SEGMENTS * Math.min(1, lines / FULL_CHANGE) ** 0.4)) : 0;
  const red = removed ? Math.min(filled - Number(added > 0), Math.max(1, Math.round((filled * removed) / lines))) : 0;
  const green = filled - red;
  return h_flex()
    .id(key)
    .flex_none()
    .gap(1)
    .items_center()
    .tooltip(`${added} added, ${removed} removed`)
    .children(
      Array.from({ length: SEGMENTS }, (_v, i) =>
        div()
          .flex_none()
          .w(2)
          .h(8)
          .bg(i < green ? t.ansi2 : i < filled ? t.ansi1 : t.border),
      ),
    );
}

/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Turn} turn
 * @param {FileChange & { name: string }} f
 */
function fileNode(panel, t, turn, f) {
  const key = `${turn.id}:file:${f.path}`;
  const open = panel.isOpen(key, false);
  const calls = turn.calls.filter((c) => f.calls.includes(c.id));
  const node = v_flex()
    .id(`file-${key}`)
    .min_w(0)
    .child(
      row(`file-row-${key}`, t, {
        open,
        name: "file",
        color: t.muted,
        main: div().flex_1().min_w(0).truncate().child(f.name),
        trailing: [lineCounts(t, f.added, f.removed), changeBar(t, `bar-${key}`, f.added, f.removed)],
        onClick: (cx) => panel.openCalls(key, open, calls, cx),
      }),
    );
  if (open)
    node.child(
      branch(
        t,
        calls.map((c) => diff(panel, t, c)),
      ),
    );
  return node;
}

// A path as inline code on a ground of its own, cut from the left: its end says the most.
/**
 * @param {Theme} t
 * @param {string} path
 */
function pathChip(t, path) {
  const color = t.ansi4;
  return div()
    .flex_none()
    .px(5)
    .rounded(4)
    .border_1()
    .border_color(tint(color, "55") ?? t.border)
    .bg(tint(color, "24") ?? t.raised)
    .font_family(monoFont())
    .text_size(10.5)
    .child(path.length > PATH_CHARS ? `…${path.slice(1 - PATH_CHARS)}` : path);
}

// What a look at the project was at: a path, or a pattern and where it was searched for.
/**
 * @param {Theme} t
 * @param {Call} call
 * @param {boolean} failed
 */
function looked(t, call, failed) {
  const [pattern, where] = call.label.split("  in ");
  /** @type {Element[]} */
  const nodes = [];
  if (call.kind === "search") {
    const pieces = call.spans ?? [["rx", pattern]];
    nodes.push(codeChip(t, pieces));
    if (where)
      nodes.push(
        h_flex().flex_none().gap(6).items_center().child(div().text_color(t.dim).child("in")).child(pathChip(t, where)),
      );
  } else if (call.kind === "read" || /^https?:/.test(call.label)) nodes.push(pathChip(t, call.label));
  else nodes.push(div().min_w(0).truncate().text_color(t.muted).child(call.label));
  // A long pattern takes more lines, and pushes where it looked onto the next.
  return h_flex()
    .flex_1()
    .min_w(0)
    .flex_wrap()
    .gap(6)
    .items_center()
    .when(failed, (el) => el.text_color(t.ansi1))
    .children(nodes);
}

/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Call} call
 */
function callNode(panel, t, call) {
  const open = panel.isOpen(call.id, false);
  const failed = call.failed;
  const look = sectionOf(call.kind).key === "look";
  const main = look ? looked(t, call, failed) : h_flex().flex_1().min_w(0).gap(6).items_center();
  if (call.program) {
    main.child(
      div()
        .flex_none()
        .px(4)
        .rounded(4)
        .bg(t.raised)
        .font_family(codeFont())
        .text_size(10.5)
        .text_color(kindColor(t, call.kind))
        .child(call.program),
    );
  }
  if (!look)
    main.child(
      div()
        .flex_1()
        .min_w(0)
        .truncate()
        .text_color(failed ? t.ansi1 : t.muted)
        .child(call.desc || call.label),
    );
  /** @type {Element[]} */
  const trailing = [];
  for (const lang of call.runs ?? []) trailing.push(languageTag(t, lang));
  if (call.agent?.model) trailing.push(badge(t, call.agent.model));
  if (!call.done) trailing.push(icon("running", t.working, 11));
  if (failed) trailing.push(icon("cross", t.ansi1, 11));
  const node = v_flex()
    .id(`call-${call.id}`)
    .min_w(0)
    .child(
      row(`call-row-${call.id}`, t, {
        open,
        name: KIND_ICON[call.kind],
        color: failed ? t.ansi1 : kindColor(t, call.kind),
        main,
        trailing,
        onClick: (cx) => panel.openCalls(call.id, open, [call], cx),
      }),
    );
  if (open) node.child(call.agent ? subagent(panel, t, call) : detail(panel, t, call));
  return node;
}

/**
 * @param {Theme} t
 * @param {string} text
 */
const waiting = (t, text) => div().py(4).pl(16).text_color(t.dim).child(text);

// A monospace block with its buttons in the top right corner.
/**
 * @param {Theme} t
 * @param {string} key
 * @param {string} text
 * @param {Colour} color
 * @param {Element[]} [buttons]
 */
function codeBlock(t, key, text, color, buttons = []) {
  return div()
    .id(key)
    .relative()
    .w_full()
    .min_w(0)
    .p(8)
    .pr(8 + 22 * buttons.length)
    .rounded(6)
    .bg(t.surface)
    .border_1()
    .border_color(t.border)
    .font_family(codeFont())
    .text_size(11)
    .text_color(color)
    .child(text)
    .when(buttons.length > 0, (el) => el.child(h_flex().absolute().top(4).right(4).children(buttons)));
}

// What was asked, as text: its start, and all of it once asked for.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {string} key
 * @param {string} text
 * @param {Colour} color
 * @param {Element[]} buttons
 */
function asked(panel, t, key, text, color, buttons) {
  const lines = text.split("\n");
  let start = lines.slice(0, INLINE_ASKED).join("\n");
  if (start.length > INLINE_CHARS) start = `${start.slice(0, INLINE_CHARS)}…`;
  const open = panel.isOpen(`${key}:all`, false);
  const box = v_flex()
    .gap(2)
    .min_w(0)
    .child(codeBlock(t, key, open ? text : start, color, buttons));
  if (start !== text) {
    const more = lines.length > INLINE_ASKED ? `⋯ ${lines.length - INLINE_ASKED} more lines` : "⋯ all of it";
    box.child(toggle(t, `${key}-more`, open ? "⌃ fewer" : more, (cx) => panel.toggle(`${key}:all`, open, cx)));
  }
  return box;
}

// A call opened in place: what was asked for and what came back.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Call} call
 */
function detail(panel, t, call) {
  const found = panel.details.get(call.id);
  if (!found?.data) return waiting(t, found?.message ?? "Reading…");
  const d = found.data;
  if (d.diff)
    return v_flex()
      .min_w(0)
      .child(diff(panel, t, call))
      .when(d.failed && !!d.output, (el) => el.child(codeBlock(t, `err-${call.id}`, d.output, t.ansi1)));
  const lines = d.output.split("\n");
  const open = () => iconButton(`big-${call.id}`, "open", "Open in a window", t, () => panel.view_call(call));
  const box = v_flex().gap(4).pl(16).pt(2).pb(6).min_w(0);
  if (d.input) {
    const buttons = [copyButton(panel, t, `in-${call.id}`, "Copy", d.input)];
    if (!d.output) buttons.push(open()); // else the output's block has it
    // A shell command is drawn as its steps; anything else, as the text it is.
    box.child(
      d.script?.length
        ? scriptView(panel, t, `ask-${call.id}`, d.script, buttons)
        : asked(panel, t, `ask-${call.id}`, d.input, t.foreground, buttons),
    );
  }
  if (d.output) {
    const shown = lines.slice(0, INLINE_LINES).join("\n");
    box.child(
      codeBlock(t, `got-${call.id}`, shown, d.failed ? t.ansi1 : t.muted, [
        copyButton(panel, t, `out-${call.id}`, "Copy the output", d.output),
        open(),
      ]),
    );
  } else
    box.child(
      div()
        .text_color(t.dim)
        .text_size(11)
        .child(d.done ? "No output" : "Still running"),
    );
  if (lines.length > INLINE_LINES) {
    box.child(
      row(`rest-${call.id}`, t, {
        name: "open",
        color: t.dim,
        main: div()
          .text_color(t.dim)
          .child(`${d.lines - INLINE_LINES} more lines`),
        onClick: () => panel.view_call(call),
      }),
    );
  }
  return box;
}

// A subagent opened: how long it took and what it used, what it was asked, its own calls, each
// opening like any other, and what it reported.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Call} call
 */
function subagent(panel, t, call) {
  const a = call.agent;
  const found = panel.details.get(call.id);
  const d = found?.data;
  const box = v_flex().gap(4).pl(16).pt(2).pb(6).min_w(0);
  const facts = h_flex().flex_wrap().gap(10).text_size(11);
  if (a.type)
    facts.child(stat(`a-type-${call.id}`, "agent", a.type, "Kind of subagent", t.muted, kindColor(t, "agent")));
  if (a.seconds != null)
    facts.child(
      stat(
        `a-time-${call.id}`,
        call.done ? "clock" : "running",
        figure(duration(a.seconds), t.muted),
        call.done ? "How long it took" : "Working",
        t.muted,
        call.done ? timeColor(t) : t.working,
      ),
    );
  facts.child(
    stat(`a-calls-${call.id}`, "terminal", String(a.calls.length + a.earlier), "Calls it made", t.muted, t.dim),
  );
  if (total(a.tokens) > 0) {
    facts.child(stat(`a-in-${call.id}`, "up", compact(input(a.tokens)), "Tokens read", t.muted, t.dim));
    facts.child(stat(`a-out-${call.id}`, "down", compact(a.tokens.out), "Tokens written", t.muted, t.dim));
  }
  box.child(facts);
  if (!d)
    return box.child(
      div()
        .text_color(t.dim)
        .child(found?.message ?? "Reading…"),
    );
  box.child(
    asked(panel, t, `ask-${call.id}`, d.input, t.muted, [
      copyButton(panel, t, `in-${call.id}`, "Copy what it was asked", d.input),
    ]),
  );
  if (a.calls.length) {
    if (a.earlier) box.child(div().text_color(t.dim).text_size(11).child(`${a.earlier} earlier calls not shown`));
    box.child(
      branch(
        t,
        truncated(panel, t, `${call.id}:calls`, a.calls, (c) => callNode(panel, t, c)),
      ),
    );
  }
  if (!d.output)
    return box.child(
      div()
        .text_color(t.dim)
        .text_size(11)
        .child(call.done ? "No report" : "Still working"),
    );
  return box.child(
    v_flex()
      .id(`report-${call.id}`)
      .min_w(0)
      .px(8)
      .py(4)
      .border_l(2)
      .border_color(kindColor(t, "agent"))
      .bg(tint(kindColor(t, "agent"), "0d") ?? t.surface)
      .child(
        h_flex()
          .gap(4)
          .items_center()
          .text_size(10)
          .text_color(t.dim)
          .child(icon("reply", t.dim, 11))
          .child("report")
          .child(div().flex_1())
          .child(copyButton(panel, t, `out-${call.id}`, "Copy the report", d.output)),
      )
      .child(TextView.markdown(`md-${call.id}`, d.output).w_full().min_w(0).scrollable(false).selectable(true)),
  );
}

/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {string} key
 * @param {string} tooltip
 * @param {string} text
 */
function copyButton(panel, t, key, tooltip, text) {
  const done = panel.copied === key;
  return iconButton(`copy-${key}`, done ? "check" : "copy", done ? "Copied" : tooltip, t, (cx) =>
    panel.copy(key, text, cx),
  );
}

// One edit's changed lines.
/**
 * @param {Panel} panel
 * @param {Theme} t
 * @param {Call} call
 */
function diff(panel, t, call) {
  const found = panel.details.get(call.id);
  if (!found?.data) return waiting(t, found?.message ?? "Reading…");
  const rows = found.data.diff ?? [];
  const shown = rows.slice(0, INLINE_DIFF);
  const box = v_flex()
    .id(`diff-${call.id}`)
    .my(2)
    .py(3)
    .min_w(0)
    .rounded(6)
    .bg(t.surface)
    .border_1()
    .border_color(t.border)
    .font_family(codeFont())
    .text_size(11);
  for (const [i, [sign, text]] of shown.entries()) {
    const color = sign === "+" ? t.ansi2 : sign === "-" ? t.ansi1 : t.dim;
    const back = sign === "+" || sign === "-" ? tint(color, "18") : null;
    box.child(
      h_flex()
        .id(`d-${call.id}-${i}`)
        .px(6)
        .gap(6)
        .items_start()
        .when(!!back, (el) => el.bg(back))
        .child(
          div()
            .w(7)
            .flex_none()
            .text_color(color)
            .child(sign === "@" ? "⋯" : sign),
        )
        .child(
          div()
            .flex_1()
            .min_w(0)
            .text_color(sign === " " ? t.muted : t.foreground)
            .child(text || " "),
        ),
    );
  }
  if (rows.length > shown.length) {
    box.child(
      row(`diff-rest-${call.id}`, t, {
        name: "open",
        color: t.dim,
        main: div()
          .text_color(t.dim)
          .child(`${rows.length - shown.length} more lines`),
        onClick: () => panel.view_call(call),
      }),
    );
  }
  return box;
}
