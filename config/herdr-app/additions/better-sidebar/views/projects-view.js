// Project headers in the spaces list, and the Projects tab. What belongs to which project is
// projects.js beside this file; better-sidebar-projects.patch calls both from spaces.js and lists.js.

import { h_flex, Input, InputState, v_flex } from "gpui-base";
import { div } from "gpui-kit";
import { panes, setShared, shared, spaces, theme } from "herdr";
import { spaceFolder } from "../git/checkouts.js";
import * as store from "./projects.js";
import { Badge, Icon, TEXT } from "./ui.js";

const KEY = "better-sidebar.projects";
const projects = () => store.read(shared(KEY));
const save = (before, after) => {
  if (after !== before) setShared(KEY, after);
};
const describe = (w, ps) => ({ id: w.id, machine: w.machine ?? null, folder: spaceFolder(w, ps) });

// From the list's timer, never render (setShared redraws): follow spaces that moved or came back,
// and open the project of a space that has just been shown.
export function syncProjects(list, sp, ps) {
  const state = projects();
  if (!state.projects.length) return;
  let next = store.reconcile(
    state,
    sp.map((w) => describe(w, ps)),
  );
  const shown = sp.find((w) => w.active)?.id ?? null;
  if (shown !== list.projectShown) {
    list.projectShown = shown;
    if (shown) next = store.unfold(next, store.projectOf(next, shown));
  }
  save(state, next);
}

// A worktree drawn under its main space moves with it.
export function moveToProject(list, id, project) {
  const sp = spaces();
  const space = sp.find((w) => w.id === (list.rowHead[id] ?? id));
  if (!space) return;
  const state = projects();
  save(
    state,
    store.assign(
      state,
      describe(space, panes()),
      project,
      sp.map((w) => w.id),
    ),
  );
}

// `rows` under a header per project, once there is a second project.
export function projectRows(list, rows, draw, t, machine) {
  const state = projects();
  if (!state.projects.length) return rows.flatMap(draw);
  const groups = new Map(store.list(state).map((p) => [p.id, []]));
  let at = store.DEFAULT.id;
  let head = null;
  for (const r of rows) {
    if (!r.tree) {
      head = r.w.id;
      at = store.projectOf(state, head);
    }
    list.rowProject[r.w.id] = at;
    list.rowHead[r.w.id] = head ?? r.w.id;
    groups.get(at).push(r);
  }
  return store.list(state).flatMap((p) => {
    const folded = state.folded.includes(p.id);
    const title = header(list, t, p, machine, folded);
    return folded ? [title] : [title, ...groups.get(p.id).flatMap(draw)];
  });
}

// A divider: a line above and below and no fill, so a section's name doesn't look like a row.
// Click folds; a dragged space dropped here moves into the project.
function header(list, t, p, machine, folded) {
  const key = `${machine ?? ""}/${p.id}`;
  return h_flex()
    .id(`project-${key}`)
    .h(24)
    .flex_none()
    .px(6)
    .mt(8)
    .mb(3)
    .gap(7)
    .items_center()
    .border_t(1)
    .border_b(1)
    .border_color(t.border)
    .cursor_pointer()
    .text_size(TEXT.body + 1)
    .text_color(t.foreground)
    .font_semibold()
    .when(list.overProject === key, (el) => el.bg(t.selected))
    .when(list.overProject !== key, (el) => el.hover((s) => s.bg(t.hover)))
    .on_mouse_move((_e, cx) => {
      if (list.pressed === null || list.overProject === key) return;
      list.overProject = key;
      list.over = null;
      cx.notify();
    })
    .on_mouse_up("left", (_e, cx) => {
      if (list.pressed === null) return;
      const source = spaces().find((s) => s.id === list.pressed);
      list.pressed = null;
      list.over = null;
      list.overProject = null;
      if (source) moveToProject(list, source.id, p.id);
      cx.notify();
    })
    .on_click((_e, cx) => {
      const state = projects();
      save(state, store.toggle(state, p.id));
      cx.notify();
    })
    .child(Icon(`chevron-${folded ? "right" : "down"}`, 11))
    .child(div().flex_1().min_w(0).truncate().child(p.name));
}

function button(t, id, label, onClick) {
  return div()
    .id(id)
    .flex_none()
    .px(8)
    .py(2)
    .rounded(5)
    .border_1()
    .border_color(t.border)
    .text_size(TEXT.caption)
    .text_color(t.muted)
    .cursor_pointer()
    .hover((s) => s.bg(t.raised).text_color(t.foreground))
    .on_click(onClick)
    .child(label);
}

const box = (t, state) =>
  div()
    .flex_1()
    .min_w(0)
    .px(8)
    .rounded(7)
    .border_1()
    .border_color(t.border)
    .bg(t.background)
    .child(Input.new(state).h(26).w_full().text_color(t.foreground));

export class ProjectsTab {
  init() {
    this.problem = "";
    // Made here, since Herdr allows making a text box only outside render.
    this.input = InputState.new({ placeholder: "New project" });
    this.input.on("submit", (_e, cx) => this.create(cx));
    this.renaming = null; // the id of the project whose row is a text box
    this.renameProblem = "";
    this.newName = InputState.new({ placeholder: "Project name" });
    this.newName.on("submit", (_e, cx) => this.finishRename(cx));
  }

  startRename(p, cx) {
    this.renaming = p.id;
    this.renameProblem = "";
    this.newName.set_value(p.name);
    this.newName.focus();
    cx.notify();
  }

  finishRename(cx) {
    const state = projects();
    const name = this.newName.value();
    this.renameProblem = store.nameProblem(state, name, this.renaming);
    if (!this.renameProblem) {
      save(state, store.rename(state, this.renaming, name));
      this.renaming = null;
    }
    cx.notify();
  }

  create(cx) {
    const state = projects();
    const name = this.input.value();
    this.problem = store.nameProblem(state, name);
    if (!this.problem) {
      save(state, store.add(state, name, `pr${Date.now().toString(36)}`));
      this.input.set_value("");
    }
    cx.notify();
  }

  // Main has no buttons: its name and existence are fixed.
  projectRow(t, p, spacesIn) {
    return h_flex()
      .id(`projects-row-${p.id}`)
      .h(30)
      .flex_none()
      .px(8)
      .gap(6)
      .items_center()
      .rounded(7)
      .hover((s) => s.bg(t.hover))
      .child(div().flex_1().min_w(0).truncate().text_color(t.foreground).child(p.name))
      .child(Badge(String(spacesIn)))
      .when(p.id !== store.DEFAULT.id, (el) =>
        el.child(button(t, `projects-rename-${p.id}`, "Rename", (_e, cx) => this.startRename(p, cx))).child(
          button(t, `projects-remove-${p.id}`, "Remove", (_e, cx) => {
            const now = projects();
            save(now, store.remove(now, p.id));
            cx.notify();
          }),
        ),
      );
  }

  renameRow(t, p) {
    return v_flex()
      .id(`projects-row-${p.id}`)
      .flex_none()
      .gap(3)
      .child(
        h_flex()
          .gap(6)
          .items_center()
          .child(box(t, this.newName))
          .child(button(t, "projects-rename-save", "Save", (_e, cx) => this.finishRename(cx)))
          .child(
            button(t, "projects-rename-cancel", "Cancel", (_e, cx) => {
              this.renaming = null;
              cx.notify();
            }),
          ),
      )
      .when(Boolean(this.renameProblem), (el) =>
        el.child(div().px(8).text_size(TEXT.caption).text_color(t.ansi1).child(this.renameProblem)),
      );
  }

  // `shownIn` is where the spaces list last drew each space, which puts a worktree with its main one.
  render(shownIn) {
    const t = theme();
    const state = projects();
    const sp = spaces();
    const count = (id) => sp.filter((w) => (shownIn[w.id] ?? store.projectOf(state, w.id)) === id).length;
    return v_flex()
      .id("projects-tab")
      .flex_1()
      .min_h(0)
      .px(8)
      .gap(2)
      .overflow_y_scrollbar()
      .children(
        store
          .list(state)
          .map((p) => (p.id === this.renaming ? this.renameRow(t, p) : this.projectRow(t, p, count(p.id)))),
      )
      .child(
        h_flex()
          .flex_none()
          .pt(8)
          .gap(6)
          .items_center()
          .child(box(t, this.input))
          .child(button(t, "projects-add", "Add", (_e, cx) => this.create(cx))),
      )
      .when(Boolean(this.problem), (el) =>
        el.child(div().px(8).text_size(TEXT.caption).text_color(t.ansi1).child(this.problem)),
      )
      .child(
        div()
          .px(8)
          .pt(8)
          .text_size(TEXT.caption)
          .text_color(t.dim)
          .child("In Spaces, drag a space onto a project. Removing one puts its spaces back in Main."),
      );
  }
}
