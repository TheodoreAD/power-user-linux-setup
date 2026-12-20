// Tiny original pixel plants that mark where one turn ends and the next begins. They take their
// greens from the sidebar forest and leave the theme's own colours alone.
import { div } from "gpui-kit";
import { settings } from "herdr";

const PIXEL = 2; // px for one pixel of a sprig

const PALETTE = {
  dark: { a: "#678a58", m: "#3d5a3f", s: "#c4bca6", c: "#a8695a", f: "#d6cf7c" },
  light: { a: "#6f9157", m: "#97b088", s: "#927d68", c: "#c07c69", f: "#c2a93e" },
};

const SPRIGS = [
  // a sprout
  [".aa...aa.", "aaaa.aaaa", "..aa.aa..", "....s....", "....s....", "..mmsmm..", ".mmmmmmm."],
  // a mushroom
  ["...cccc..", "..cscccc.", ".ccccccsc", "....sss..", "....sss..", ".a..sss..", "mmmmmmmm."],
  // a fern
  ["....a....", "..a.a.a..", "a..aaa..a", ".a..a..a.", "..a.a.a..", "...aaa...", ".mmmmmmm."],
  // fireflies over grass
  [".f.......", "......f..", ".........", "...f.....", ".a.....a.", ".aa.a.aa.", "mmmmmmmmm"],
];

export function sprig(seed) {
  const rows = SPRIGS[seed % SPRIGS.length];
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
