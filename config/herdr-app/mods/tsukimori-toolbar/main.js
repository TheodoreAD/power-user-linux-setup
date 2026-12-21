// Tsukimori toolbar: the + for a new tab, the panel buttons (drag to reorder, drop on the ⋮ to hide, the
// ⋮ menu for what is hidden or has no room), the window's own buttons where the layout has to draw them,
// and which panel each space had open. It replaces Better Tabs, whose tab strip this setup no longer
// has. Everything it decides is in core/ (pure, tested on Node and QuickJS) and flows/ (against a Host);
// host.js is the one file that imports Herdr, and views/ only draw.
//
// One class serves two copies: the bar the layout places, and the ⋮ menu popup that bar opens, which
// is this mod again with `props().menu` set.

import { View } from "gpui-kit";
import { createHost } from "./host.js";
import { MenuView } from "./views/menu.js";
import { ToolbarView } from "./views/toolbar.js";

export default class TsukimoriToolbar extends View {
  /**
   * @param {import("gpui-shell").Props | undefined} _props
   * @param {import("gpui-kit").AsyncContext} cx
   */
  init(_props, cx) {
    const host = createHost();
    // props(), not init's argument: an overlay's props reach the view through props() only.
    /** @type {ToolbarView | MenuView} */
    this.inner = host.props().menu === true ? new MenuView(host) : new ToolbarView(host);
    this.inner.init(cx);
  }

  /** @param {import("gpui-kit").Context} cx */
  render(cx) {
    return this.inner.render(cx);
  }
}
