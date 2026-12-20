// The kodama: small pale tree spirits that sit among the leaves, each with a soft glow that swells
// and fades, and a sway too slight to see at once. Click one and it hops and flares for a moment.
//
// Original little lanterns, each with a leaf-bud on its head and a hollow face. Everything moves
// through native loops and transitions, so nothing runs per frame (see fireflies.js on the redraw).
import { div } from "gpui-kit";
import { chance } from "./scene.js";

export const FLARE_MS = 800; // how long a clicked one stays lit
const MARGIN = 4; // px around it that also take a click: it is small
const PIXEL = 2; // smaller than the scene's 3: a kodama is 10 px wide and 12 tall (habitats.js knows)

/** @typedef {Record<string, import("herdr").HexColour>} Look */
/** @type {Record<"dark" | "light", Look>} */
const COLOURS = {
  dark: { w: "#e4ecd6", e: "#1f2a23", halo: "#d6e6c0" },
  light: { w: "#fbfcef", e: "#2c3b31", halo: "#fff3b8" },
};

// `w` is the body and `e` the hollows of its face.
const BODY = ["..w..", ".www.", "wwwww", "wewew", "wweww", ".www."];
export const WIDTH = BODY[0].length * PIXEL;
export const HEIGHT = BODY.length * PIXEL;
const HALO = 2 * WIDTH; // the glow's outer ring, around the body
const FLARE = 2.4 * WIDTH; // and the flare's, when clicked

/**
 * A number from low to high, fixed by index and salt.
 * @param {number} index
 * @param {number} salt
 * @param {number} low
 * @param {number} high
 */
const between = (index, salt, low, high) => low + chance(index, salt) * (high - low);

/**
 * @param {Look} colours
 * @param {string} id
 */
function pixels(colours, id) {
  return BODY.flatMap((row, y) =>
    [...row].flatMap((mark, x) =>
      mark === "."
        ? []
        : [
            div()
              .id(`${id}-${x}-${y}`)
              .absolute()
              .left(x * PIXEL)
              .top(y * PIXEL)
              .w(PIXEL + 0.4)
              .h(PIXEL + 0.4)
              .bg(colours[mark]),
          ],
    ),
  );
}

/**
 * @param {string} id
 * @param {number} size
 * @param {Look} colours
 */
const ring = (id, size, colours) =>
  div()
    .id(id)
    .absolute()
    .left((WIDTH - size) / 2)
    .top((HEIGHT - size) / 2)
    .w(size)
    .h(size)
    .rounded(size / 2)
    .bg(colours.halo);

// An element the size of the body, in the same place, for the layers to move separately.
/** @param {string} id */
const layer = (id) => div().id(id).absolute().left(0).top(0).w(WIDTH).h(HEIGHT);

// One kodama, its middle at `spot` (px in the forest). `lit` is whether it was just clicked.
/**
 * @param {number} index
 * @param {import("./habitats.js").Centre} spot
 * @param {boolean} lit
 * @param {boolean} dark
 * @param {Parameters<import("gpui-kit").Element["on_click"]>[0]} onClick
 */
export function kodama(index, spot, lit, dark, onClick) {
  const colours = COLOURS[dark ? "dark" : "light"];
  const id = `kodama-${index}`;
  const swell = { period: between(index, 50, 3800, 6200), from: 0.3, to: 1 };
  // Two rings, the inner brighter, so the glow fades towards its edge instead of ending.
  const glow = layer(`${id}-glow`)
    .loop("opacity", swell)
    .child(ring(`${id}-outer`, HALO, colours).opacity(0.12))
    .child(ring(`${id}-inner`, HALO * 0.62, colours).opacity(0.2));
  const bob = layer(`${id}-bob`)
    .loop("top", { from: 0, to: -1.5, period: between(index, 52, 4200, 6000) })
    .child(glow)
    .children(pixels(colours, `${id}-body`));
  const sway = layer(`${id}-sway`)
    .loop("left", { from: -1, to: 1, period: between(index, 51, 6500, 9500) })
    .child(bob);
  // The hop of a click.
  const hop = layer(`${id}-hop`)
    .top(lit ? -4 : 0)
    .transition("top", { duration: 240, easing: "ease-out" })
    .child(sway);
  const flare = ring(`${id}-flare`, FLARE, colours)
    .opacity(lit ? 0.4 : 0)
    .transition("opacity", lit ? 120 : 700);
  return div()
    .id(id)
    .absolute()
    .left(spot.x - WIDTH / 2 - MARGIN)
    .top(spot.y - HEIGHT / 2 - MARGIN)
    .w(WIDTH + 2 * MARGIN)
    .h(HEIGHT + 2 * MARGIN)
    .cursor_pointer()
    .tooltip(lit ? "The kodama glows" : "A kodama")
    .on_click(onClick)
    .child(layer(`${id}-box`).left(MARGIN).top(MARGIN).child(flare).child(hop));
}
