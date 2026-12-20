// Tiny original pixel creatures that mark where one turn ends and the next begins. What a turn
// cost picks which one, so a costly turn stands out by size and temper: a sprout, a mushroom, a
// moth, a fox, a boar, a bear and, rarely, a stag spirit of our own. Their colours come from the
// sidebar forest and leave the theme's own alone. The steps are fixed dollar amounts, chosen so
// each creature is about half as common as the one below it. Over 1,875 turns in 135 days
// (2026-12-20) they came up 41, 23, 17, 10, 5, 2.6 and 1.3 times in a hundred.
import { div } from "gpui-kit";
import { settings } from "herdr";

const PIXEL = 2; // px for one pixel

const PALETTE = {
  // Leaf, moss, stem, cap, firefly, orange, white, deep hide; then the boar's browns (b, u, h), ruff
  // (e), snout (n) and dark (k), its eye (r); the bear's blue-greys (g, j, i) and muzzle (t); ivory
  // (q); the stag's coat (x, y) and the light in its antlers (l, p).
  dark: {
    a: "#678a58", m: "#3d5a3f", s: "#c4bca6", c: "#a8695a", f: "#d6cf7c", o: "#c9824f", w: "#e6e4d0", d: "#7d6f9b",
    b: "#a5764f", u: "#6d4a36", h: "#c99a68", e: "#d9c7a0", n: "#d68f86", k: "#2a211c", r: "#ff6a4d",
    g: "#6f7690", j: "#98a0bd", i: "#474c63", t: "#cbb18c", q: "#f2efdc",
    x: "#f2efdc", y: "#c4bca6", l: "#bfeee0", p: "#7fcfc0",
  },
  light: {
    a: "#6f9157", m: "#97b088", s: "#927d68", c: "#c07c69", f: "#c2a93e", o: "#b96a35", w: "#f7f1e1", d: "#564977",
    b: "#87603f", u: "#543625", h: "#a87a4c", e: "#6e573c", n: "#c47068", k: "#241b16", r: "#c2301f",
    g: "#4f566f", j: "#6d7591", i: "#31364a", t: "#b9986c", q: "#bfae84",
    x: "#cdbd98", y: "#8f7d5f", l: "#2f9c8a", p: "#1f6f63",
  },
};

// Least cost first. `from` is a turn's cost in USD at list prices.
export const CREATURES = [
  {
    from: 0,
    name: "a sprout",
    rows: [".........", "..aa.aa..", "...a.a...", "....a....", "....s....", "..mmmmm.."],
  },
  {
    from: 0.25,
    name: "a mushroom",
    rows: ["...cccc..", "..cscccc.", ".ccccccsc", "....sss..", "....sss..", ".a..sss..", "mmmmmmmm."],
  },
  {
    from: 0.75,
    name: "a moth",
    rows: ["s.......s", "ss..d..ss", "sss.d.sss", ".ssfdfss.", "..ssdss..", ".ss.d.ss.", "....f....", "mmmmmmmmm"],
  },
  {
    from: 2,
    name: "a fox",
    rows: [
      ".o.......o..",
      ".oo.....oo..",
      ".owo...owo..",
      ".ooooooooo..",
      ".odooooodo..",
      "..wwooooww..",
      "...wwdww....",
      "....www..oo.",
      "...ooooooow.",
      "..mmmmmmmmmm",
    ],
  },
  {
    from: 5,
    name: "a boar",
    rows: [
      ".........e..e..e...........",
      ".........ee.ee.ee..........",
      "........eeeeeeeee..........",
      "......uueeeeeeeee..u.......",
      "....uuuuuuuuuuuuu.uu.......",
      "..uuuuuuuuuuuuuuuuuuu......",
      "..hhhhhhhhhhhhbubbbbbb.....",
      ".hbbbbbbbbbbbbubbbbbbb.....",
      "khbbbbbbbbbbbbubbbkrbbb....",
      "k.bbbbbbbbbbbbubbbbbbbbb...",
      "..bbbbbbbbbbbbubbbbbbbbnn..",
      "..bbbbbbbbbbbbbubbbbbbnkn.q",
      "..ubbbbuuuuubbbbubbbbbnnn.q",
      "...uubu......bbb.uubbbuu.qq",
      "...bb.bb.....bb.bb..qqqqq..",
      "...bb.bb.....bb.bb.........",
      "...kk.kk.....kk.kk.........",
      "mmmmmmmmmmmmmmmmmmmmmmmmmmm",
    ],
  },
  {
    from: 12,
    name: "a bear",
    rows: [
      "...gg......gg....",
      "..gjjg....gjjg...",
      "..gjjggggggjjg...",
      "...gjjjjjjjjg....",
      "..gjjjjjjjjjjg...",
      "..gjrjjjjjjrjg...",
      "..gjjttttttjjg...",
      "...gttkkkkttg....",
      "q..gtttkkttig..q.",
      "qg..gtqttqtg..gq.",
      "ggg.ggttttgg.ggg.",
      ".gggjggggggjggg..",
      "..ggjqqqqqqjgg...",
      "...gjjqqqqjjg....",
      "...gjjjqqjjjg....",
      "...gggggggggg....",
      "...ggg....ggg....",
      "..qgig....gigq...",
      "mmmmmmmmmmmmmmmmm",
    ],
  },
  {
    from: 30,
    name: "the stag spirit",
    rows: [
      "......l........l...l...",
      "..l...l....l...l..l....",
      "...l..l...l....l.l.....",
      "....l.ll.l......ll...l.",
      "......ll........lll....",
      ".......ll......ll......",
      "........plll..ll.......",
      "..........ppllp..yy....",
      "...........xxxxxxxy....",
      "...........xxxxlxxxxx..",
      "..........yxxxxxxxxxk..",
      "..........xxxxxxyyyy...",
      "........yxxxxx.........",
      "..x.yyyyxxxxxx.........",
      "..xxxxxxxxxxxxxx.......",
      "...yxxxxxxxxxxxx.......",
      "...yyxxyyyyyyxxxx......",
      "...yy.y......y.yy......",
      "...y..y......y..y......",
      ".f.y..y..a...y..y..a..f",
      "aaakmmkaaamaakmmkmaaaam",
    ],
  },
];

export const creatureFor = (usd) => CREATURES.findLast((c) => (usd ?? 0) >= c.from) ?? CREATURES[0];

export function sprig(usd) {
  const { rows } = creatureFor(usd);
  const colours = PALETTE[settings().dark ? "dark" : "light"];
  const runs = [];
  rows.forEach((row, y) => {
    for (let x = 0; x < row.length; ) {
      let end = x + 1;
      while (row[end] === row[x]) end += 1;
      if (row[x] !== ".") runs.push([x, y, end - x, row[x]]);
      x = end;
    }
  });
  return div()
    .flex_none()
    .relative()
    .w(rows[0].length * PIXEL)
    .h(rows.length * PIXEL)
    .children(
      runs.map(([x, y, width, key]) =>
        // A third of a pixel of overlap hides seams at a fractional zoom.
        div()
          .absolute()
          .left(x * PIXEL)
          .top(y * PIXEL)
          .w(width * PIXEL + 0.3)
          .h(PIXEL + 0.3)
          .bg(colours[key]),
      ),
    );
}
