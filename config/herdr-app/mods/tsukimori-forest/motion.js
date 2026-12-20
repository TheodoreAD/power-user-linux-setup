// How the fireflies and the kodama move, as poses stepped once per tick instead of a continuous
// animation. It is pixel art: a firefly hops a whole art pixel and glows in a few steps, and
// the forest is redrawn about twice a second (TICK_MS) rather than thirty times. A machine that cannot
// spare a frame in thirty can spare two a second. Nothing here is drawn; sprites.js asks for the pose at
// the current tick. No Herdr imports, so tests/unit/test_herdr_forest.py runs it under node.
import { chance } from "./scene.js";

// How often the sprites are redrawn, and the pace of the sleeping animals' step (MOODS[0].ms in
// animals.js, which a test holds equal): the forest never redraws faster than its sleepers already do.
export const TICK_MS = 550;

// Opacities a firefly's light steps through, dimmest first, and the kodama's glow.
export const FIREFLY_LEVELS = [0.2, 0.45, 0.7, 1];
export const KODAMA_LEVELS = [0.3, 0.65, 1];

/**
 * A number from `low` to `high`, fixed by `index` and `salt`.
 * @param {number} index
 * @param {number} salt
 * @param {number} low
 * @param {number} high
 */
const between = (index, salt, low, high) => low + chance(index, salt) * (high - low);

/**
 * A sine of the tick: -1 to 1, once per `periodMs`, starting `phase` of a turn in.
 * @param {number} tick
 * @param {number} periodMs
 * @param {number} phase
 */
const wave = (tick, periodMs, phase) => Math.sin(2 * Math.PI * ((tick * TICK_MS) / periodMs + phase));

/**
 * The step of `levels` a wave sits at.
 * @param {number} value -1 to 1
 * @param {number} levels how many steps
 */
const step = (value, levels) => Math.min(levels - 1, Math.floor(((value + 1) / 2) * levels));

/**
 * Where firefly `index` is at `tick`, in art pixels from where the scene put it, and how bright.
 * Each has its own periods and starting points, so they drift out of step and none flashes with another.
 * @param {number} index
 * @param {number} tick
 */
export function fireflyPose(index, tick) {
  const reach = 1 + Math.floor(chance(index, 40) * 2); // art pixels it wanders sideways, each way
  return {
    dx: Math.round(reach * wave(tick, between(index, 44, 9000, 16000), chance(index, 47))),
    dy: Math.round(wave(tick, between(index, 45, 7000, 13000), chance(index, 48))),
    level: step(wave(tick, between(index, 42, 3500, 6500), chance(index, 49)), FIREFLY_LEVELS.length),
  };
}

/**
 * Whether kodama `index` is lifted a pixel of art at `tick`, and how bright its glow is.
 * @param {number} index
 * @param {number} tick
 */
export function kodamaPose(index, tick) {
  return {
    lifted: wave(tick, between(index, 52, 6000, 9000), chance(index, 53)) > 0,
    level: step(wave(tick, between(index, 50, 3800, 6200), chance(index, 54)), KODAMA_LEVELS.length),
  };
}
