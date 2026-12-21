// The lists block: Spaces (each space with its tabs and agents beneath it as a tree), Agents (gathered
// by the chosen sort) and Projects, behind a row of tabs. A layout may also place the spaces or the agents
// alone, by `props.view`. One class serves all three, because the spaces tab draws agents, and the agents
// and spaces share one state (flows/sidebar.js) that the views do not copy.

import { h_flex, v_flex } from "gpui-base";
import { treeLines } from "../core/lists.js";
import { DEFAULT_SETTINGS } from "../core/settings.js";
import { SPACE_SORTS } from "../core/sorting.js";
import { LISTS_TAB_KEY } from "../flows/keys.js";
import { readSettings } from "../flows/settings-file.js";
import { createSidebar } from "../flows/sidebar.js";
import { AgentsPanel } from "./agents.js";
import { ProjectsPanel } from "./projects-tab.js";
import { createRunner } from "./runner.js";
import { SpacesPanel } from "./spaces.js";
import { badge, iconButton, nested, TEXT } from "./ui.js";

/** @import { AsyncContext, Context, Element } from "gpui-kit" */
/** @import { Host, Theme } from "../flows/host-type.js" */
/** @import { SidebarModel, SpaceRow } from "../flows/sidebar.js" */

/** How often the sidebar looks at the world for work to start, in ms. */
const TICK_MS = 250;
const TABS = /** @type {const} */ (["spaces", "agents", "projects"]);

export class ListsView {
  /**
   * @param {Host} host
   * @param {"lists" | "spaces" | "agents"} mode which part this copy draws
   */
  constructor(host, mode) {
    this.host = host;
    this.mode = mode;
    this.sidebar = createSidebar(host, DEFAULT_SETTINGS);
    const saved = host.recall(LISTS_TAB_KEY);
    /** @type {(typeof TABS)[number]} */
    this.tab = TABS.find((tab) => tab === saved) ?? "spaces";
    this.orderKey = "";
    /** @type {SpacesPanel | undefined} */
    this.spaces = undefined;
    /** @type {AgentsPanel | undefined} */
    this.agents = undefined;
    /** @type {ProjectsPanel | undefined} */
    this.projects = undefined;
  }

  /** @param {AsyncContext} cx */
  init(cx) {
    const { host } = this;
    const runner = createRunner(cx);
    this.spaces = new SpacesPanel(host, this.sidebar, runner);
    this.agents = new AgentsPanel(host, this.sidebar);
    this.projects = new ProjectsPanel(this.sidebar, cx);
    // A check loads the mod and runs init for real: what follows reads files and starts timers.
    if (host.checking()) return;
    cx.spawn(async (inner) => {
      this.sidebar.useSettings(await readSettings(host));
      this.sidebar.tick(runner);
      inner.notify();
    });
    cx.timer.every(TICK_MS, () => this.sidebar.tick(runner));
  }

  /**
   * @param {(typeof TABS)[number]} tab
   * @param {Context} cx
   */
  pick(tab, cx) {
    this.tab = tab;
    this.host.keep(LISTS_TAB_KEY, tab);
    cx.notify();
  }

  /**
   * @param {SidebarModel} model
   * @param {Theme} t
   * @returns {(row: SpaceRow) => Element[]} the rows beneath a space: its tabs, and the agents among them
   */
  underOf(model, t) {
    const agents = this.agents;
    return (row) =>
      treeLines(row.space, row, model.plan).flatMap((line) => {
        const [first, ...subs] =
          line.agent === null
            ? [line.tab === null ? undefined : agents?.tabRow(row.space, line.tab, model, t)]
            : (agents?.agentRows(line.agent, model, t) ?? []);
        if (first === undefined) return [];
        return [nested(line.lines, first, t), ...subs.map((sub) => nested(line.subLines, sub, t))];
      });
  }

  /**
   * Tells next-agent the order the rows are drawn in, once per change.
   * @param {readonly string[]} order
   */
  publish(order) {
    const key = order.join("\n");
    if (key === this.orderKey || this.host.checking()) return;
    this.orderKey = key;
    this.sidebar.publishOrder(order);
  }

  /**
   * @param {Theme} t
   * @param {SidebarModel} model
   * @returns {Element}
   */
  tabBar(t, model) {
    /**
     * @param {(typeof TABS)[number]} id
     * @param {string} label
     * @param {number | null} count
     */
    const tab = (id, label, count) =>
      h_flex()
        .id(`lists-tab-${id}`)
        .px(10)
        .h(24)
        .gap(5)
        .justify_center()
        .items_center()
        .rounded(6)
        .cursor_pointer()
        .text_size(TEXT.label)
        .font_medium()
        .text_color(this.tab === id ? t.foreground : t.dim)
        .when(this.tab === id, (el) => el.bg(t.selected))
        .when(this.tab !== id, (el) => el.hover((s) => s.bg(t.hover).text_color(t.foreground)))
        .on_click((_event, cx) => this.pick(id, cx))
        .child(label)
        .when(count !== null, (el) => el.child(badge(count ?? 0, t)));
    return h_flex()
      .px(8)
      .py(6)
      .mb(4)
      .border_b(1)
      .border_color(t.border)
      .flex_none()
      .gap(6)
      .items_center()
      .child(
        h_flex()
          .flex_1()
          .gap(2)
          .child(tab("spaces", "Spaces", null))
          .child(tab("agents", "Agents", model.agents.count))
          .child(tab("projects", "Projects", null)),
      )
      .children(
        this.tab === "spaces"
          ? this.spaceButtons(t, model)
          : this.tab === "agents"
            ? (this.agents?.sortButtons(t, model.agentsSort) ?? [])
            : [],
      );
  }

  /**
   * @param {Theme} t
   * @param {SidebarModel} model
   * @returns {Element[]} the order of the spaces, and a new space
   */
  spaceButtons(t, model) {
    return [
      ...SPACE_SORTS.map((sort) =>
        iconButton({
          id: `spaces-sort-${sort.id}`,
          icon: sort.icon,
          label: `${sort.label} order`,
          theme: t,
          muted: model.spacesSort !== sort.id,
          onClick: (cx) => {
            this.sidebar.setSpacesSort(sort.id);
            cx.notify();
          },
        }),
      ),
      iconButton({
        id: "new-space",
        icon: "plus",
        label: "New space",
        theme: t,
        onClick: () => this.host.run("space.new"),
      }),
    ];
  }

  /**
   * @param {Context} _cx
   * @returns {Element}
   */
  render(_cx) {
    const { host } = this;
    const t = host.theme();
    const model = this.sidebar.build();
    const spaces = this.spaces;
    const agents = this.agents;
    const projects = this.projects;
    const root = v_flex().id("tsukimori-sidebar-lists").size_full().min_h(0).bg(t.chrome).text_size(TEXT.body);
    if (spaces === undefined || agents === undefined || projects === undefined) return root;
    if (this.mode === "agents") {
      this.publish(model.agents.list.map((agent) => agent.address));
      return root.child(agents.render(model, t));
    }
    const drawSpaces = () =>
      spaces.render(model, {
        t,
        under: this.mode === "lists" ? this.underOf(model, t) : () => [],
        above: this.mode === "lists" ? agents.pinnedRows(model, t) : [],
      });
    if (this.mode === "spaces") {
      this.publish(model.order);
      return root.child(drawSpaces());
    }
    root.child(this.tabBar(t, model));
    if (this.tab === "agents") {
      this.publish(model.agents.list.map((agent) => agent.address));
      return root.child(agents.render(model, t));
    }
    if (this.tab === "projects") return root.child(projects.render(t));
    this.publish(model.order);
    return root.child(drawSpaces());
  }
}
