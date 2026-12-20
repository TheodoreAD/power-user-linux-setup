// Where each animal of the forest lives, from where the scene (scene.js) has its trees, pools, stones
// and mushrooms: the owl on a branch, the bird on a treetop, the frog in a pool, the snail on a stone,
// and the rest on the floor, each near something and none standing in the water or on another.
// No Herdr imports, so tests/unit/test_herdr_forest.py runs it under node.
import { GROUND, places, ROWS } from "./scene.js";

/** @typedef {import("./scene.js").Tree} Tree */
/** @typedef {{ x: number, feet: number }} Spot An animal's middle and feet, in px from the forest's top left. */
/** @typedef {{ x: number, y: number }} Centre The middle of a kodama, in the same px. */

export const GAP = 24; // px between animals at about the same depth
const SAME_DEPTH = 8; // feet no further apart than this are at the same depth
const REACH = 26; // px a standing animal reaches up, so those this near in depth can hide each other
const PARTLY = 16; // px apart that animals at different depths keep, so one does not cover another
const BACK = 9; // px a second row stands behind the first, up in the undergrowth
const EDGE = 14; // px from either end that an animal's middle keeps to

// Where the kodama sit, one among the leaves of each tree (the middle of each, in px from the forest's
// top left), inside `limit`. In the first tree, on the side away from its owl's branch; in the others,
// in the smaller crown, away from the bird on the top, so neither covers an animal.
/**
 * @param {number} cols
 * @param {number} pixel
 * @param {number} limit
 * @returns {Centre[]}
 */
export function kodamaSpots(cols, pixel, limit) {
  return places(cols)
    .trees.map((tree, i) =>
      i === 0
        ? { x: (tree.x - tree.side * 5) * pixel, y: (tree.cy - 1) * pixel }
        : { x: (tree.x + tree.side * tree.radius) * pixel, y: (tree.cy + 3) * pixel },
    )
    .filter(({ x }) => x >= EDGE && x <= limit - EDGE);
}

// Each animal's middle (`x`) and feet (`feet`), in px from the forest's top left, for the names that
// have a place. `limit` is how far right there is room, the seed spirit's side. `kodama` are the
// spots from `kodamaSpots`, which the animals that choose their own place keep clear of.
/**
 * @param {string[]} names
 * @param {number} cols
 * @param {number} pixel
 * @param {number} limit
 * @param {Centre[]} [kodama]
 * @returns {Record<string, Spot>}
 */
export function homes(names, cols, pixel, limit, kodama = []) {
  const found = places(cols);
  /**
   * @template T
   * @param {T[]} list
   * @param {(place: T) => number} x
   */
  const inside = (list, x) => list.filter((place) => x(place) * pixel < limit - EDGE);
  const trees = inside(found.trees, (t) => t.x);
  const pools = inside(found.pools, (p) => p.x);
  const stones = inside(found.stones, (s) => s.x);
  const patches = inside(found.patches, (p) => p.at);
  const floor = (GROUND + 1) * pixel; // feet on the moss, in front
  const rows = [floor, floor - BACK]; // and behind, where the pools do not reach

  /** @type {Record<string, Spot>} */
  const spots = {};
  if (trees[0]) {
    const tree = trees[0];
    // On the branch under the crown, which sticks out on one side.
    spots.owl = { x: (tree.x + 2 * tree.side + 1) * pixel, feet: (tree.cy + tree.radius) * pixel };
  }
  if (trees.length) {
    // On top of the other tree, or of the same one when it is the only one, off to one side.
    const tree = trees[1] ?? trees[0];
    const aside = tree === trees[0] ? 9 : 0;
    spots.bird = { x: tree.x * pixel + aside, feet: Math.max(29, (tree.cy - tree.radius + 2) * pixel) };
  }
  if (pools[0]) spots.frog = { x: (pools[0].x + pools[0].length / 2) * pixel, feet: (ROWS - 2) * pixel };
  if (stones[0]) spots.snail = { x: (stones[0].x + stones[0].width / 2) * pixel, feet: (GROUND - 1) * pixel + 2 };

  // Open water, with a little bank, is no place to stand but the frog's.
  /** @param {number} x */
  const wet = (x) => found.pools.some((p) => x > p.x * pixel - 6 && x < (p.x + p.length) * pixel + 6);
  // A kodama's feet are the bottom of its 12 px (kodama.js), six below its middle.
  const taken = [...Object.values(spots), ...kodama.map((k) => ({ x: k.x, feet: k.y + 6 }))];
  /** @param {number} depth */
  const apart = (depth) => (depth < SAME_DEPTH ? GAP : depth < REACH ? PARTLY : 0);
  /**
   * @param {number} x
   * @param {number} feet
   */
  const free = (x, feet) =>
    x >= EDGE &&
    x <= limit - EDGE &&
    (feet !== floor || !wet(x)) &&
    taken.every((o) => Math.abs(o.x - x) >= apart(Math.abs(o.feet - feet)));
  /**
   * @param {Tree | undefined} tree
   * @param {number} aside
   */
  const tx = (tree, aside) => (tree ? tree.x * pixel + aside : null);
  // What each of the rest would like to stand beside, in px, tried in this order.
  /** @type {Record<string, number>} */
  const wanted = {
    fox: tx(trees[0], 30) ?? 40,
    mushroom: patches[0] ? (patches[0].at + 7) * pixel : 150,
    hedgehog: tx(trees[1], -30) ?? 110,
    fawn: limit - 40, // out in the open, at the clearing's far end
    sprout: stones[1] ? (stones[1].x + 1) * pixel : 190,
    owl: 60,
    bird: 100,
    frog: 150,
    snail: 170,
  };
  // Each of the rest takes the free place nearest where it would like to be, the front row before the
  // back one.
  const BEHIND_COST = 20; // px of walking that standing a row back is worth
  for (const name of names) {
    if (spots[name]) continue;
    let best = null;
    for (let x = EDGE; x <= limit - EDGE; x += 3) {
      for (const feet of rows) {
        if (!free(x, feet)) continue;
        const cost = Math.abs(x - wanted[name]) + (feet === floor ? 0 : BEHIND_COST);
        if (!best || cost < best.cost) best = { x, feet, cost };
      }
    }
    if (!best) continue;
    spots[name] = { x: best.x, feet: best.feet };
    taken.push(spots[name]);
  }
  return Object.fromEntries(names.filter((name) => spots[name]).map((name) => [name, spots[name]]));
}
