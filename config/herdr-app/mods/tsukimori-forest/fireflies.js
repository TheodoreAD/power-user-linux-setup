// The fireflies: a point of light each, with a soft halo, at the pose motion.js gives them at this
// tick. They hop a pixel of art and glow in steps, and nothing moves between ticks, so the
// window is not redrawn for them.
import { div } from "gpui-kit";
import { FIREFLY_LEVELS, fireflyPose } from "./motion.js";

const PIXEL = 3;
const HALO = 3 * PIXEL; // the halo's box, around the one pixel of light
const HALO_STRENGTH = 0.24; // of the light's own opacity

/**
 * @param {import("./scene.js").Firefly[]} list
 * @param {import("herdr").HexColour} colour
 * @param {number} tick
 */
export function fireflies(list, colour, tick) {
  return list.map(({ x, y, index }) => {
    const { dx, dy, level } = fireflyPose(index, tick);
    const id = `firefly-${index}`;
    return div()
      .id(id)
      .absolute()
      .left((x + dx) * PIXEL)
      .top((y + dy) * PIXEL)
      .w(PIXEL)
      .h(PIXEL)
      .opacity(FIREFLY_LEVELS[level])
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
          .opacity(HALO_STRENGTH),
      )
      .child(div().id(`${id}-core`).absolute().left(0).top(0).w(PIXEL).h(PIXEL).bg(colour));
  });
}
