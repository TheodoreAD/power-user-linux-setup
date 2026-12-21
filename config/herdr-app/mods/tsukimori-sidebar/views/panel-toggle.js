// The button that hides and shows the right panel, in its own small block beside the tab bar, and the
// key command that does the same. It hides the panel's container, not its active child, so showing it
// again keeps what was selected. Which node is the panel comes from the layout (`props.target`).

import { h_flex } from "gpui-base";
import { findPanel } from "../core/layout-tree.js";
import { iconButton } from "./ui.js";

/** @import { AsyncContext, Context, Element } from "gpui-kit" */
/** @import { Host } from "../flows/host-type.js" */

/** The layout node this hides, when the layout does not say. */
const DEFAULT_TARGET = "panel";

export class PanelToggleView {
  /** @param {Host} host */
  constructor(host) {
    this.host = host;
  }

  /** @returns {{ id: string, hidden: boolean } | undefined} the panel as the layout has it now */
  panel() {
    const target = this.host.props().target;
    return findPanel(this.host.layout(), typeof target === "string" ? target : DEFAULT_TARGET);
  }

  toggle() {
    const panel = this.panel();
    if (panel !== undefined) this.host.run("layout.toggle", { id: panel.id });
  }

  /** @param {AsyncContext} cx */
  init(cx) {
    const { host } = this;
    if (host.checking()) return;
    cx.spawn(async () => {
      for (;;) {
        const command = await host.nextCommand();
        try {
          if (command === "toggle-panel") this.toggle();
        } catch (error) {
          // One command that fails must not end the loop: it is the keyboard's only way in.
          host.warn(`${command}: ${error instanceof Error ? error.message : String(error)}`);
        }
      }
    });
  }

  /**
   * @param {Context} _cx
   * @returns {Element}
   */
  render(_cx) {
    const t = this.host.theme();
    const panel = this.panel();
    const bar = h_flex()
      .id("panel-toggle-bar")
      .size_full()
      .pr(10)
      .items_center()
      .justify_end()
      .bg(t.chrome)
      .border_b(1)
      .border_color(t.border);
    if (panel === undefined) return bar;
    return bar.child(
      iconButton({
        id: "panel-toggle",
        icon: "panel-right",
        label: panel.hidden ? "Show sidebar" : "Hide sidebar",
        theme: t,
        muted: panel.hidden,
        size: 16,
        onClick: () => this.toggle(),
      }),
    );
  }
}
