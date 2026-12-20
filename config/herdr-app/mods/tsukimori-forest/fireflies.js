// The fireflies: a point of light each, with a soft halo, that swells and fades and wanders a few
// pixels about the spot scene.js gave it. All of it is native loops (`.loop`), so no script runs per
// frame, but the window redraws while they are on screen (about 30 times a second).
//
// Slow on purpose: a swell takes three to six seconds there and back, a wander nine to sixteen.
// Every firefly has its own periods, so they drift out of step within a minute and none flashes
// with another.
import { div } from "gpui-kit";
import { chance } from "./scene.js";

const PIXEL = 3;
const HALO = 3 * PIXEL; // the halo's box, around the one pixel of light
const FAINT = 0.15; // how dim a firefly gets, and the halo's strength at its brightest

/**
 * A number from low to high, fixed by index and salt.
 * @param {number} index
 * @param {number} salt
 * @param {number} low
 * @param {number} high
 */
const between = (index, salt, low, high) => low + chance(index, salt) * (high - low);

// `list` is `places(cols).fireflies`: `{ x, y, index }` in scene pixels. `colour` is the palette's spark.
/**
 * @param {import("./scene.js").Firefly[]} list
 * @param {import("herdr").HexColour} colour
 */
export function fireflies(list, colour) {
  return list.map(({ x, y, index }) => {
    const reach = between(index, 40, 5, 9); // px it wanders sideways, each way
    const lift = between(index, 41, 3, 6); // and up and down
    const swell = { period: between(index, 42, 3500, 6500), from: FAINT, to: 1 };
    // Half of them start bright, so the forest does not all dim at the same moment.
    const glow = chance(index, 43) < 0.5 ? swell : { ...swell, from: 1, to: FAINT };
    const id = `firefly-${index}`;
    return div()
      .id(id)
      .absolute()
      .left(x * PIXEL)
      .top(y * PIXEL)
      .w(PIXEL)
      .h(PIXEL)
      .loop("left", { from: x * PIXEL - reach, to: x * PIXEL + reach, period: between(index, 44, 9000, 16000) })
      .child(
        div()
          .id(`${id}-lift`)
          .absolute()
          .left(0)
          .top(0)
          .w(PIXEL)
          .h(PIXEL)
          .loop("top", { from: -lift, to: lift, period: between(index, 45, 7000, 13000) })
          .child(
            div()
              .id(`${id}-glow`)
              .absolute()
              .left(0)
              .top(0)
              .w(PIXEL)
              .h(PIXEL)
              .loop("opacity", glow)
              .child(
                div()
                  .id(`${id}-halo`)
                  .absolute()
                  .left(-PIXEL)
                  .top(-PIXEL)
                  .w(HALO)
                  .h(HALO)
                  .rounded(HALO / 2)
                  .bg(colour)
                  .opacity(FAINT * 1.6),
              )
              .child(div().id(`${id}-core`).absolute().left(0).top(0).w(PIXEL).h(PIXEL).bg(colour)),
          ),
      );
  });
}
