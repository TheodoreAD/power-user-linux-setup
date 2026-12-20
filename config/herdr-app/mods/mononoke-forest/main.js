// Draws scene.js at the foot of the sidebar, over the theme's own sidebar colour, with the seed
// spirit (seed.js) standing in it. Nothing moves or polls until the spirit is clicked: it redraws
// only when its width or the appearance changes.
import { View, div } from "gpui-kit";
import { checking, nextCommand, setShared, settings } from "herdr";
import { PALETTE, scene } from "./scene.js";
import { BURST_MS, DRIFT_MS, HEIGHT, SALT_KEY, seedSpirit, WIDTH } from "./seed.js";

const PIXEL = 3; // px at zoom 1 for one pixel of the scene; the layout block is ROWS * PIXEL tall
const MARGIN = 6; // px around the seed spirit that also take a click: it is small

export default class Forest extends View {
  init(_props, cx) {
    this.width = 268; // the sidebar's width in the layout, until the first size report
    this.pose = null; // the seed spirit's: null at rest, else "burst" or "drift"
    if (checking()) return;
    // `mononoke-forest.shake`, from the palette or a key, is the same as a click.
    cx.spawn(async (cx) => {
      for (;;) if ((await nextCommand()) === "shake") this.shake(cx);
    });
  }

  shake(cx) {
    if (this.pose) return;
    setShared(SALT_KEY, Date.now().toString(36));
    this.pose = "burst";
    cx.notify();
    cx.timer.after(BURST_MS, (cx) => {
      this.pose = "drift";
      cx.notify();
      cx.timer.after(DRIFT_MS, (cx) => {
        this.pose = null;
        cx.notify();
      });
    });
  }

  render(cx) {
    const colours = PALETTE[settings().dark ? "dark" : "light"];
    return div()
      .id("forest")
      .size_full()
      .relative()
      .overflow_hidden()
      .on_size_change((size, cx) => {
        this.width = size.width / settings().zoom;
        cx.notify();
      })
      .children(
        scene(Math.ceil(this.width / PIXEL)).map(([x, y, width, key]) =>
          // Half a pixel of overlap hides seams at a fractional zoom.
          div()
            .absolute()
            .left(x * PIXEL)
            .top(y * PIXEL)
            .w(width * PIXEL + 0.5)
            .h(PIXEL + 0.5)
            .bg(colours[key]),
        ),
      )
      .child(
        div()
          .id("seed-spirit")
          .absolute()
          // Near the right edge, on the scene's own pixel grid, its foot a little below the treeline.
          // The narrow rail has no room for it.
          .left(Math.max(0, Math.floor((this.width - WIDTH - 14) / PIXEL) * PIXEL - MARGIN))
          .top(96 - HEIGHT - 2 * PIXEL - MARGIN)
          .w(WIDTH + 2 * MARGIN)
          .h(HEIGHT + 2 * MARGIN)
          .p(MARGIN)
          .cursor_pointer()
          .tooltip("Shake the seed spirit: new forest spirits for every agent")
          .on_click((_e, cx) => this.shake(cx))
          .when(this.width >= 60, (el) => el.child(seedSpirit(this.pose, settings().dark))),
      );
  }
}
