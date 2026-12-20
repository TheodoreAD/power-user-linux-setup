// An agent's state as a forest spirit, in place of Herdr's spinner, ring and dot. One source,
// deployed into each mod that draws agent states (tasks/herdr.py).
//
// The pictures are letters of the "Mononoke Spirits" colour font (tasks/creature_font.py), one per
// appearance, creature, state and frame, and `.frames` cycles them natively: no timer, no
// re-render. The code points here and there have to agree (tests/unit/test_herdr_creatures.py).
import { div } from "gpui-kit";
import { settings, shared } from "herdr";

const FAMILY = "Mononoke Spirits";
const CREATURES = 8;
const STATES = ["working", "blocked", "done", "idle"];
// 22 px on an unscaled screen: a whole number of screen pixels per art pixel at 100, 150 and 200%.
const SIZE = 22;

// Which frame shows at each step, and how long a step lasts. Only "needs you" is restless: a busy
// spirit bobs, a finished one hops now and then, a sleeping one barely stirs.
const ANIMATION = {
  working: { ms: 150, steps: "00011" },
  blocked: { ms: 130, steps: "0101000000" },
  done: { ms: 150, steps: "000000000000000000000011" },
  idle: { ms: 290, steps: "0000000011111111" },
};

function hash(text) {
  let n = 2166136261;
  for (const c of String(text)) n = Math.imul(n ^ c.charCodeAt(0), 16777619);
  return n >>> 0;
}

// Spreads every input bit over the result. Without it the low bits, which pick the creature, depend
// only on the low bits of what went in, so a salt could give no more than 8 different casts and
// every eighth one would change nothing.
function mix(n) {
  n = Math.imul(n ^ (n >>> 16), 0x85ebca6b);
  n = Math.imul(n ^ (n >>> 13), 0xc2b2ae35);
  return (n ^ (n >>> 16)) >>> 0;
}

// The spirit for `who` (an agent's address, so it keeps the same one everywhere it shows) in
// `status`, or null for a status that has none. Shaking the seed spirit in the sidebar forest
// changes the salt, and with it everyone's creature.
export function creature(who, status) {
  const state = STATES.indexOf(status);
  if (state < 0) return null;
  const salt = shared("mononoke.spirit-salt");
  const seed = salt ? mix(hash(`${salt}:${who}`)) : hash(who);
  const appearance = settings().dark ? 0 : 0x100;
  const first = 0xe000 + appearance + (seed % CREATURES) * STATES.length * 2 + state * 2;
  // Each starts at its own step, so a list of them doesn't move as one.
  const { ms, steps } = ANIMATION[status];
  const start = (seed >>> 8) % steps.length;
  const sequence = [...steps.slice(start), ...steps.slice(0, start)].map(Number);
  const size = SIZE / settings().zoom;
  return div()
    .flex_none()
    .size(size)
    // Up one art pixel: the maps keep their top row free for the hop, so they sit below the text.
    .relative()
    .top(-size / 11)
    .font_family(FAMILY)
    .text_size(size)
    .line_height(`${size}px`) // a bare number is taken as a multiple of the text size
    .frames(
      sequence.map((frame) => String.fromCharCode(first + frame)),
      ms,
    );
}
