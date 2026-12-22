// The spaces list: this computer's spaces, each with its branch, how far it is from its upstream and its
// PR; worktrees under their main space; projects and other machines as headings. Everything it decides
// is in core/ and flows/; this draws the model and turns the pointer's events into the calls those need.
//
// Dragging a space: a press on a main space, a release over another row moves the group (the space and its
// worktrees) to that row's place and, when the row is in another project, into that project; a release on
// a project heading moves it there. Nothing changes until the release, and a release anywhere else is a
// cancel. A click that ends on the row it began on is a click and shows the space.

import { h_flex, ScrollHandle, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { TONE_COLOURS } from "../core/pr-status.js";
import { FIRST_LOOK, stepReveal } from "../core/reveal.js";
import { groupOrder } from "../core/worktrees.js";
import { badge, groupLabel, icon, iconButton, nameChip, nested, ROW_HEIGHT, TEXT } from "./ui.js";

/** @import { Context, Element } from "gpui-kit" */
/** @import { PrBadge } from "../core/pr-entry.js" */
/** @import { MachineHeader } from "../core/machines.js" */
/** @import { Host, Runner, Theme } from "../flows/host-type.js" */
/** @import { SidebarModel, SpaceRow } from "../flows/sidebar.js" */
/** @import { createSidebar } from "../flows/sidebar.js" */

/**
 * @typedef {object} DrawContext what a draw needs besides the model
 * @property {Theme} t
 * @property {(row: SpaceRow) => Element[]} under the rows beneath a space (its tabs and agents), none in a list of spaces alone
 * @property {Element[]} above rows drawn above every space (the pinned agents)
 */

/** How long the copy button shows that it copied. */
const COPIED_MS = 1500;

export class SpacesPanel {
  /**
   * @param {Host} host
   * @param {ReturnType<typeof createSidebar>} sidebar
   * @param {Runner} runner
   */
  constructor(host, sidebar, runner) {
    this.host = host;
    this.sidebar = sidebar;
    this.runner = runner;
    this.scroll = ScrollHandle.new();
    this.reveal = FIRST_LOOK;
    this.clickedAt = -Infinity;
    /** @type {string | null} the space a press began on */
    this.dragging = null;
    /** Whether the PR notice's command was copied a moment ago. */
    this.copied = false;
  }

  // ---- the pointer

  /**
   * @param {SpaceRow} row
   * @param {Context} cx
   */
  press(row, cx) {
    this.clickedAt = this.host.now();
    this.sidebar.press(true);
    if (row.tree === null) this.dragging = row.space.id;
    cx.notify();
  }

  /** @param {Context} cx */
  cancel(cx) {
    if (this.dragging === null) return;
    this.dragging = null;
    this.sidebar.press(false);
    cx.notify();
  }

  /**
   * A release over a row: carries out the drop.
   * @param {SpaceRow} row
   * @param {SidebarModel} model
   * @param {Context} cx
   */
  release(row, model, cx) {
    const from = this.dragging;
    this.dragging = null;
    this.sidebar.press(false);
    if (from === null || from === row.space.id) return;
    cx.stop_propagation();
    if (model.spacesSort === "manual") {
      const local = model.machines.find((group) => group.machine === null)?.rows ?? [];
      const others = model.machines.filter((group) => group.machine !== null).flatMap((group) => group.rows);
      this.sidebar.followOrder([...groupOrder(local, from, row.space.id), ...others.map((one) => one.space.id)]);
    }
    const there = model.projects?.projectOfRow[row.space.id];
    const moved = this.host.spaces().find((space) => space.id === from);
    if (there !== undefined && moved !== undefined && model.projects?.projectOfRow[from] !== there) {
      this.sidebar.moveToProject(moved, there);
    }
    cx.notify();
  }

  /**
   * A release over a project's heading: the dragged space joins it.
   * @param {string} project
   * @param {Context} cx
   */
  dropOnProject(project, cx) {
    const from = this.dragging;
    this.dragging = null;
    this.sidebar.press(false);
    const moved = from === null ? undefined : this.host.spaces().find((space) => space.id === from);
    if (moved === undefined) return;
    cx.stop_propagation();
    this.sidebar.moveToProject(moved, project);
    cx.notify();
  }

  // ---- drawing

  /**
   * @param {PrBadge} pr
   * @param {Theme} t
   * @returns {Element}
   */
  prBadge(pr, t) {
    const colour = t[TONE_COLOURS[pr.first.state.tone]] ?? t.dim;
    return h_flex()
      .id("pr")
      .gap(3)
      .items_center()
      .flex_none()
      .text_size(TEXT.caption)
      .child(icon(pr.first.state.icon, 12).text_color(colour).tooltip(pr.first.tooltip))
      .child(
        div()
          .id("pr-number")
          .text_color(colour)
          .tooltip(pr.first.linkTooltip)
          .on_click((event, cx) => {
            if (!event.modifiers.platform && !event.modifiers.control) return;
            cx.stop_propagation();
            cx.open_url(pr.first.url);
          })
          .child(pr.first.number),
      )
      .when(pr.more !== null, (el) =>
        el.child(
          div()
            .text_color(t.dim)
            .tooltip(pr.more?.tooltip ?? "")
            .child(pr.more?.text ?? ""),
        ),
      );
  }

  /**
   * @param {SpaceRow} row
   * @param {SidebarModel} model
   * @param {Theme} t
   * @returns {Element}
   */
  spaceRow(row, model, t) {
    // No spirit on a space: the spirits are the sessions', on the tabs and agents beneath it.
    const lit = row.space.active && !model.quiet(row.space);
    const line = h_flex()
      .id(`space-${row.space.id}`)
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
      .when(this.dragging === row.space.id, (el) => el.opacity(0.5))
      .on_mouse_down("left", (_event, cx) => this.press(row, cx))
      .on_mouse_up("left", (_event, cx) => this.release(row, model, cx))
      .on_click((_event, cx) => {
        this.sidebar.press(false);
        this.sidebar.select(row.space.id);
        cx.notify();
      })
      .child(nameChip(row.name, row.wash, row.space.active ? t.foreground : t.muted))
      .child(
        div()
          .flex_1()
          .min_w(0)
          .truncate()
          .text_size(TEXT.label)
          .text_color(t.dim)
          .when(row.branch !== null, (el) => el.tooltip(row.branch ?? ""))
          .child(row.branch ?? ""),
      )
      .when(row.ahead > 0 || row.behind > 0, (el) =>
        el.child(
          div()
            .flex_none()
            .text_size(TEXT.caption)
            .text_color(t.dim)
            .tooltip(`${row.ahead} ahead of its upstream, ${row.behind} behind`)
            .child(`${row.ahead > 0 ? `↑${row.ahead}` : ""}${row.behind > 0 ? ` ↓${row.behind}` : ""}`.trim()),
        ),
      )
      .when(row.pr !== null, (el) => el.child(row.pr === null ? div() : this.prBadge(row.pr, t)));
    const tree = row.tree === null ? null : row.tree.startsWith("└") ? "└" : "├";
    return tree === null ? line : nested([tree], line, t);
  }

  /**
   * @param {MachineHeader} header
   * @param {Theme} t
   * @returns {Element}
   */
  machineHeader(header, t) {
    const name = header.machine ?? "";
    return h_flex()
      .id(`machine-${name}`)
      .h(ROW_HEIGHT)
      .px(6)
      .gap(6)
      .items_center()
      .rounded(6)
      .cursor_pointer()
      .text_size(TEXT.label)
      .hover((s) => s.bg(t.hover))
      .on_click((_event, cx) => {
        this.sidebar.toggleMachine(header.machine);
        cx.notify();
      })
      .child(icon(header.folded ? "chevron-right" : "chevron-down", 12).text_color(t.dim))
      .child(icon(header.machine === null ? "monitor" : "server", 13).text_color(header.connected ? t.muted : t.dim))
      .child(
        div()
          .font_medium()
          .text_color(header.connected ? t.foreground : t.dim)
          .truncate()
          .child(header.title),
      )
      .when(header.stateWord !== null, (el) =>
        el.child(
          div()
            .text_color(t.dim)
            .child(header.stateWord ?? ""),
        ),
      )
      .when(header.stopsAtLogout, (el) =>
        el.child(div().text_color(t.blocked).tooltip("Its agents stop when the connection ends").child("⚠")),
      )
      .when(header.rebuilt, (el) =>
        el.child(
          div()
            .id(`reconnect-${name}`)
            .px(6)
            .rounded(5)
            .text_color(header.repairing ? t.dim : t.accent)
            .cursor_pointer()
            .tooltip(header.repairError ?? "A different core answers there now. Connect to it.")
            .on_click((_event, cx) => {
              cx.stop_propagation();
              this.sidebar.machines.reconnect(name, this.runner);
            })
            .child(header.repairing ? "Connecting…" : header.repairError === null ? "rebuilt · Connect" : "Try again"),
        ),
      )
      .when(header.loginCommand !== null, (el) =>
        el.child(
          iconButton({
            id: `login-${name}`,
            icon: "copy",
            label: `Copy: ${header.loginCommand ?? ""}`,
            theme: t,
            onClick: (cx) => cx.write_to_clipboard(header.loginCommand ?? ""),
          }),
        ),
      )
      .child(div().flex_1())
      .when(header.machine !== null && header.connected, (el) =>
        el.child(
          iconButton({
            id: `new-space-${name}`,
            icon: "plus",
            label: `New space on ${header.title}`,
            theme: t,
            onClick: () => this.host.run("space.new", { machine: name }),
          }),
        ),
      );
  }

  /**
   * @param {string} id
   * @param {string} text
   * @param {Theme} t
   * @param {boolean} [spin]
   * @returns {Element}
   */
  note(id, text, t, spin = false) {
    return h_flex()
      .id(id)
      .h(ROW_HEIGHT)
      .pl(28)
      .gap(6)
      .items_center()
      .text_size(TEXT.label)
      .text_color(t.dim)
      .when(spin, (el) => el.child(icon("spinner", 12).spin(900)))
      .child(text);
  }

  /**
   * @param {import("../core/projects.js").Project} project
   * @param {boolean} folded
   * @param {number} count
   * @param {Theme} t
   * @returns {Element}
   */
  projectHeader(project, folded, count, t) {
    return h_flex()
      .id(`project-${project.id}`)
      .h(ROW_HEIGHT)
      .px(6)
      .gap(6)
      .items_center()
      .rounded(6)
      .cursor_pointer()
      .hover((s) => s.bg(t.hover))
      .on_mouse_up("left", (_event, cx) => this.dropOnProject(project.id, cx))
      .on_click((_event, cx) => {
        this.sidebar.toggleProject(project.id);
        cx.notify();
      })
      .child(icon(folded ? "chevron-right" : "chevron-down", 12).text_color(t.dim))
      .child(groupLabel(project.name.toUpperCase(), t))
      .child(badge(count, t))
      .child(div().flex_1().h(1).bg(t.border));
  }

  /**
   * The one notice about PR status, with the command to run when there is one.
   * @param {NonNullable<SidebarModel["notice"]>} notice
   * @param {Theme} t
   * @returns {Element}
   */
  notice(notice, t) {
    return v_flex()
      .id("pr-notice")
      .mx(6)
      .my(4)
      .p(8)
      .gap(4)
      .rounded(6)
      .bg(t.hover)
      .text_size(TEXT.label)
      .text_color(t.muted)
      .child(notice.text)
      .when(notice.command !== null, (el) =>
        el.child(
          h_flex()
            .gap(6)
            .items_center()
            .child(
              div()
                .px(6)
                .py(2)
                .rounded(4)
                .bg(t.surface)
                .text_color(t.foreground)
                .child(notice.command ?? ""),
            )
            .child(
              iconButton({
                id: "pr-notice-copy",
                icon: this.copied ? "check" : "copy",
                label: "Copy the command",
                theme: t,
                onClick: (cx) => {
                  cx.write_to_clipboard(notice.command ?? "");
                  this.copied = true;
                  cx.notify();
                  cx.timer.after(COPIED_MS, (cx) => {
                    this.copied = false;
                    cx.notify();
                  });
                },
              }),
            ),
        ),
      );
  }

  /**
   * @param {SidebarModel} model
   * @param {DrawContext} draw
   * @returns {{ items: Element[], at: Map<string, number> }} the list's children, and where each space's group is
   */
  items(model, { t, under, above }) {
    /** @type {Element[]} */
    const items = [...above];
    /** @type {Map<string, number>} */
    const at = new Map();
    /** @param {SpaceRow} row */
    const block = (row) => {
      at.set(row.space.id, items.length);
      const failure = row.prFailure;
      items.push(
        v_flex()
          .id(`group-${row.space.id}`)
          .child(this.spaceRow(row, model, t))
          .when(failure !== null, (el) =>
            el.child(
              div()
                .id(`pr-failure-${row.space.id}`)
                .pl(34)
                .h(16)
                .text_size(TEXT.caption)
                .text_color(t.dim)
                .tooltip(failure?.tooltip ?? "")
                .child(failure?.text ?? ""),
            ),
          )
          .children(under(row)),
      );
    };
    if (model.notice !== null) items.push(this.notice(model.notice, t));
    for (const group of model.machines) {
      if (group.header !== null) items.push(this.machineHeader(group.header, t));
      if (group.header?.folded === true) continue;
      if (group.machine === null && model.projects !== null) {
        for (const part of model.projects.groups) {
          items.push(this.projectHeader(part.project, part.folded, part.rows.length, t));
          if (!part.folded) for (const row of part.rows) block(row);
        }
      } else for (const row of group.rows) block(row);
      if (group.placeholder === "loading") items.push(this.note(`loading-${group.machine}`, "Loading…", t, true));
      else if (group.placeholder === "unavailable")
        items.push(this.note(`unavailable-${group.machine}`, "Unavailable", t));
      else if (group.placeholder === "new-space") {
        items.push(
          h_flex()
            .id(`new-space-row-${group.machine}`)
            .h(ROW_HEIGHT)
            .pl(28)
            .items_center()
            .text_size(TEXT.label)
            .text_color(t.dim)
            .cursor_pointer()
            .hover((s) => s.text_color(t.foreground))
            .on_click(() => this.host.run("space.new", { machine: group.machine ?? "" }))
            .child("New space here"),
        );
      }
    }
    return { items, at };
  }

  /**
   * @param {SidebarModel} model
   * @param {DrawContext} draw
   * @returns {Element}
   */
  render(model, draw) {
    const { items, at } = this.items(model, draw);
    const shown = this.host.spaces().find((space) => space.active)?.id ?? null;
    const step = stepReveal(this.reveal, {
      shown,
      now: this.host.now(),
      clickedAt: this.clickedAt,
      at: shown === null ? null : (at.get(shown) ?? null),
    });
    this.reveal = step.state;
    if (step.scrollTo !== null) this.scroll.scroll_to_item(step.scrollTo);
    return v_flex()
      .id("spaces-list")
      .flex_1()
      .min_h(0)
      .px(4)
      .gap(1)
      .overflow_y_scroll()
      .track_scroll(this.scroll)
      .on_mouse_up("left", (_event, cx) => this.cancel(cx))
      .children(items);
  }
}
