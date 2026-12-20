// One call in a dialog, with as much of its output as the helper gives: scrollable, selectable,
// copyable. Opened from a call's row in the timeline.

import { Editor, EditorState, h_flex, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { closeOverlay, theme } from "herdr";
import { answer, codeFont, errorText, helper, icon, iconButton, KIND_ICON, kindColor } from "./ui.js";

/** @typedef {{ session: string, call: string, title?: string, overlay: string }} CallProps */

/**
 * What the window draws from: filled in once the helper has answered.
 * @typedef {object} CallWin
 * @property {CallProps} props
 * @property {import("gpui-base").EditorState | null} state
 * @property {import("./types.js").CallDetail | null} detail
 * @property {string} text
 * @property {string} message
 * @property {boolean} copied
 */

// What the dialog's one editor holds: the request, then what came back.
/** @param {import("./types.js").CallDetail} d */
function whole(d) {
  const asked = d.diff ? d.diff.map(([sign, text]) => (sign === "@" ? "⋯" : `${sign} ${text}`)).join("\n") : d.input;
  const prompt = d.kind === "shell" ? `$ ${asked}` : asked;
  return d.output ? `${prompt}\n\n${"─".repeat(40)}\n\n${d.output}\n` : `${prompt}\n`;
}

// Starts reading the call and returns what the window draws from.
/**
 * @param {CallProps} given
 * @param {import("gpui-kit").AsyncContext} cx
 * @returns {CallWin}
 */
export function openCallWindow(given, cx) {
  /** @type {CallWin} */
  const win = { props: given, state: null, detail: null, text: "", message: "Reading…", copied: false };
  cx.spawn(async (cx) => {
    /** @type {import("./types.js").Answer<{ calls?: import("./types.js").CallDetail[] }>} */
    let result;
    try {
      result = answer(await helper("call", "--id", given.session, "--call", given.call, "--full"));
    } catch (e) {
      result = { message: errorText(e) };
    }
    const d = result.data?.calls?.[0];
    if (d) {
      win.detail = d;
      win.text = whole(d);
      const t = theme();
      win.state = EditorState.new({
        language: d.diff ? "diff" : "bash",
        readonly: true,
        value: win.text,
        font_family: codeFont(),
        font_size: 12.5,
        syntax: { keyword: t.ansi5, string: t.ansi2, comment: t.dim, function: t.ansi4 },
      });
      win.state.set_soft_wrap(true);
    } else {
      win.message = result.message ?? "That call is not in the transcript.";
    }
    cx.notify();
  });
  return win;
}

/**
 * @param {CallWin} win
 * @param {import("./types.js").Theme} t
 */
export function callWindowView(win, t) {
  const d = win.detail;
  const head = h_flex()
    .h(38)
    .px(12)
    .gap(8)
    .items_center()
    .border_b(1)
    .border_color(t.border)
    .child(icon(KIND_ICON[d?.kind] ?? "other", kindColor(t, d?.kind), 14))
    .child(
      div()
        .flex_1()
        .min_w(0)
        .truncate()
        .font_semibold()
        .child(win.props.title ?? d?.tool ?? "Call"),
    );
  if (d) {
    head.child(
      iconButton("window-copy", win.copied ? "check" : "copy", "Copy all of it", t, (cx) => {
        cx.write_to_clipboard(win.text);
        win.copied = true;
        cx.notify();
      }),
    );
  }
  head.child(iconButton("window-close", "cross", "Close", t, () => closeOverlay(win.props.overlay)));
  const root = v_flex().size_full().bg(t.surface).text_color(t.foreground).text_size(13).child(head);
  if (!win.state) return root.child(div().p(16).text_color(t.dim).child(win.message));
  return root.child(v_flex().flex_1().min_h(0).child(Editor.new(win.state).flex_1().min_h(0)));
}
