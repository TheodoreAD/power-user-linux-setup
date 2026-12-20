// Draws scene.js at the foot of the sidebar, over the theme's own sidebar colour, with the seed
// spirit (seed.js) standing in it and the animals (animals.js) asleep around. The script redraws it
// only when something is clicked, or its width or the appearance changes. The fireflies
// (fireflies.js) and the kodama (kodama.js) move by native loops, which keep the window redrawing at
// about 30 frames a second while the forest is on screen.
import { div, View } from "gpui-kit";
import { checking, nextCommand, setShared, settings } from "herdr";
import { ART, animal, CALM_MS, MOODS, NAMES, SIZE } from "./animals.js";
import { fireflies } from "./fireflies.js";
import { homes, kodamaSpots } from "./habitats.js";
import { FLARE_MS, kodama } from "./kodama.js";
import { PALETTE, places, scene } from "./scene.js";
import { BURST_MS, DRIFT_MS, HEIGHT, SALT_KEY, seedSpirit, WIDTH } from "./seed.js";

const PIXEL = 3; // px at zoom 1 for one pixel of the scene; the layout block is ROWS * PIXEL tall
const MARGIN = 6; // px around the seed spirit that also take a click: it is small
const STEP = 24; // the width of an animal's box, which takes its clicks

/** @typedef {import("gpui-kit").Context} Cx */

export default class Forest extends View {
  /**
   * @param {unknown} _props
   * @param {import("gpui-kit").AsyncContext} cx
   */
  init(_props, cx) {
    this.width = 268; // the sidebar's width in the layout, until the first size report
    /** @type {"burst" | "drift" | null} */
    this.pose = null; // the seed spirit's: null at rest, else "burst" or "drift"
    this.moods = NAMES.map(() => 0); // how stirred each animal is, an index into MOODS
    this.clicks = NAMES.map(() => 0); // counted, so an older wait to settle knows it is stale
    /** @type {Map<number, { click: number }>} */
    this.flared = new Map(); // the kodama just clicked, by index, with a count like `clicks`
    if (checking()) return;
    // `tsukimori-forest.shake`, from the palette or a key, is the same as a click.
    cx.spawn(async (cx) => {
      for (;;) if ((await nextCommand()) === "shake") this.shake(cx);
    });
  }

  /** @param {Cx} cx */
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

  /**
   * @param {number} index
   * @param {Cx} cx
   */
  excite(index, cx) {
    this.moods[index] = Math.min(MOODS.length - 1, this.moods[index] + 1);
    this.settleLater(index, cx);
    cx.notify();
  }

  /**
   * @param {number} index
   * @param {Cx} cx
   */
  settleLater(index, cx) {
    const click = ++this.clicks[index];
    cx.timer.after(CALM_MS, (cx) => {
      if (click !== this.clicks[index]) return; // clicked since
      this.moods[index] -= 1;
      cx.notify();
      if (this.moods[index] > 0) this.settleLater(index, cx);
    });
  }

  /**
   * @param {number} index
   * @param {Cx} cx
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

  // The animals where they live (habitats.js), the ones further back drawn first so the nearer take
  // the click. `end` is how far right there is room.
  /**
   * @param {number} end
   * @param {import("./habitats.js").Centre[]} kodamaAt
   */
  animals(end, kodamaAt) {
    const where = homes(NAMES, Math.ceil(this.width / PIXEL), PIXEL, end + 8, kodamaAt);
    const size = SIZE / settings().zoom; // the box of one, in the same px as the scene's
    const art = size / ART; // and one pixel of its pictures
    return NAMES.flatMap((name, index) => {
      const home = where[name];
      if (!home) return [];
      const level = this.moods[index];
      return [
        {
          feet: home.feet,
          el: div()
            .id(`animal-${name}`)
            .absolute()
            .left(home.x - STEP / 2)
            .top(home.feet - (ART - 1) * art) // the map ends a pixel above the box's foot
            .w(STEP)
            .h(size)
            .cursor_pointer()
            .tooltip(level === 0 ? `The ${name} is asleep` : `The ${name} is ${MOODS[level].word}`)
            .on_click((_e, cx) => this.excite(index, cx))
            .child(
              div()
                .absolute()
                .left((STEP - size) / 2)
                .child(animal(index, level, settings().dark)),
            ),
        },
      ];
    })
      .sort((a, b) => a.feet - b.feet)
      .map(({ el }) => el);
  }

  /** @param {Cx} _cx */
  render(_cx) {
    const colours = PALETTE[settings().dark ? "dark" : "light"];
    // Near the right edge, on the scene's own pixel grid. The narrow rail has no room for it.
    const seedLeft = Math.max(0, Math.floor((this.width - WIDTH - 14) / PIXEL) * PIXEL - MARGIN);
    const cols = Math.ceil(this.width / PIXEL);
    const kodamaAt = kodamaSpots(cols, PIXEL, seedLeft + 8);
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
        scene(cols).map(([x, y, width, key]) =>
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
      .children(fireflies(places(cols).fireflies, colours.spark))
      .children(
        kodamaAt.map((spot, index) =>
          kodama(index, spot, this.flared.has(index), settings().dark, (_e, cx) => this.flare(index, cx)),
        ),
      )
      .child(
        div()
          .id("seed-spirit")
          .absolute()
          // Its foot a little below the treeline.
          .left(seedLeft)
          .top(96 - HEIGHT - 2 * PIXEL - MARGIN)
          .w(WIDTH + 2 * MARGIN)
          .h(HEIGHT + 2 * MARGIN)
          .p(MARGIN)
          .cursor_pointer()
          .tooltip("Shake the seed spirit: new forest spirits for every agent")
          .on_click((_e, cx) => this.shake(cx))
          .when(this.width >= 60, (el) => el.child(seedSpirit(this.pose, settings().dark))),
      )
      .children(this.animals(seedLeft, kodamaAt));
  }
}
