// The kodama: small pale tree spirits that sit among the leaves, each with a soft glow that steps
// brighter and dimmer and a body that lifts a pixel of art now and then (motion.js says when). Click
// one and it hops and flares for a moment.
//
// Original little lanterns, each with a leaf-bud on its head and a hollow face. Drawn at the pose
// of the current tick and not animated between ticks; the hop of a click is one short native
// transition.
import { div } from "gpui-kit";
import { KODAMA_LEVELS, kodamaPose } from "./motion.js";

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

// One kodama, its middle at `spot` (px in the forest). `lit` is whether it was just clicked, and
// `tick` is which step of the slow motion it is at.
/**
 * @param {number} index
 * @param {import("./habitats.js").Centre} spot
 * @param {boolean} lit
 * @param {boolean} dark
 * @param {Parameters<import("gpui-kit").Element["on_click"]>[0]} onClick
 * @param {number} tick
 */
export function kodama(index, spot, lit, dark, onClick, tick) {
  const colours = COLOURS[dark ? "dark" : "light"];
  const id = `kodama-${index}`;
  const { lifted, level } = kodamaPose(index, tick);
  const glow = KODAMA_LEVELS[level];
  // Two rings, the inner brighter, so the glow fades towards its edge instead of ending.
  const body = layer(`${id}-body`)
    .top(lifted ? -PIXEL : 0)
    .child(ring(`${id}-outer`, HALO, colours).opacity(0.12 * glow))
    .child(ring(`${id}-inner`, HALO * 0.62, colours).opacity(0.2 * glow))
    .children(pixels(colours, `${id}-pixels`));
  // The hop of a click.
  const hop = layer(`${id}-hop`)
    .top(lit ? -4 : 0)
    .transition("top", { duration: 240, easing: "ease-out" })
    .child(body);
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
