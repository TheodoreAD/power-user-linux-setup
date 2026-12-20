// The forest's two kinds of moving light, the fireflies (fireflies.js) and the kodama (kodama.js),
// as a view of their own inside the forest (main.js). It owns the one slow timer that steps them
// (motion.js, TICK_MS) and redraws only itself when that fires, so the scene, the animals and the
// seed spirit are not rebuilt twice a second to move a few pixels of light.
import { div, View } from "gpui-kit";
import { checking, settings } from "herdr";
import { fireflies } from "./fireflies.js";
import { kodamaSpots } from "./habitats.js";
import { FLARE_MS, kodama } from "./kodama.js";
import { TICK_MS } from "./motion.js";
import { PALETTE, places } from "./scene.js";

const PIXEL = 3; // px at zoom 1 for one pixel of the scene, as in main.js

/** @typedef {{ cols: number, limit: number }} SpriteProps How wide the scene is, and how far right there is room. */

export class Sprites extends View {
  /**
   * @param {import("gpui-shell").Props | undefined} props
   * @param {import("gpui-kit").AsyncContext} cx
   */
  init(props, cx) {
    this.tick = 0; // which step of the slow motion the sprites are at
    /** @type {Map<number, { click: number }>} */
    this.flared = new Map(); // the kodama just clicked, by index, with a count to tell a stale wait
    this.update(props);
    if (checking()) return;
    cx.timer.every(TICK_MS, (cx) => {
      this.tick++;
      cx.notify();
    });
  }

  /** @param {import("gpui-shell").Props | undefined} props */
  update(props) {
    const { cols, limit } = /** @type {SpriteProps} */ (props ?? { cols: 90, limit: 233 });
    // The places depend on the width only, so they are found once per width and not per tick.
    this.fireflies = places(cols).fireflies;
    this.spots = kodamaSpots(cols, PIXEL, limit);
  }

  /**
   * @param {number} index
   * @param {import("gpui-kit").Context} cx
   */
  flare(index, cx) {
    const click = (this.flared.get(index)?.click ?? 0) + 1;
    this.flared.set(index, { click });
    cx.notify();
    cx.timer.after(FLARE_MS, (cx) => {
      if (this.flared.get(index)?.click !== click) return; // clicked since
      this.flared.delete(index);
      cx.notify();
    });
  }

  /** @param {import("gpui-kit").Context} _cx */
  render(_cx) {
    const dark = settings().dark;
    // No size of its own: it only holds the sprites, which are placed in the forest's own pixels.
    return div()
      .id("sprites")
      .absolute()
      .left(0)
      .top(0)
      .w(0)
      .h(0)
      .children(fireflies(this.fireflies, PALETTE[dark ? "dark" : "light"].spark, this.tick))
      .children(
        this.spots.map((spot, index) =>
          kodama(index, spot, this.flared.has(index), dark, (_e, cx) => this.flare(index, cx), this.tick),
        ),
      );
  }
}
