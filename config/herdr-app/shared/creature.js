// An agent's state as a forest spirit, in place of Herdr's spinner, ring and dot. One source,
// deployed into each mod that draws agent states (tasks/herdr.py).
//
// The pictures are letters of the "Tsukimori Spirits" colour font (tasks/creature_font.py), one per
// appearance, creature, state and frame, and `.frames` cycles them natively: no timer, no
// re-render. The code points here and there have to agree (tests/unit/test_herdr_creatures.py).
import { div } from "gpui-kit";
import { settings, shared } from "herdr";

const FAMILY = "Tsukimori Spirits";
const CREATURES = 9;
const STATES = ["working", "blocked", "done", "idle"];
// The glyph is 15 art pixels square, 13 of creature and one of room all round. 30 px on an unscaled
// screen is a whole number of screen pixels per art pixel at 100, 150 and 200%.
const SIZE = 30;
const FRAMES = 4;

// Which frame shows at each step, and how long a step lasts. The frames are the motion
// (tasks/creature_font.py): a busy spirit circles, one that needs you paces to and fro, a finished
// one hops twice and waits, a sleeping one sends up a "z".
const ANIMATION = {
  working: { ms: 160, steps: "0123" },
  blocked: { ms: 130, steps: "00112233" },
  done: { ms: 150, steps: "012300000000000000000000" },
  idle: { ms: 550, steps: "0123" },
};

/** @param {string} text */
function hash(text) {
  let n = 2166136261;
  for (const c of String(text)) n = Math.imul(n ^ c.charCodeAt(0), 16777619);
  return n >>> 0;
}

// Spreads every input bit over the result. Without it the low bits, which pick the creature, depend
// only on the low bits of what went in, so a salt could give no more than 8 different casts and
// every eighth one would change nothing.
/** @param {number} n */
function mix(n) {
  n = Math.imul(n ^ (n >>> 16), 0x85ebca6b);
  n = Math.imul(n ^ (n >>> 13), 0xc2b2ae35);
  return (n ^ (n >>> 16)) >>> 0;
}

// The spirit for `who` (an agent's address, so it keeps the same one everywhere it shows) in
// `status`, or null for a status that has none. Shaking the seed spirit in the sidebar forest
// changes the salt, and with it everyone's creature.
/**
 * @param {string} who
 * @param {string} status working, blocked, done or idle
 */
export function creature(who, status) {
  const state = STATES.indexOf(status);
  if (state < 0) return null;
  const salt = shared("tsukimori.spirit-salt");
  const seed = salt ? mix(hash(`${salt}:${who}`)) : hash(who);
  const appearance = settings().dark ? 0 : 0x100;
  const first = 0xe000 + appearance + ((seed % CREATURES) * STATES.length + state) * FRAMES;
  // Each starts at its own step, so a list of them doesn't move as one.
  const { ms, steps } = ANIMATION[/** @type {keyof typeof ANIMATION} */ (status)];
  const start = (seed >>> 8) % steps.length;
  const sequence = [...steps.slice(start), ...steps.slice(0, start)].map(Number);
  const size = SIZE / settings().zoom;
  return (
    div()
      .flex_none()
      .size(size)
      // The room the glyph keeps to move in does not push its neighbours apart.
      .my(-size / 15)
      // Lifted a pixel of art so it is level with the row's text, and two for a sleeper, whose weight sits
      // at the foot of its box and looked low (measured against the rows, 2026-12-20).
      .relative()
      .top((-size / 15) * (status === "idle" ? 2 : 1))
      .font_family(FAMILY)
      .text_size(size)
      .line_height(`${size}px`) // a bare number is taken as a multiple of the text size
      .frames(
        sequence.map((frame) => String.fromCharCode(first + frame)),
        ms,
      )
  );
}
