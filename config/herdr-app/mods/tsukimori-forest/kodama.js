// The kodama: small pale tree spirits that sit among the leaves, each with a soft glow that swells
// and fades, and a sway too slight to see at once. Click one and it hops and flares for a moment.
//
// Original little lanterns, each with a leaf-bud on its head and a hollow face. Everything moves
// through native loops and transitions, so nothing runs per frame (see fireflies.js on the redraw).
import { div } from "gpui-kit";
import { chance } from "./scene.js";

export const FLARE_MS = 800; // how long a clicked one stays lit
const PIXEL = 3;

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

const between = (index, salt, low, high) => low + chance(index, salt) * (high - low);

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

// One kodama, its middle at `spot` (px in the forest). `lit` is whether it was just clicked.
export function kodama(index, spot, lit, dark, onClick) {
  const colours = COLOURS[dark ? "dark" : "light"];
  const id = `kodama-${index}`;
  const swell = { period: between(index, 50, 3800, 6200), from: 0.3, to: 1 };
  return div()
    .id(id)
    .absolute()
    .left(spot.x - WIDTH / 2)
    .top(spot.y - HEIGHT / 2)
    .w(WIDTH)
    .h(HEIGHT)
    .cursor_pointer()
    .tooltip(lit ? "The kodama glows" : "A kodama")
    .on_click(onClick)
    .child(
      ring(`${id}-flare`, FLARE, colours)
        .opacity(lit ? 0.4 : 0)
        .transition("opacity", lit ? 120 : 700),
    )
    .child(
      // The hop of a click.
      div()
        .id(`${id}-hop`)
        .absolute()
        .left(0)
        .top(lit ? -6 : 0)
        .w(WIDTH)
        .h(HEIGHT)
        .transition("top", { duration: 240, easing: "ease-out" })
        .child(
          div()
            .id(`${id}-sway`)
            .absolute()
            .left(0)
            .top(0)
            .w(WIDTH)
            .h(HEIGHT)
            .loop("left", { from: -1.5, to: 1.5, period: between(index, 51, 6500, 9500) })
            .child(
              div()
                .id(`${id}-bob`)
                .absolute()
                .left(0)
                .top(0)
                .w(WIDTH)
                .h(HEIGHT)
                .loop("top", { from: 0, to: -2, period: between(index, 52, 4200, 6000) })
                // Two rings, the inner brighter, so the glow fades towards its edge instead of ending.
                .child(
                  div()
                    .id(`${id}-glow`)
                    .absolute()
                    .left(0)
                    .top(0)
                    .w(WIDTH)
                    .h(HEIGHT)
                    .loop("opacity", swell)
                    .child(ring(`${id}-outer`, HALO, colours).opacity(0.12))
                    .child(ring(`${id}-inner`, HALO * 0.62, colours).opacity(0.2)),
                )
                .children(pixels(colours, `${id}-body`)),
            ),
        ),
    );
}
