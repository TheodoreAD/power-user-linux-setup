// Draws scene.js at the foot of the sidebar, over the theme's own sidebar colour. Nothing moves
// and nothing polls: it redraws only when its width or the appearance changes.
import { View, div } from "gpui-kit";
import { settings } from "herdr";
import { PALETTE, scene } from "./scene.js";

const PIXEL = 3; // px at zoom 1 for one pixel of the scene; the layout block is ROWS * PIXEL tall

export default class Forest extends View {
  init() {
    this.width = 268; // the sidebar's width in the layout, until the first size report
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
      );
  }
}
