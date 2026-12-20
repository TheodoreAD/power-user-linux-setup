// Tiny original pixel creatures that mark where one turn ends and the next begins. What a turn
// cost picks which one, so a costly turn stands out by size and temper: a sprout, a mushroom, a
// moth, a fox, a boar, a horned beast. Their colours come from the sidebar forest and leave the
// theme's own alone.
import { div } from "gpui-kit";
import { settings } from "herdr";

const PIXEL = 2; // px for one pixel

const PALETTE = {
  // leaf, moss, stem, cap, firefly, orange, white, brown, eye, deep hide
  dark: { a: "#678a58", m: "#3d5a3f", s: "#c4bca6", c: "#a8695a", f: "#d6cf7c", o: "#c9824f", w: "#e6e4d0", b: "#8c6a52", r: "#e0605a", d: "#7d6f9b" },
  light: { a: "#6f9157", m: "#97b088", s: "#927d68", c: "#c07c69", f: "#c2a93e", o: "#b96a35", w: "#f7f1e1", b: "#7a5a43", r: "#b8342f", d: "#564977" },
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
    from: 1.5,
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
    from: 3,
    name: "a boar",
    rows: [
      "...bbbbbbb...",
      "..bbbbbbbbb..",
      ".bbbbbbbbbbb.",
      "bbrbbbbbbbrbb",
      "bbbbbbbbbbbbb",
      ".bbbcccccbbb.",
      "s.bbcdcdcbb.s",
      "ss.bcccccb.ss",
      ".sssbbbbbsss.",
      "...bb...bb...",
      ".mmmmmmmmmmm.",
    ],
  },
  {
    from: 7,
    name: "a horned beast",
    rows: [
      "s.....f.....s",
      "ss...ddd...ss",
      ".ss.ddddd.ss.",
      "..ssddddddss.",
      "...ddddddd...",
      "..ddrdddrdd..",
      "..ddddddddd..",
      ".c.ddddddd.c.",
      "cc..dwdwd..cc",
      "c....dwd....c",
      "..ddddddddd..",
      ".dd..d.d..dd.",
      "mmmmmmmmmmmmm",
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
