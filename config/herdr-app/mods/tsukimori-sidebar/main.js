// Tsukimori sidebar: the spaces and agents lists in one block (`lists`), either alone (`spaces`, `agents`),
// a footer and the button that hides the right panel. A layout places one copy per block, and `view` in
// its props picks which part. It replaces the upstream Better Sidebar and the three patches this setup
// laid over it. Everything it decides is in core/ (pure, tested on Node and QuickJS) and flows/ (against a
// Host); host.js is the one file that imports Herdr, and views/ only draw.

import { View } from "gpui-kit";
import { createHost } from "./host.js";
import { FooterView } from "./views/footer.js";
import { ListsView } from "./views/lists.js";
import { PanelToggleView } from "./views/panel-toggle.js";

/** @import { Host } from "./flows/host-type.js" */

/**
 * @param {Host} host
 * @returns {ListsView | FooterView | PanelToggleView}
 */
function partOf(host) {
  const view = host.props().view;
  if (view === "footer") return new FooterView(host);
  if (view === "panel-toggle") return new PanelToggleView(host);
  if (view === "agents") return new ListsView(host, "agents");
  if (view === "spaces") return new ListsView(host, "spaces");
  return new ListsView(host, "lists");
}

export default class TsukimoriSidebar extends View {
  /**
   * @param {import("gpui-shell").Props | undefined} _props
   * @param {import("gpui-kit").AsyncContext} cx
   */
  init(_props, cx) {
    // props(), not init's argument: an overlay's props reach the view through props() only.
    this.part = partOf(createHost());
    this.part.init(cx);
  }

  /** @param {import("gpui-kit").Context} cx */
  render(cx) {
    return this.part.render(cx);
  }
}
