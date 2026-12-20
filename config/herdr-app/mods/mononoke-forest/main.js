// Draws scene.js at the foot of the sidebar, over the theme's own sidebar colour, with the seed
// spirit (seed.js) standing in it and the animals (animals.js) asleep around. Nothing is redrawn until
// something is clicked: only its width or the appearance changes it.
import { View, div } from "gpui-kit";
import { checking, nextCommand, setShared, settings } from "herdr";
import { animal, CALM_MS, MOODS, NAMES, SIZE } from "./animals.js";
import { PALETTE, scene } from "./scene.js";
import { BURST_MS, DRIFT_MS, HEIGHT, SALT_KEY, seedSpirit, WIDTH } from "./seed.js";

const PIXEL = 3; // px at zoom 1 for one pixel of the scene; the layout block is ROWS * PIXEL tall
const MARGIN = 6; // px around the seed spirit that also take a click: it is small
const STEP = 24; // px from one animal to the next

export default class Forest extends View {
  init(_props, cx) {
    this.width = 268; // the sidebar's width in the layout, until the first size report
    this.pose = null; // the seed spirit's: null at rest, else "burst" or "drift"
    this.moods = NAMES.map(() => 0); // how stirred each animal is, an index into MOODS
    this.clicks = NAMES.map(() => 0); // counted, so an older wait to settle knows it is stale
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

  excite(index, cx) {
    this.moods[index] = Math.min(MOODS.length - 1, this.moods[index] + 1);
    this.settleLater(index, cx);
    cx.notify();
  }

  settleLater(index, cx) {
    const click = ++this.clicks[index];
    cx.timer.after(CALM_MS, (cx) => {
      if (click !== this.clicks[index]) return; // clicked since
      this.moods[index] -= 1;
      cx.notify();
      if (this.moods[index] > 0) this.settleLater(index, cx);
    });
  }

  // The animals along the floor, every other one a little further back, as many as fit before `end`.
  animals(end) {
    const shown = Math.max(0, Math.min(NAMES.length, Math.floor((end - SIZE - 3) / STEP) + 1));
    const all = NAMES.slice(0, shown).map((name, index) => {
      const back = index % 2 === 1;
      const level = this.moods[index];
      return div()
        .id(`animal-${name}`)
        .absolute()
        .left(5 + index * STEP)
        .top(back ? 48 : 58)
        .w(STEP)
        .h(SIZE)
        .cursor_pointer()
        .tooltip(level === 0 ? `The ${name} is asleep` : `The ${name} is ${MOODS[level].word}`)
        .on_click((_e, cx) => this.excite(index, cx))
        .child(div().absolute().left((STEP - SIZE) / 2).child(animal(index, level, settings().dark)));
    });
    // The back row first, so the front one is drawn over it and takes the click.
    return [...all.filter((_, i) => i % 2 === 1), ...all.filter((_, i) => i % 2 === 0)];
  }

  render(cx) {
    const colours = PALETTE[settings().dark ? "dark" : "light"];
    // Near the right edge, on the scene's own pixel grid. The narrow rail has no room for it.
    const seedLeft = Math.max(0, Math.floor((this.width - WIDTH - 14) / PIXEL) * PIXEL - MARGIN);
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
      .children(this.animals(seedLeft));
  }
}
