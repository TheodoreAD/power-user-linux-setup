// The agents list: every agent as a row with its spirit, its tab's name and how long ago it changed, the
// live sub-agents beneath it, and the rows cut into headings by the chosen sort (priority, space, main
// space or project). The same rows draw an agent under its space in the Spaces tab, and a tab that has
// no agent as a row of its own. What is listed, in what order and under what name is core/agents.js.

import { h_flex, v_flex } from "gpui-base";
import { div, image, svg } from "gpui-kit";
import { formatAge, kidStatus, leadPane, rowName, topMemberStatus, topSubStatus } from "../core/agents.js";
import { tabIconOf } from "../core/lists.js";
import { subAgents } from "../core/terminals.js";
import { MOD_ICONS_KEY, PANE_HEADS_KEY } from "../flows/keys.js";
import { badge, icon, iconButton, nested, ROW_HEIGHT, statusMark, TEXT } from "./ui.js";

/** @import { Context, Element } from "gpui-kit" */
/** @import { AgentFacts, Group, TabFacts } from "../core/agents.js" */
/** @import { Host, HostSpace, Theme } from "../flows/host-type.js" */
/** @import { SidebarModel } from "../flows/sidebar.js" */
/** @import { createSidebar } from "../flows/sidebar.js" */

/** What each way of gathering agents is called, in the order the sort buttons show them. */
const SORT_LABELS = /** @type {const} */ ({
  priority: "By priority",
  space: "By space",
  "main-space": "By main space",
  project: "Grouped by project",
});

export class AgentsPanel {
  /**
   * @param {Host} host
   * @param {ReturnType<typeof createSidebar>} sidebar
   */
  constructor(host, sidebar) {
    this.host = host;
    this.sidebar = sidebar;
    /** @type {Set<string>} the headings someone folded */
    this.folded = new Set();
  }

  /**
   * Shows the agent: its space, its tab, its pane.
   * @param {AgentFacts} agent
   */
  show(agent) {
    this.host.run("space.select", { id: agent.space });
    this.host.run("tab.select", { id: agent.tab });
    this.host.run("pane.focus", { pane: agent.pane });
  }

  /**
   * @param {AgentFacts} agent
   * @param {SidebarModel} model
   * @param {Theme} t
   * @returns {Element[]} the agent's row, then a row for each live sub-agent beneath it
   */
  agentRows(agent, model, t) {
    const view = model.agents;
    const nameBy = this.sidebar.settings().agentName;
    const since = this.sidebar.agentSince(agent.address);
    const age = since === undefined ? "" : formatAge(this.host.now() - since);
    const subs = subAgents(view.children, agent.address);
    const top = topSubStatus(subs, view.listed);
    const row = h_flex()
      .id(`agent-${agent.address}`)
      .h(ROW_HEIGHT)
      .px(6)
      .gap(6)
      .items_center()
      .rounded(6)
      .cursor_pointer()
      .text_size(TEXT.body)
      .text_color(agent.focused ? t.foreground : t.muted)
      .when(agent.focused, (el) => el.bg(t.selected))
      .when(!agent.focused, (el) => el.hover((s) => s.bg(t.hover)))
      .on_click((_event, cx) => {
        this.show(agent);
        cx.notify();
      })
      .child(statusMark(agent.address, agent.status))
      .child(
        div()
          .flex_1()
          .min_w(0)
          .truncate()
          .tooltip(`${agent.program.name ?? "Agent"} · ${agent.space_name}`)
          .child(rowName(agent, view.label(agent), nameBy)),
      )
      .when(top !== null && top !== "idle", (el) =>
        el.child(
          div()
            .text_size(TEXT.caption)
            .text_color(t[top ?? "dim"] ?? t.dim)
            .child(`+${subs.length}`),
        ),
      )
      .when(age !== "", (el) => el.child(div().text_size(TEXT.caption).text_color(t.dim).child(age)))
      .child(
        iconButton({
          id: `pin-${agent.address}`,
          icon: agent.pinned ? "pin-off" : "pin",
          label: agent.pinned ? "Unpin" : "Pin to the top",
          theme: t,
          muted: !agent.pinned,
          size: 12,
          onClick: () => this.host.run("terminal.pin", { terminal: agent.address, pinned: !agent.pinned }),
        }),
      );
    return [
      row,
      ...subs.map(({ t: kid, lines }) =>
        nested(
          lines,
          h_flex()
            .id(`sub-${kid.address}`)
            .h(ROW_HEIGHT)
            .px(6)
            .gap(6)
            .items_center()
            .rounded(6)
            .cursor_pointer()
            .text_size(TEXT.label)
            .text_color(t.dim)
            .hover((s) => s.bg(t.hover))
            .on_click(() => this.host.run("pane.focus", { terminal: kid.address }))
            .child(statusMark(kid.address, kidStatus(kid, view.listed)))
            .child(
              div()
                .flex_1()
                .min_w(0)
                .truncate()
                .child(kid.name ?? kid.template ?? kid.program?.name ?? kid.address),
            ),
          t,
        ),
      ),
    ];
  }

  /**
   * A tab with no agent in it, as a row: the picture of its program (or of what a mod pane in it
   * published), and its name.
   * @param {HostSpace} space
   * @param {TabFacts} tab
   * @param {SidebarModel} model
   * @param {Theme} t
   * @returns {Element}
   */
  tabRow(space, tab, model, t) {
    const panes = model.agents.panesByTab.get(tab.id) ?? [];
    const picture = tabIconOf(
      leadPane(tab.id, panes)?.program,
      panes,
      this.host.shared(PANE_HEADS_KEY),
      this.host.shared(MOD_ICONS_KEY),
    );
    const lit = model.shownTab === tab.id;
    return h_flex()
      .id(`tab-${tab.id}`)
      .h(ROW_HEIGHT)
      .px(6)
      .gap(6)
      .items_center()
      .rounded(6)
      .cursor_pointer()
      .text_size(TEXT.body)
      .text_color(lit ? t.foreground : t.muted)
      .when(lit, (el) => el.bg(t.selected))
      .when(!lit, (el) => el.hover((s) => s.bg(t.hover)))
      .on_click((_event, cx) => {
        this.host.run("space.select", { id: space.id });
        this.host.run("tab.select", { id: tab.id });
        cx.notify();
      })
      .child(
        picture === null
          ? div().size(14).flex_none()
          : picture.tint
            ? svg(picture.icon)
                .size(14)
                .flex_none()
                .text_color(lit ? t.foreground : t.muted)
            : image(picture.icon).size(14).flex_none(),
      )
      .child(div().flex_1().min_w(0).truncate().child(tab.name));
  }

  /**
   * @param {Group} group
   * @param {Theme} t
   * @returns {Element}
   */
  heading(group, t) {
    const folded = this.folded.has(group.id);
    const top = folded ? topMemberStatus(group.members) : null;
    return h_flex()
      .id(`heading-${group.id}`)
      .h(ROW_HEIGHT)
      .px(6)
      .gap(6)
      .items_center()
      .rounded(6)
      .cursor_pointer()
      .hover((s) => s.bg(t.hover))
      .on_click((_event, cx) => {
        if (!this.folded.delete(group.id)) this.folded.add(group.id);
        cx.notify();
      })
      .child(icon(folded ? "chevron-right" : "chevron-down", 12).text_color(t.dim))
      .child(
        div()
          .text_size(TEXT.caption)
          .font_medium()
          .text_color((group.status === null ? undefined : t[group.status]) ?? t.dim)
          .child(group.label.toUpperCase()),
      )
      .child(badge(group.members.length, t))
      .child(div().flex_1().h(1).bg(t.border))
      .when(top !== null, (el) => el.child(statusMark(group.id, top)));
  }

  /**
   * The pinned agents, for the top of the Spaces tab.
   * @param {SidebarModel} model
   * @param {Theme} t
   * @returns {Element[]}
   */
  pinnedRows(model, t) {
    const pinned = model.plan.pinned;
    if (pinned === undefined) return [];
    return [
      this.heading(pinned, t),
      ...(this.folded.has(pinned.id) ? [] : pinned.members.flatMap((agent) => this.agentRows(agent, model, t))),
    ];
  }

  /**
   * @param {SidebarModel} model
   * @param {Theme} t
   * @returns {Element} the list, cut into the sort's headings
   */
  render(model, t) {
    const view = model.agents;
    /** @type {Element[]} */
    const items = [];
    for (const group of view.groups) {
      items.push(this.heading(group, t));
      if (!this.folded.has(group.id)) for (const agent of group.members) items.push(...this.agentRows(agent, model, t));
    }
    if (view.groups.length === 0) {
      items.push(div().px(10).py(8).text_size(TEXT.label).text_color(t.dim).child("No agents are running."));
    }
    return v_flex().id("agents-list").flex_1().min_h(0).px(4).gap(1).overflow_y_scroll().children(items);
  }

  /**
   * @param {Theme} t
   * @param {string} current
   * @returns {Element[]} the sort buttons, one per way of gathering agents
   */
  sortButtons(t, current) {
    return Object.entries(SORT_LABELS).map(([id, label]) =>
      h_flex()
        .id(`agents-sort-${id}`)
        .h(22)
        .px(7)
        .items_center()
        .rounded(5)
        .cursor_pointer()
        .text_size(TEXT.caption)
        .text_color(current === id ? t.foreground : t.dim)
        .when(current === id, (el) => el.bg(t.selected))
        .when(current !== id, (el) => el.hover((s) => s.bg(t.hover)))
        .tooltip(label)
        .on_click((_event, /** @type {Context} */ cx) => {
          this.sidebar.setAgentsSort(id);
          cx.notify();
        })
        .child(label.replace("By ", "").replace("Grouped by ", "")),
    );
  }
}
