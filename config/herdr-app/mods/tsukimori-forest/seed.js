// The seed spirit: a small puffball that lives in the sidebar forest. Shake it and its seeds blow
// away, it hops, and every agent gets a new forest spirit (the salt `shared/creature.js` reads).
//
// Everything moves through native transitions between three poses, so it costs nothing while it
// sits still: rest, then `burst` (seeds out), then `drift` (seeds fading) and rest again.
import { div } from "gpui-kit";

export const SALT_KEY = "tsukimori.spirit-salt";
export const BURST_MS = 550;
export const DRIFT_MS = 500;

const PIXEL = 3;

const COLOURS = /** @satisfies {Record<"dark" | "light", Record<string, import("herdr").HexColour>>} */ ({
  dark: { h: "#8e9c8b", w: "#e6e4d0", e: "#1f2a23", s: "#7d9b68", l: "#678a58" },
  // Its hairs are darker than the pale trees behind it, or the head has no edge.
  light: { h: "#66755f", w: "#fffdf2", e: "#2c3b31", s: "#5f7f4c", l: "#6c8f5f" },
});

// `h` is the halo of fine hairs, `w` the head, `s` the stem and `l` the leaves it stands on. Small on
// purpose: a little nearer than the trees and about two fifths as tall.
const HEAD = ["..h.h..", ".wwwww.", "hwwwwwh", ".wwwww.", "hwwwwwh", ".h.h.h."];
const BARE = [".......", "...s..."]; // what is left when the seeds have gone
const STEM = ["...s...", ".l.s.l.", "..lsl.."];
const EYES = [
  [2, 2],
  [4, 2],
];
export const WIDTH = 7 * PIXEL;
export const HEIGHT = (HEAD.length + STEM.length) * PIXEL;

// Where each seed ends up, in px from the middle of the head: a loose ring, leaning downwind.
const FLIGHT = [
  [-16, -11],
  [-7, -19],
  [4, -22],
  [15, -16],
  [20, -6],
  [-19, 0],
  [11, -27],
  [-3, -30],
];

/**
 * @param {string[]} rows
 * @param {number} top
 * @param {Record<string, import("herdr").HexColour>} colours
 * @param {string} key
 */
function pixels(rows, top, colours, key) {
  return rows.flatMap((row, y) =>
    [...row].flatMap((mark, x) =>
      mark === "."
        ? []
        : [
            div()
              .id(`${key}-${x}-${y}`)
              .absolute()
              .left(x * PIXEL)
              .top((top + y) * PIXEL)
              .w(PIXEL + 0.4)
              .h(PIXEL + 0.4)
              .bg(colours[mark]),
          ],
    ),
  );
}

// `pose` is null at rest, else "burst" or "drift".
/**
 * @param {"burst" | "drift" | null} pose
 * @param {boolean} dark
 */
export function seedSpirit(pose, dark) {
  const colours = COLOURS[dark ? "dark" : "light"];
  const out = pose !== null;
  const hop = pose === "burst" ? -7 : 0;
  const head = div()
    .id("seed-head")
    .absolute()
    .left(0)
    .top(hop)
    .w(WIDTH)
    .h(HEAD.length * PIXEL)
    // The full head goes at once and grows back softly.
    .opacity(out ? 0 : 1)
    .transition("opacity", out ? 60 : 420)
    .transition("top", { duration: 260, easing: "ease-out" })
    .children(pixels(HEAD, 0, colours, "head"))
    .children(
      EYES.map(([x, y]) =>
        div()
          .id(`eye-${x}`)
          .absolute()
          .left(x * PIXEL)
          .top(y * PIXEL)
          .w(PIXEL)
          .h(PIXEL * 2)
          .bg(colours.e),
      ),
    );
  const bare = div()
    .id("seed-bare")
    .absolute()
    .left(0)
    .top(4 * PIXEL + hop)
    .w(WIDTH)
    .h(2 * PIXEL)
    .opacity(out ? 1 : 0)
    .transition("opacity", 120)
    .transition("top", { duration: 260, easing: "ease-out" })
    .children(pixels(BARE, 0, colours, "bare"));
  const seeds = FLIGHT.map(([dx, dy], i) => {
    const drift = pose === "drift" ? 1.35 : 1;
    const x = WIDTH / 2 - 1.5 + (out ? dx * drift : 0);
    const y = 3 * PIXEL + (out ? dy * drift : 0);
    /** @type {import("gpui-shell").TransitionPolicy} */
    const flight = { duration: pose === "drift" ? DRIFT_MS : BURST_MS - 90, easing: "ease-out" };
    return div()
      .id(`seed-${i}`)
      .absolute()
      .left(x)
      .top(y)
      .w(PIXEL)
      .h(PIXEL)
      .rounded(1)
      .bg(i % 3 === 0 ? colours.h : colours.w)
      .opacity(pose === "burst" ? 1 : 0)
      .transition("left", flight)
      .transition("top", flight)
      .transition("opacity", pose === "drift" ? DRIFT_MS : 80);
  });
  return div()
    .relative()
    .w(WIDTH)
    .h(HEIGHT)
    .children(pixels(STEM, HEAD.length, colours, "stem"))
    .child(bare)
    .child(head)
    .children(seeds);
}
