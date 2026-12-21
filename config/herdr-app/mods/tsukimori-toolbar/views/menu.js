// The ⋮ menu: what has gone off the toolbar, hidden or for want of room, in a popup that is another copy
// of this mod. A click on a row does what the button does; the pin on a row brings the button back to the
// front of the toolbar. The keyboard reaches every row: the arrows move, Enter runs the row, Escape closes.
//
// The popup is handed everything it needs as props (the layout's own button definitions, the ids of the
// rows, its width and, from Herdr, its overlay id), because it shares no memory with the bar.

import { h_flex, ScrollHandle, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { parseButtons } from "../core/buttons.js";
import { isPanelShown } from "../core/layout-tree.js";
import { menuKey } from "../core/menu-keys.js";
import { menuHeight } from "../core/overflow.js";
import { DEFAULT_SETTINGS } from "../core/settings.js";
import { runButton } from "../flows/actions.js";
import { pinButton } from "../flows/arrange.js";
import { icon, ROW_HEIGHT, squareButton, TEXT } from "./ui.js";

/** @import { Context, AsyncContext, Element } from "gpui-kit" */
/** @import { Button } from "../core/buttons.js" */
/** @import { Host } from "../flows/host-type.js" */

export class MenuView {
  /** @param {Host} host */
  constructor(host) {
    this.host = host;
    const given = host.props();
    const all = parseButtons(given.buttons).buttons;
    this.all = all;
    const ids = Array.isArray(given.overflow) ? given.overflow : [];
    /** @type {Button[]} */
    this.rows = ids.flatMap((id) => all.filter((button) => button.id === id));
    this.width = typeof given.width === "number" ? given.width : DEFAULT_SETTINGS.menuWidth;
    this.overlay = typeof given.overlay === "string" ? given.overlay : undefined;
    this.highlighted = -1; // the row the keyboard is on
    /** @type {import("gpui-kit").FocusHandle | undefined} */
    this.handle = undefined;
    /** @type {import("gpui-base").ScrollHandle | undefined} */
    this.scroll = undefined;
  }

  /** @param {AsyncContext} cx */
  init(cx) {
    // The keyboard goes to the menu as it opens, so the arrows work before the mouse has moved.
    this.handle = cx.focus_handle();
    this.scroll = ScrollHandle.new();
    this.handle.focus();
  }

  close() {
    if (this.overlay !== undefined) this.host.closeOverlay(this.overlay);
  }

  /** @param {Button} button */
  choose(button) {
    this.close();
    runButton(this.host, button);
  }

  /** @param {Button} button */
  pin(button) {
    pinButton(this.host, this.all, button.id);
    this.close();
  }

  /**
   * @param {Context} _cx
   * @returns {Element}
   */
  render(_cx) {
    const t = this.host.theme();
    const layout = this.host.layout();
    const list = v_flex()
      .id("toolbar-menu-list")
      .flex_1()
      .min_h(0)
      .gap(2)
      .overflow_y_scrollbar()
      .track_scroll(this.scroll);
    if (this.rows.length === 0) {
      list.child(
        h_flex()
          .h(ROW_HEIGHT)
          .flex_none()
          .px(8)
          .items_center()
          .text_size(TEXT.menu)
          .text_color(t.dim)
          .tooltip("Drag a button of the toolbar onto ⋮ to hide it here")
          .child("Nothing is hidden"),
      );
    }
    this.rows.forEach((button, index) => {
      const active = button.action.type === "panel" && isPanelShown(button.action, layout);
      const label = button.label;
      list.child(
        h_flex()
          .id(`menu-${button.id}`)
          .h(ROW_HEIGHT)
          .px(8)
          .gap(5)
          .flex_none()
          .items_center()
          .rounded(6)
          .w_full()
          .text_size(TEXT.menu)
          .bg(index === this.highlighted ? t.hover : active ? t.selected : t.popover)
          .text_color(active ? t.foreground : t.muted)
          .tooltip(`${button.tooltip ?? label} · the pin puts it back on the toolbar`)
          .accessibility_label(label)
          .cursor_pointer()
          .hover((s) => s.bg(t.hover))
          .when(button.icon !== undefined, (el) => el.child(icon(button.icon ?? "file")))
          .child(div().flex_1().min_w(0).truncate().child(label))
          .child(
            squareButton({
              id: `pin-${button.id}`,
              content: icon("pin", 13),
              label: "Show on the toolbar",
              theme: t,
              size: 22,
              onClick: () => this.pin(button),
            }),
          )
          .on_click((_event, cx) => {
            cx.stop_propagation();
            this.choose(button);
          }),
      );
    });
    return v_flex()
      .id("toolbar-menu")
      .track_focus(this.handle)
      .on_key_down((event, cx) => {
        const key = menuKey(event.key, this.highlighted, this.rows.length);
        if (key === undefined) return;
        cx.stop_propagation();
        this.highlighted = key.index;
        const row = this.rows[key.index];
        if (key.act === "close") this.close();
        else if (key.act === "choose" && row !== undefined) this.choose(row);
        else {
          if (key.index >= 0) this.scroll?.scroll_to_item(key.index);
          cx.notify();
        }
      })
      .w(this.width)
      .h(menuHeight(this.rows.length))
      .p(5)
      .text_color(t.foreground)
      .bg(t.popover)
      .child(list);
  }
}
