// Herdr sessions: saves every space, tab and split, and the Claude Code session in each pane,
// every 2 minutes, and rebuilds them after a reboot: it offers that by itself once per boot, and
// Restore sessions in the command palette does it any time.
// After each save, namer.py renames the tabs whose sessions have moved on to other work; it is on
// unless turned off from the palette.
// The work is done by herdr_sessions.py beside this file, which also runs from a terminal; its
// docstring says what is saved and where. This mod only schedules it and shows the result.
//
// Two copies: one in the layout (a status bar block) that saves and handles the palette
// commands, and the confirm dialog it opens, with props { dialog: true, text }.

import { h_flex, v_flex } from "gpui-base";
import { div, View } from "gpui-kit";
import { appHome, checking, closeOverlay, exec, nextCommand, notify, openOverlay, props, run, theme } from "herdr";

const SAVE_EVERY_MS = 120_000;
const NAMING_OFF = "naming-off";

/** @typedef {import("herdr").ExecResult} ExecResult */
/** @typedef {import("herdr").HexColour} HexColour */
/** @typedef {import("gpui-kit").Context} Cx */
/** @typedef {{ dialog?: boolean, text?: string, overlay: string }} Props What the layout or openOverlay gave this copy. */

// props() is typed `any` by Herdr; it is an object, or nothing, and these are its keys.
const viewProps = () => /** @type {Props} */ (props() ?? {});

// uv picks a Python of at least the helper's floor on every OS. A bare `python` won't do: on
// Windows it can be a PowerShell shim, which exec cannot start.
/** @param {string[]} args */
function helper(...args) {
  return python("herdr_sessions.py", ...args);
}

/**
 * @param {string} file
 * @param {string[]} args
 */
function python(file, ...args) {
  const script = `${appHome()}/mods/herdr-sessions/${file}`;
  return exec("uv", ["run", "--no-project", "--python", ">=3.11", "--color", "never", script, ...args], {
    timeout: 600_000,
  });
}

/** @param {ExecResult} r */
function firstLine(r) {
  return (r.stderr.trim() || r.stdout.trim()).split("\n").pop() ?? `exit code ${r.code}`;
}

export default class HerdrSessions extends View {
  /**
   * @param {unknown} _props
   * @param {import("gpui-kit").AsyncContext} cx
   */
  init(_props, cx) {
    // props(), not init's argument: an overlay's props reach the view through props() only. A
    // dialog copy that took itself for the status bar copy would start a second save timer and a
    // second command loop, and Restore would then run twice.
    this.handle = cx.focus_handle();
    if (viewProps().dialog) {
      this.handle.focus();
      return;
    }
    this.label = "sessions: not saved yet";
    this.failed = false;
    this.busy = false;
    this.naming = false;
    if (checking()) return;
    cx.timer.every(SAVE_EVERY_MS, (cx) => this.save(cx, false));
    this.save(cx, false);
    this.offerOnce(cx);
    cx.spawn(async (cx) => {
      for (;;) {
        const command = await nextCommand();
        if (command === "save") this.save(cx, true);
        else if (command === "restore") this.preview(cx);
        else if (command === "restore-now") this.restore(cx);
        else if (command === "name-now") this.name(cx, true);
        else if (command === "toggle-naming") this.toggleNaming(cx);
      }
    });
  }

  /**
   * @param {Cx} cx
   * @param {boolean} announce
   */
  save(cx, announce) {
    if (this.busy) return;
    this.busy = true;
    cx.spawn(async (cx) => {
      const r = await helper("save");
      this.busy = false;
      const time = new Date().toTimeString().slice(0, 5);
      this.failed = r.code !== 0;
      this.label = this.failed ? `sessions: ${firstLine(r)}` : `sessions saved ${time}`;
      if (announce)
        notify({
          title: this.failed ? "Save failed" : "Sessions saved",
          body: firstLine(r),
          level: this.failed ? "error" : "success",
        });
      cx.notify();
      this.name(cx, false);
    });
  }

  // `asked` is from the palette: it names every session now, even while the timer's naming is off.
  /**
   * @param {Cx} cx
   * @param {boolean} asked
   */
  name(cx, asked) {
    if (this.naming || (!asked && localStorage.getItem(NAMING_OFF))) return;
    this.naming = true;
    cx.spawn(async () => {
      const r = await python("namer.py", ...(asked ? ["--force"] : []));
      this.naming = false;
      if (r.code !== 0) console.warn(`herdr-sessions: naming: ${firstLine(r)}`);
      if (!asked) return;
      const renamed = r.stdout.split("\n").filter((l) => l.includes(" -> ")).length;
      notify({
        title: r.code !== 0 ? "Naming failed" : "Sessions named",
        body: r.code !== 0 ? firstLine(r) : `${renamed} renamed`,
        level: r.code !== 0 ? "error" : "success",
      });
    });
  }

  /** @param {Cx} cx */
  toggleNaming(cx) {
    const off = !localStorage.getItem(NAMING_OFF);
    if (off) localStorage.setItem(NAMING_OFF, "1");
    else localStorage.removeItem(NAMING_OFF);
    notify({
      title: off ? "Auto-naming off" : "Auto-naming on",
      body: off ? "Tabs keep the names they have" : "Tabs follow their sessions' latest work",
      level: "info",
    });
    if (!off) this.name(cx, false);
  }

  // After a boot, open the Restore dialog by itself when there is something to restore. The
  // helper answers nonzero only once per boot, so a mod reload or a reopened window doesn't ask
  // again; Restore sessions in the palette still works any time.
  /** @param {Cx} cx */
  offerOnce(cx) {
    cx.spawn(async (cx) => {
      const r = await helper("pending", "--once");
      if (r.code === 0 && parseInt(r.stdout.trim(), 10) > 0) this.preview(cx);
    });
  }

  /** @param {Cx} cx */
  preview(cx) {
    cx.spawn(async () => {
      const r = await helper("restore", "--dry-run");
      if (r.code !== 0) {
        notify({ title: "Nothing to restore", body: firstLine(r), level: "warning" });
        return;
      }
      openOverlay({
        mod: "herdr-sessions",
        kind: "dialog",
        width: 620,
        height: 460,
        props: { dialog: true, text: r.stdout },
      });
    });
  }

  /** @param {Cx} cx */
  restore(cx) {
    if (this.busy) return;
    this.busy = true;
    notify({ title: "Restoring sessions", body: "Starting each terminal a moment apart", level: "info" });
    cx.spawn(async (cx) => {
      const r = await helper("restore");
      this.busy = false;
      const failures = r.stdout.split("\n").filter((l) => l.includes("failed:"));
      notify({
        title: r.code !== 0 || failures.length ? "Restore had problems" : "Sessions restored",
        body: failures[0]?.trim() ?? firstLine(r),
        level: r.code !== 0 || failures.length ? "error" : "success",
      });
      cx.notify();
    });
  }

  confirm() {
    closeOverlay(viewProps().overlay);
    run("herdr-sessions.restore-now");
  }

  /** @param {Cx} _cx */
  render(_cx) {
    const t = theme();
    const p = viewProps();
    if (p.dialog) return this.dialog(t, p);
    return h_flex()
      .id("herdr-sessions")
      .size_full()
      .px(12)
      .items_center()
      .justify_end()
      .bg(t.chrome)
      .border_t(1)
      .border_color(t.border)
      .text_size(11.8)
      .text_color(this.failed ? t.blocked : t.dim)
      .cursor_pointer()
      .on_click(() => run("herdr-sessions.restore"))
      .child(div().truncate().child(this.label));
  }

  /**
   * @param {Record<string, HexColour>} t
   * @param {Props} p
   */
  dialog(t, p) {
    /**
     * @param {string} id
     * @param {string} label
     * @param {HexColour} bg
     * @param {HexColour} fg
     * @param {() => void} onClick
     */
    const button = (id, label, bg, fg, onClick) =>
      h_flex()
        .id(id)
        .h(32)
        .px(14)
        .items_center()
        .rounded(8)
        .border_1()
        .border_color(id === "no" ? t.input : bg)
        .bg(bg)
        .text_color(fg)
        .cursor_pointer()
        .hover((s) => s.opacity(0.88))
        .on_click(onClick)
        .child(label);
    return v_flex()
      .id("herdr-sessions-dialog")
      .track_focus(this.handle)
      .on_key_down((e, cx) => {
        if (e.key === "enter") this.confirm();
        else if (e.key === "escape") closeOverlay(viewProps().overlay);
        else return;
        cx.stop_propagation();
      })
      .size_full()
      .min_h(0)
      .p(18)
      .gap(12)
      .rounded(8)
      .bg(t.popover)
      .text_size(13)
      .child(div().text_size(15).font_semibold().text_color(t.foreground).child("Restore sessions?"))
      .child(
        v_flex()
          .id("plan")
          .flex_1()
          .min_h(0)
          .overflow_y_scrollbar()
          .text_size(12)
          .text_color(t.muted)
          .children(
            (p.text ?? "")
              .trimEnd()
              .split("\n")
              .map((line, i) =>
                div()
                  .id(`l${i}`)
                  .pl(line.search(/\S|$/) * 7)
                  .child(line.trim() || " "),
              ),
          ),
      )
      .child(
        h_flex()
          .justify_end()
          .gap(8)
          .text_size(12)
          .child(button("no", "Cancel", t.raised, t.foreground, () => closeOverlay(viewProps().overlay)))
          .child(button("yes", "Restore", t.solid, t.solid_foreground, () => this.confirm())),
      );
  }
}
