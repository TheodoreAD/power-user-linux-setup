// The sidebar's last line: Settings and Add machine as icons, and a dot on Settings while an update is
// waiting for a restart. Herdr's own footer gives each a labelled row, which costs twice the height.

import { h_flex } from "gpui-base";
import { div } from "gpui-kit";
import { icon, ROW_HEIGHT } from "./ui.js";

/** @import { Context, Element } from "gpui-kit" */
/** @import { Host, Theme } from "../flows/host-type.js" */

export class FooterView {
  /** @param {Host} host */
  constructor(host) {
    this.host = host;
  }

  /** @param {import("gpui-kit").AsyncContext} _cx */
  init(_cx) {}

  /**
   * @param {string} id
   * @param {string} label
   * @param {() => void} action
   * @param {Theme} t
   * @param {Element[]} content
   * @returns {Element}
   */
  button(id, label, action, t, content) {
    return h_flex()
      .id(id)
      .h(ROW_HEIGHT - 2)
      .px(6)
      .gap(3)
      .flex_none()
      .items_center()
      .rounded(6)
      .text_color(t.muted)
      .cursor_pointer()
      .hover((s) => s.bg(t.hover).text_color(t.foreground))
      .accessibility_label(label)
      .tooltip(label)
      .on_click(action)
      .children(content);
  }

  /**
   * @param {Context} _cx
   * @returns {Element}
   */
  render(_cx) {
    const { host } = this;
    const t = host.theme();
    return h_flex()
      .id("sidebar-footer")
      .size_full()
      .px(8)
      .gap(2)
      .items_center()
      .bg(t.chrome)
      .border_t(1)
      .border_color(t.border)
      .child(
        this.button(
          "settings",
          host.updateReady() ? "Settings: an update is ready" : "Settings",
          () => host.run("app.settings"),
          t,
          [
            icon("settings"),
            ...(host.updateReady() ? [div().id("update-dot").size(6).rounded_full().bg(t.accent)] : []),
          ],
        ),
      )
      .child(div().flex_1())
      .child(
        this.button("machine", "Add machine", () => host.run("mod.open", { name: "machine-add" }), t, [
          icon("plus", 12),
          icon("server"),
        ]),
      );
  }
}
