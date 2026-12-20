// A shell command laid out by the helper (`shell_layout.py`): one chip per step of a chain, the
// operator that joins it in the gutter, and scripts and messages as blocks of their own.

import { h_flex, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { monoFont } from "./glyphs.js";
import { codeFont, tint } from "./ui.js";

const INLINE_STEPS = 24; // steps and blocks shown until the rest is asked for
const INLINE_ROWS = 6; // and rows of one block
const COLUMN = 18; // px of one step of indentation, and of an operator
const EDGE = 8;

/**
 * A colour picked from the theme.
 * @typedef {(t: import("./types.js").Theme) => import("herdr").HexColour} Paint
 */

/** @type {Record<string, { tag: string, name: string, color: Paint }>} */
export const LANGUAGES = {
  python: { tag: "py", name: "Python", color: (t) => t.ansi3 },
  powershell: { tag: "ps", name: "PowerShell", color: (t) => t.ansi4 },
  bash: { tag: "sh", name: "Bash", color: (t) => t.ansi2 },
};

/** @type {Record<string, Paint>} The colour of each role a token can have. */
const COLOR = {
  cmd: (t) => t.ansi4,
  flag: (t) => t.ansi6,
  var: (t) => t.ansi5,
  str: (t) => t.ansi2,
  num: (t) => t.ansi3,
  kw: (t) => t.ansi1,
  redir: (t) => t.ansi3,
  op: (t) => t.ansi3,
  punct: (t) => t.dim,
  comment: (t) => t.dim,
  text: (t) => t.foreground,
  // Inside a regular expression or a glob: literals, escapes, classes, groups, counts, anchors.
  rx: (t) => t.foreground,
  rxe: (t) => t.ansi6,
  rxc: (t) => t.ansi5,
  rxg: (t) => t.ansi3,
  rxq: (t) => t.ansi1,
  rxa: (t) => t.ansi4,
};

// What joins a step to the one before it.
/** @type {Record<string, { color: Paint, says: string }>} */
const JOINS = {
  "|": { color: (t) => t.ansi6, says: "reads what the step above printed" },
  "|&": { color: (t) => t.ansi6, says: "reads what the step above printed, errors too" },
  "&&": { color: (t) => t.ansi2, says: "runs only if the step above worked" },
  "||": { color: (t) => t.ansi1, says: "runs only if the step above failed" },
};

/**
 * @param {import("./types.js").Theme} t
 * @param {string} lang
 */
export function languageTag(t, lang) {
  const known = LANGUAGES[lang];
  if (!known) return null;
  const color = known.color(t);
  return div()
    .flex_none()
    .px(4)
    .rounded(4)
    .border_1()
    .border_color(tint(color, "80") ?? color)
    .bg(tint(color, "22") ?? t.raised)
    .font_family(codeFont())
    .text_size(10)
    .font_semibold()
    .text_color(color)
    .child(known.tag);
}

// One token. A redirect stands out on its own ground, so it isn't read as part of a word.
/**
 * @param {import("./types.js").Theme} t
 * @param {Piece} piece
 */
function token(t, [role, text]) {
  const color = (COLOR[role] ?? COLOR.text)(t);
  return div()
    .min_w(0)
    .text_color(color)
    .when(role === "cmd" || role === "kw", (el) => el.font_semibold())
    .when(role === "comment", (el) => el.italic())
    .when(role === "redir", (el) =>
      el
        .px(3)
        .rounded(3)
        .bg(tint(color, "22") ?? t.raised),
    )
    .child(text);
}

// A space at the edge of a piece would be dropped: spaces are part of a pattern.
/** @typedef {import("./types.js").Piece} Piece */
/** @param {Piece} piece @returns {Piece} */
const solid = ([role, text]) => [role, text.replaceAll(" ", "\u00a0")];
/** @param {Piece[]} word */
const isPattern = (word) => word.some(([role]) => role.startsWith("rx"));
// A pattern wraps between its pieces, none of which gives way, so a long run of letters is
// cut into pieces of its own.
const PIECE = 32;
/** @param {Piece} piece @returns {Piece[]} */
const cut = ([role, text]) =>
  text.length <= PIECE ? [[role, text]] : text.match(/.{1,32}/g).map((part) => [role, part]);
/**
 * @param {import("./types.js").Theme} t
 * @param {Piece[]} pieces
 */
const patternPieces = (t, pieces) => pieces.flatMap(cut).map((piece) => token(t, solid(piece)).flex_none());

// A pattern as inline code: its pieces in their colours, in a box of its own.
/**
 * @param {import("./types.js").Theme} t
 * @param {Piece[]} pieces
 */
export const codeChip = (t, pieces) =>
  h_flex()
    .flex_wrap()
    .min_w(0)
    .px(4)
    .rounded(4)
    .border_1()
    .border_color(t.border)
    .bg(t.raised)
    .font_family(monoFont())
    .text_size(10.5)
    .children(patternPieces(t, pieces));

// The words of a step, wrapping between words like the text they are.
/**
 * @param {import("./types.js").Theme} t
 * @param {Piece[][]} list
 */
const words = (t, list) =>
  h_flex()
    .flex_wrap()
    .min_w(0)
    .gap_x(6)
    .gap_y(1)
    .children(
      list.map((word) =>
        h_flex()
          .flex_wrap()
          .min_w(0)
          .when(isPattern(word), (el) =>
            el
              .px(3)
              .rounded(3)
              .bg(tint(t.ansi3, "18") ?? t.raised),
          )
          .children(isPattern(word) ? patternPieces(t, word) : word.map((piece) => token(t, piece))),
      ),
    );

// A step at its column; one joined to the step before has the operator in the column left of it.
/**
 * @param {import("./types.js").Theme} t
 * @param {string} key
 * @param {import("./types.js").ScriptStep} line
 */
function step(t, key, line) {
  const join = JOINS[line.op];
  const first = line.words[0]?.[0];
  let body;
  // A string that is only printed labels the output that follows it.
  if (first?.[0] === "echo") body = div().min_w(0).py(1).italic().text_color(t.dim).child(first[1]);
  else if (line.words.length === 1 && line.words[0].length === 1 && first?.[0] === "punct")
    body = div().py(1).text_color(t.dim).child(first[1]);
  else {
    body = h_flex()
      .min_w(0)
      .px(6)
      .py(1)
      .rounded(4)
      .border_1()
      .border_color(t.border)
      .bg(t.raised)
      .child(words(t, line.words));
  }
  const row = h_flex()
    .items_start()
    .min_w(0)
    .pl(EDGE + (line.indent - (join ? 1 : 0)) * COLUMN);
  if (join) {
    row.child(
      h_flex()
        .id(`${key}-op`)
        .w(COLUMN)
        .flex_none()
        .h(19)
        .items_center()
        .font_semibold()
        .text_color(join.color(t))
        .tooltip(`${line.op}  ${join.says}`)
        .child(line.op),
    );
  }
  return row.child(body);
}

// A commit message is prose: its subject, then the rest.
/**
 * @param {import("./types.js").Theme} t
 * @param {string[]} rows
 */
function message(t, rows) {
  const [subject, ...rest] = rows;
  return v_flex()
    .min_w(0)
    .gap(2)
    .child(div().font_semibold().child(subject))
    .children(rest.filter((row) => row.trim()).map((row) => div().text_color(t.muted).child(row)));
}

/**
 * @param {import("./types.js").Theme} t
 * @param {Piece[][]} spans
 */
function code(t, spans) {
  return v_flex()
    .min_w(0)
    .font_family(codeFont())
    .children(
      spans.map((row) =>
        row.length
          ? h_flex()
              .flex_wrap()
              .min_w(0)
              // Spaces are kept as they are written: indentation is part of a script.
              .children(row.map(([role, text]) => token(t, [role, text.replaceAll(" ", " ")])))
          : div().child(" "),
      ),
    );
}

// What opens the rest of something shortened, and closes it again.
/**
 * @param {import("./types.js").Theme} t
 * @param {string} key
 * @param {string} label
 * @param {(cx: import("gpui-kit").Context) => void} onClick
 */
export const toggle = (t, key, label, onClick) =>
  div()
    .id(key)
    .cursor_pointer()
    .text_size(10.5)
    .text_color(t.dim)
    .hover((s) => s.text_color(t.foreground))
    .on_click((_e, cx) => onClick(cx))
    .child(label);

/**
 * @param {import("../main.js").default} panel
 * @param {import("./types.js").Theme} t
 * @param {string} key
 * @param {import("./types.js").ScriptBlock} block
 */
function body(panel, t, key, block) {
  const known = LANGUAGES[block.lang];
  const prose = block.style === "message";
  const color = prose ? t.ansi5 : (known?.color(t) ?? t.dim);
  const box = v_flex()
    .ml(EDGE + block.indent * COLUMN)
    .min_w(0)
    .gap(3)
    .px(8)
    .py(4)
    .border_l(2)
    .border_color(color)
    .bg(tint(color, "0d") ?? t.surface);
  box.child(
    h_flex()
      .gap(5)
      .items_center()
      .text_size(10)
      .text_color(t.dim)
      .when(!!known, (el) => el.child(languageTag(t, block.lang)))
      .child(prose ? "commit message" : known ? `${known.name} script` : "text"),
  );
  const rows = block.body.split("\n");
  const open = panel.isOpen(key, false);
  const shown = open ? rows.length : INLINE_ROWS;
  box.child(prose ? message(t, rows.slice(0, shown)) : code(t, block.spans.slice(0, shown)));
  if (rows.length > INLINE_ROWS) {
    const label = open ? "⌃ fewer" : `⋯ ${rows.length - INLINE_ROWS + block.cut} more lines`;
    box.child(toggle(t, `${key}-more`, label, (cx) => panel.toggle(key, open, cx)));
  }
  // Past what the helper sends, only a window has it.
  if (open && block.cut > 0)
    box.child(
      div().text_size(10.5).text_color(t.dim).child(`${block.cut} lines past these: copy the command for all of it`),
    );
  return box;
}

// The command as steps and blocks, with `buttons` in its top right corner.
/**
 * @param {import("../main.js").default} panel
 * @param {import("./types.js").Theme} t
 * @param {string} key
 * @param {import("./types.js").ScriptLine[]} lines
 * @param {import("gpui-kit").Element[]} buttons
 */
export function scriptView(panel, t, key, lines, buttons) {
  const box = v_flex()
    .id(key)
    .relative()
    .w_full()
    .min_w(0)
    .gap(3)
    .py(6)
    .pr(8 + 22 * buttons.length)
    .rounded(6)
    .bg(t.surface)
    .border_1()
    .border_color(t.border)
    .font_family(codeFont())
    .text_size(11);
  const rest = `${key}-rest`;
  const all = panel.isOpen(rest, false);
  lines.slice(0, all ? lines.length : INLINE_STEPS).forEach((line, i) => {
    box.child("words" in line ? step(t, `${key}-${i}`, line) : body(panel, t, `${key}-${i}`, line));
  });
  if (lines.length > INLINE_STEPS) {
    const label = all ? "⌃ fewer" : `⋯ ${lines.length - INLINE_STEPS} more steps`;
    box.child(
      h_flex()
        .pl(EDGE)
        .child(toggle(t, `${key}-steps`, label, (cx) => panel.toggle(rest, all, cx))),
    );
  }
  return box.child(h_flex().absolute().top(4).right(4).children(buttons));
}
