// The animals of the sidebar forest: the nine creatures that stand for agent states, in their own
// coats, asleep until clicked. Each click stirs one a step further; left alone it settles again.
//
// They are letters of the same font as the state marks (tasks/creature_font.py), past the states'
// colourings, so `.frames` moves them natively and nothing is redrawn between clicks.
import { div } from "gpui-kit";
import { settings } from "herdr";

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

// The glyph's box: 15 art pixels of 2 px, a map and one of room all round. Divided by the zoom, as
// the state marks are (shared/creature.js), so an art pixel is a whole number of screen pixels at 100,
// 150 and 200%. At any other it is smeared, and every frame leaves a fringe of the last.
export const SIZE = 30;
export const ART = 15;
const FRAMES = 4;

/**
 * @param {number} index which animal, in NAMES
 * @param {number} level how stirred it is, an index into MOODS
 * @param {boolean} dark
 */
export function animal(index, level, dark) {
  const { state, ms, steps } = MOODS[level];
  const first = 0xe000 + (dark ? 0x200 : 0x300) + (index * 4 + state) * FRAMES;
  // Each starts at its own step, so sleepers don't breathe as one.
  const start = (index * 3) % steps.length;
  const size = SIZE / settings().zoom;
  // The mood is in its identity: stirred, the animal is a new element and nothing of the old
  // animation is kept.
  return div()
    .id(`pose-${NAMES[index]}-${level}`)
    .size(size)
    .font_family("Tsukimori Spirits")
    .text_size(size)
    .line_height(`${size}px`)
    .frames(
      [...steps.slice(start), ...steps.slice(0, start)].map((frame) => String.fromCharCode(first + Number(frame))),
      ms,
    );
}
