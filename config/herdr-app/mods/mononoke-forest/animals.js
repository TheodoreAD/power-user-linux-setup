// The animals of the sidebar forest: the nine creatures that stand for agent states, in their own
// coats, asleep until clicked. Each click stirs one a step further; left alone it settles again.
//
// They are letters of the same font as the state marks (tasks/creature_font.py), past the states'
// colourings, so `.frames` moves them natively and nothing is redrawn between clicks.
import { div } from "gpui-kit";

// In the order of config/herdr-app/creatures.txt, which is their order in the font.
export const NAMES = ["fox", "fawn", "bird", "snail", "hedgehog", "mushroom", "frog", "sprout", "owl"];
export const CALM_MS = 5000; // left alone this long, an animal settles a step

// From asleep to beside itself: the pose (working 0, blocked 1, done 2, idle 3), how long a step of
// its animation lasts, and the steps.
export const MOODS = [
  { word: "asleep", state: 3, ms: 550, steps: "0123" },
  { word: "awake", state: 2, ms: 180, steps: "012300000000000000" }, // content, with a hop now and then
  { word: "lively", state: 0, ms: 150, steps: "0123" }, // circling
  { word: "excited", state: 1, ms: 120, steps: "00112233" }, // pacing and turning about
  { word: "beside itself", state: 2, ms: 75, steps: "0123" }, // hopping without a break
];

export const SIZE = 30; // the glyph's box: 15 art pixels of 2 px, a map and one of room all round
const FRAMES = 4;

export function animal(index, level, dark) {
  const { state, ms, steps } = MOODS[level];
  const first = 0xe000 + (dark ? 0x200 : 0x300) + (index * 4 + state) * FRAMES;
  // Each starts at its own step, so sleepers don't breathe as one.
  const start = (index * 3) % steps.length;
  return div()
    .size(SIZE)
    .font_family("Mononoke Spirits")
    .text_size(SIZE)
    .line_height(`${SIZE}px`)
    .frames(
      [...steps.slice(start), ...steps.slice(0, start)].map((frame) => String.fromCharCode(first + Number(frame))),
      ms,
    );
}
