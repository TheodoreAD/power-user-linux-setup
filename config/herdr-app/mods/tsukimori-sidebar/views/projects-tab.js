// The Projects tab: every project with a rename and a remove, and a field to add one. Main is the
// project every space is in until it is put in another; it cannot be renamed or removed. What a name may
// be, and what each change does to the stored state, is core/projects.js.

import { h_flex, Input, InputState, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { listProjects, nameProblem } from "../core/projects.js";
import { icon, iconButton, ROW_HEIGHT, TEXT } from "./ui.js";

/** @import { AsyncContext, Element } from "gpui-kit" */
/** @import { createSidebar } from "../flows/sidebar.js" */
/** @import { Theme } from "../flows/host-type.js" */

export class ProjectsPanel {
  /**
   * @param {ReturnType<typeof createSidebar>} sidebar
   * @param {AsyncContext} cx
   */
  constructor(sidebar, cx) {
    this.sidebar = sidebar;
    this.adding = InputState.new({ placeholder: "New project" });
    this.renaming = InputState.new({ placeholder: "Name" });
    /** @type {string | null} the project being renamed */
    this.editing = null;
    this.problem = "";
    this.cx = cx;
    this.adding.on("submit", () => this.add());
    this.renaming.on("submit", () => this.rename());
  }

  /** Adds the project named in the field, when the name is free. */
  add() {
    const name = this.adding.value();
    const problem = nameProblem(this.sidebar.projects(), name);
    this.problem = problem;
    if (problem === "" && this.sidebar.addProject(name)) this.adding.set_value("");
    this.cx.notify();
  }

  /** Renames the project being edited, when the name is free. */
  rename() {
    const id = this.editing;
    if (id === null) return;
    const name = this.renaming.value();
    const problem = nameProblem(this.sidebar.projects(), name, id);
    this.problem = problem;
    if (problem === "") {
      this.sidebar.renameProject(id, name);
      this.editing = null;
    }
    this.cx.notify();
  }

  /**
   * @param {Theme} t
   * @returns {Element}
   */
  render(t) {
    const rows = listProjects(this.sidebar.projects()).map((project) => {
      const editing = this.editing === project.id;
      return h_flex()
        .id(`project-row-${project.id}`)
        .h(ROW_HEIGHT + 4)
        .px(8)
        .gap(6)
        .items_center()
        .text_size(TEXT.body)
        .text_color(t.foreground)
        .child(icon("folder", 14).text_color(t.muted))
        .child(
          editing
            ? div().flex_1().min_w(0).child(Input.new(this.renaming))
            : div().flex_1().min_w(0).truncate().child(project.name),
        )
        .when(project.id !== "main" && !editing, (el) =>
          el
            .child(
              iconButton({
                id: `rename-${project.id}`,
                icon: "pencil",
                label: "Rename",
                theme: t,
                onClick: (cx) => {
                  this.editing = project.id;
                  this.renaming.set_value(project.name);
                  cx.notify();
                },
              }),
            )
            .child(
              iconButton({
                id: `remove-${project.id}`,
                icon: "trash",
                label: "Remove: its spaces go back to Main",
                theme: t,
                onClick: (cx) => {
                  this.sidebar.removeProject(project.id);
                  cx.notify();
                },
              }),
            ),
        )
        .when(editing, (el) =>
          el.child(
            iconButton({
              id: `rename-ok-${project.id}`,
              icon: "check",
              label: "Save the name",
              theme: t,
              onClick: () => this.rename(),
            }),
          ),
        );
    });
    return v_flex()
      .id("projects-tab")
      .flex_1()
      .min_h(0)
      .px(4)
      .gap(2)
      .overflow_y_scroll()
      .child(
        div()
          .px(8)
          .py(6)
          .text_size(TEXT.label)
          .text_color(t.dim)
          .child("Drag a space onto a project to move it. Main holds every space that is in no project."),
      )
      .children(rows)
      .child(
        h_flex()
          .id("project-add")
          .px(8)
          .pt(6)
          .gap(6)
          .items_center()
          .child(div().flex_1().min_w(0).child(Input.new(this.adding)))
          .child(
            iconButton({
              id: "project-add-button",
              icon: "plus",
              label: "Add the project",
              theme: t,
              onClick: () => this.add(),
            }),
          ),
      )
      .when(this.problem !== "", (el) =>
        el.child(div().px(8).pt(4).text_size(TEXT.label).text_color(t.blocked).child(this.problem)),
      );
  }
}
