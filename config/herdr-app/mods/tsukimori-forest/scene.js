// The forest at the foot of the sidebar, as pixel art: original trees, moss, a stream and fireflies.
// No Herdr imports, so tests/unit/test_herdr_forest.py runs it under node.
//
// Everything is placed by its own index, never by the width, so a wider sidebar shows more forest to
// the right and leaves what was there alone.

export const ROWS = 32;

// Muted on purpose: the sidebar keeps the theme's own colours, and the forest sits on them.
export const PALETTE = /** @satisfies {Record<"dark" | "light", Record<string, import("herdr").HexColour>>} */ ({
  dark: {
    far: "#26332f",
    mid: "#34493d",
    near: "#46664a",
    leaf: "#678a58",
    trunk: "#54463a",
    moss: "#3d5a3f",
    water: "#3f5f73",
    glint: "#9fc2d4",
    stone: "#595f64",
    cap: "#a8695a",
    stem: "#c4bca6",
    spark: "#d6cf7c",
    moon: "#e3dfc3",
    moonlit: "#f2efd9",
    haze: "#2f403e",
  },
  light: {
    far: "#d3ddd5",
    mid: "#adc2ad",
    near: "#85a482",
    leaf: "#a9c48c",
    trunk: "#927d68",
    moss: "#97b088",
    water: "#9bbdd1",
    glint: "#e9f4f9",
    stone: "#adb2b5",
    cap: "#c07c69",
    stem: "#ded6c2",
    spark: "#c2a93e",
    moon: "#e6d9a4",
    moonlit: "#f1e8c0",
    haze: "#e4e8d0",
  },
});

export const GROUND = ROWS - 5;

/** @typedef {keyof typeof PALETTE.dark} Key A colour of the palette, by name. */
/** @typedef {[x: number, y: number, width: number, key: Key]} Run One colour over `width` pixels of a row. */
/** @typedef {{ x: number, cy: number, radius: number, side: number }} Tree A broadleaf: its trunk's column, its crown's row and size, and the side its branch is on. */
/** @typedef {{ x: number, length: number }} Pool */
/** @typedef {{ x: number, width: number }} Stone */
/** @typedef {{ at: number }} Patch Where a patch of mushrooms starts. */
/** @typedef {{ x: number, y: number, index: number }} Firefly */
/** @typedef {{ trees: Tree[], pools: Pool[], stones: Stone[], patches: Patch[], fireflies: Firefly[] }} Places */

// A number in [0, 1) that depends only on its two arguments.
/**
 * @param {number} index
 * @param {number} salt
 */
export function chance(index, salt) {
  let n = Math.imul(index + 1, 374761393) ^ Math.imul(salt + 1, 668265263);
  n = Math.imul(n ^ (n >>> 13), 1274126177);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}

/**
 * A whole number from `low` to `high`, both included.
 * @param {number} index
 * @param {number} salt
 * @param {number} low
 * @param {number} high
 */
const between = (index, salt, low, high) => low + Math.floor(chance(index, salt) * (high - low + 1));

// Calls `draw(index, x)` for something that recurs every `spacing` columns, jittered.
/**
 * @param {number} cols
 * @param {number} spacing
 * @param {number} salt
 * @param {(index: number, x: number) => void} draw
 */
function every(cols, spacing, salt, draw) {
  for (let i = 0; i * spacing < cols + spacing; i++) {
    draw(i, i * spacing + between(i, salt, 0, spacing >> 1));
  }
}

/**
 * @param {number} cols
 * @returns {{ grid: (Key | null)[][], places: Places }}
 */
function paint(cols) {
  /** @type {(Key | null)[][]} */
  const grid = Array.from({ length: ROWS }, () => new Array(cols).fill(null));
  // Where things stand, in columns and rows, for whatever lives among them (habitats.js).
  /** @type {Places} */
  const places = { trees: [], pools: [], stones: [], patches: [], fireflies: [] };
  /**
   * @param {number} x
   * @param {number} y
   * @param {Key} key
   */
  const dot = (x, y, key) => {
    if (x >= 0 && x < cols && y >= 0 && y < ROWS) grid[y][x] = key;
  };
  /**
   * @param {number} x
   * @param {number} y
   * @param {number} width
   * @param {Key} key
   */
  const row = (x, y, width, key) => {
    for (let i = 0; i < width; i++) dot(x + i, y, key);
  };
  /**
   * @param {number} x
   * @param {number} height
   * @param {Key} key
   */
  const conifer = (x, height, key) => {
    const top = GROUND - height;
    for (let y = 0; y < height - 2; y++) {
      // Tiers: the width steps back in every third row.
      const half = Math.max(0, Math.floor((y + 1) / 2) - (y % 3 === 0 ? 1 : 0));
      row(x - half, top + y, 2 * half + 1, key);
    }
    row(x, GROUND - 2, 1, "trunk");
    row(x, GROUND - 1, 1, "trunk");
  };

  // The moon, behind everything, in the open sky between two trees. A fixed place counted from the
  // left, like the rest, so a wider sidebar does not move it. A pale disc with one ring of haze.
  const MOON = { x: 56, y: 6, radius: 4 };
  for (let dy = -MOON.radius - 1; dy <= MOON.radius + 1; dy++) {
    for (let dx = -MOON.radius - 1; dx <= MOON.radius + 1; dx++) {
      const d = dx * dx + dy * dy;
      if (d <= MOON.radius * MOON.radius + 1)
        dot(MOON.x + dx, MOON.y + dy, dx + dy < -MOON.radius ? "moonlit" : "moon");
      else if (d <= (MOON.radius + 1) * (MOON.radius + 1) + 1) dot(MOON.x + dx, MOON.y + dy, "haze");
    }
  }

  // The far treeline, one low jagged band.
  every(cols, 5, 1, (i, x) => conifer(x, between(i, 2, 9, 15), "far"));
  every(cols, 14, 3, (i, x) => conifer(x, between(i, 4, 11, 21), "mid"));

  // Undergrowth, so no sky shows between the trunks.
  for (let x = 0; x < cols; x++) {
    const height = 2 + (chance(x >> 2, 22) < 0.5 ? 1 : 0) + (chance(x >> 1, 23) < 0.3 ? 1 : 0);
    for (let y = GROUND - height; y < GROUND; y++) dot(x, y, "far");
  }

  // A lobe of leaves: an oval wider than tall, with a ragged edge, lit from the upper left.
  /**
   * @param {number} cx
   * @param {number} cy
   * @param {number} radius
   * @param {number} seed
   */
  const crown = (cx, cy, radius, seed) => {
    for (let dy = -radius; dy <= radius; dy++) {
      for (let dx = -radius - 3; dx <= radius + 3; dx++) {
        const reach = (dx * dx) / 1.8 + dy * dy + chance(seed * 997 + dx * 31 + dy, 8) * radius * 2;
        if (reach > radius * radius) continue;
        const lit = dx + dy * 2 < -radius && chance(seed * 613 + dx * 17 + dy, 9) < 0.45;
        dot(cx + dx, cy + dy, lit ? "leaf" : "near");
      }
    }
  };

  // A few old broadleaf trees, each a main crown and a smaller one to a side, on a flared trunk.
  every(cols, 41, 5, (i, x) => {
    const radius = between(i, 6, 5, 8);
    const cy = GROUND - radius - between(i, 7, 7, 10);
    const side = chance(i, 24) < 0.5 ? -1 : 1;
    places.trees.push({ x, cy, radius, side });
    for (let y = cy + radius - 2; y < GROUND; y++) row(x - 1, y, 3, "trunk");
    row(x - 3, GROUND - 1, 7, "trunk");
    row(x + 2 * side, cy + radius, 2, "trunk");
    crown(x + side * radius, cy + between(i, 25, 2, 4), radius - 2, i + 101);
    crown(x, cy, radius, i);
  });

  // The mossy floor, uneven on top, with tufts.
  for (let x = 0; x < cols; x++) {
    const top = GROUND + (chance(x >> 2, 10) < 0.35 ? -1 : 0);
    for (let y = top; y < ROWS; y++) dot(x, y, "moss");
    if (chance(x, 11) < 0.18) dot(x, top - 1, "leaf");
    if (chance(x, 12) < 0.12) dot(x, between(x, 13, top + 1, ROWS - 1), "near");
  }

  // Pools of a stream across the floor, of uneven length and not at every step.
  every(cols, 34, 14, (i, x) => {
    if (chance(i, 26) < 0.4) return;
    const length = between(i, 15, 11, 24);
    places.pools.push({ x, length });
    row(x + between(i, 27, 1, 4), ROWS - 4, length - between(i, 28, 4, 7), "water");
    row(x, ROWS - 3, length, "water");
    row(x + between(i, 29, 0, 3), ROWS - 2, length - 4, "water");
    row(x + between(i, 16, 2, 5), ROWS - 3, between(i, 30, 2, 3), "glint");
    if (length > 17) row(x + between(i, 17, 9, 13), ROWS - 2, 2, "glint");
  });

  // Mossy stones, and now and then a pair of mushrooms.
  every(cols, 29, 18, (i, x) => {
    const width = between(i, 31, 3, 6);
    places.stones.push({ x, width });
    row(x + 1, GROUND - 1, width - 2, "stone");
    row(x, GROUND, width, "stone");
    row(x + 1, GROUND - 2, between(i, 32, 1, 2), "moss");
  });
  every(cols, 47, 19, (i, x) => {
    const at = x + between(i, 33, 6, 18);
    places.patches.push({ at });
    row(at + 1, GROUND - 2, 1, "cap");
    row(at, GROUND - 1, 3, "cap");
    dot(at + 1, GROUND, "stem");
    if (chance(i, 34) < 0.6) {
      row(at + 4, GROUND - 1, 2, "cap");
      dot(at + 4, GROUND, "stem");
    }
  });

  // Fireflies, in the open air only. Not painted here: they glow and drift, so main.js draws each as
  // an element of its own (fireflies.js) at the place recorded.
  every(cols, 9, 20, (i, x) => {
    const y = between(i, 21, 2, GROUND - 8);
    if (x < cols && !grid[y][x]) places.fireflies.push({ x, y, index: i });
  });
  return { grid, places };
}

/** @type {{ cols: number, painted: ReturnType<typeof paint> } | null} */
let last = null;

// The picture `cols` wide, painted once and kept until the width changes. One render asks for it three
// times (the scene, the kodama, the animals), Herdr ends a render of about 50 ms, and one painting
// takes 3 to 4 ms there. Read it, never change it.
/** @param {number} cols */
function picture(cols) {
  if (last?.cols !== cols) last = { cols, painted: paint(cols) };
  return last.painted;
}

// The scene `cols` wide as `[x, y, width, palette key]` runs of one colour.
/**
 * @param {number} cols
 * @returns {Run[]}
 */
export function scene(cols) {
  /** @type {Run[]} */
  const runs = [];
  if (cols < 1) return runs;
  picture(cols).grid.forEach((line, y) => {
    let start = 0;
    for (let x = 1; x <= cols; x++) {
      if (line[x] === line[start]) continue;
      if (line[start]) runs.push([start, y, x - start, line[start]]);
      start = x;
    }
  });
  return runs;
}

// Where its trees, pools, stones, mushroom patches and fireflies are, whatever the width.
/** @param {number} cols */
export const places = (cols) => picture(cols).places;
