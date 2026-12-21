// A port of the part of CPython's `difflib` the panel used: `SequenceMatcher` over lines, its opcodes,
// and `unified_diff`. The numbers an edit shows (lines added and removed) and the hunks of `call` have
// to come out as they did, so this follows the Python line for line, including the tie-breaks of
// `find_longest_match` (the earliest in `a`, then in `b`) and, for `unified_diff` only, `autojunk`
// (a line that is more than 1% of a `b` of 200 lines or more stops being matched on its own).
//
// `isjunk` is never used, so every line is "not junk" and the three extension loops that `difflib`
// runs after the search reduce to the first two, which only widen a match over popular lines.

import { splitTextLines } from "../shared/text.js";

/** @typedef {"replace" | "delete" | "insert" | "equal"} Tag */
/** @typedef {[Tag, number, number, number, number]} Opcode */
/** @typedef {[number, number, number]} Match a start in `a`, a start in `b` and a length */

// Lines compared exactly when counting an edit's changed lines; a larger edit is counted by size.
export const DIFF_LINES = 2000;

/**
 * @param {readonly string[]} a
 * @param {readonly string[]} b
 * @param {boolean} autojunk
 * @returns {Match[]} the matching blocks, ending with the zero-length one at the ends
 */
function matchingBlocks(a, b, autojunk) {
  /** @type {Map<string, number[]>} */
  const b2j = new Map();
  b.forEach((line, j) => {
    const at = b2j.get(line);
    if (at) at.push(j);
    else b2j.set(line, [j]);
  });
  /** @type {Set<string>} */
  const popular = new Set();
  if (autojunk && b.length >= 200) {
    const limit = Math.floor(b.length / 100) + 1;
    for (const [line, at] of b2j) if (at.length > limit) popular.add(line);
    for (const line of popular) b2j.delete(line);
  }

  /**
   * @param {number} alo
   * @param {number} ahi
   * @param {number} blo
   * @param {number} bhi
   * @returns {Match}
   */
  function longestMatch(alo, ahi, blo, bhi) {
    let besti = alo;
    let bestj = blo;
    let bestsize = 0;
    /** @type {Map<number, number>} */
    let j2len = new Map();
    for (let i = alo; i < ahi; i++) {
      /** @type {Map<number, number>} */
      const next = new Map();
      for (const j of b2j.get(a[i] ?? "") ?? []) {
        if (j < blo) continue;
        if (j >= bhi) break;
        const k = (j2len.get(j - 1) ?? 0) + 1;
        next.set(j, k);
        if (k > bestsize) {
          besti = i - k + 1;
          bestj = j - k + 1;
          bestsize = k;
        }
      }
      j2len = next;
    }
    // A popular line is not in `b2j`, so a match is widened over the ones on either side.
    while (besti > alo && bestj > blo && a[besti - 1] === b[bestj - 1]) {
      besti -= 1;
      bestj -= 1;
      bestsize += 1;
    }
    while (besti + bestsize < ahi && bestj + bestsize < bhi && a[besti + bestsize] === b[bestj + bestsize]) {
      bestsize += 1;
    }
    return [besti, bestj, bestsize];
  }

  /** @type {Match[]} */
  const found = [];
  /** @type {[number, number, number, number][]} */
  const queue = [[0, a.length, 0, b.length]];
  for (let at = queue.pop(); at !== undefined; at = queue.pop()) {
    const [alo, ahi, blo, bhi] = at;
    const match = longestMatch(alo, ahi, blo, bhi);
    const [i, j, k] = match;
    if (k > 0) {
      found.push(match);
      if (alo < i && blo < j) queue.push([alo, i, blo, j]);
      if (i + k < ahi && j + k < bhi) queue.push([i + k, ahi, j + k, bhi]);
    }
  }
  found.sort((x, y) => x[0] - y[0] || x[1] - y[1] || x[2] - y[2]);

  // Blocks that touch are one block.
  /** @type {Match[]} */
  const merged = [];
  let [i1, j1, k1] = [0, 0, 0];
  for (const [i2, j2, k2] of found) {
    if (i1 + k1 === i2 && j1 + k1 === j2) {
      k1 += k2;
    } else {
      if (k1 > 0) merged.push([i1, j1, k1]);
      [i1, j1, k1] = [i2, j2, k2];
    }
  }
  if (k1 > 0) merged.push([i1, j1, k1]);
  merged.push([a.length, b.length, 0]);
  return merged;
}

/**
 * `SequenceMatcher(None, a, b, autojunk=...).get_opcodes()`.
 * @param {readonly string[]} a
 * @param {readonly string[]} b
 * @param {boolean} [autojunk]
 * @returns {Opcode[]}
 */
export function opcodes(a, b, autojunk = false) {
  let i = 0;
  let j = 0;
  /** @type {Opcode[]} */
  const answer = [];
  for (const [ai, bj, size] of matchingBlocks(a, b, autojunk)) {
    /** @type {Tag | ""} */
    let tag = "";
    if (i < ai && j < bj) tag = "replace";
    else if (i < ai) tag = "delete";
    else if (j < bj) tag = "insert";
    if (tag !== "") answer.push([tag, i, ai, j, bj]);
    i = ai + size;
    j = bj + size;
    if (size > 0) answer.push(["equal", i - size, i, j - size, j]);
  }
  return answer;
}

/**
 * Lines added and removed by replacing `old` with `new`.
 * @param {string} old
 * @param {string} replacement
 * @returns {[number, number]}
 */
export function lineCounts(old, replacement) {
  const a = splitTextLines(old);
  const b = splitTextLines(replacement);
  if (a.length + b.length > DIFF_LINES) return [b.length, a.length];
  let added = 0;
  let removed = 0;
  for (const [tag, i1, i2, j1, j2] of opcodes(a, b)) {
    if (tag === "replace" || tag === "delete") removed += i2 - i1;
    if (tag === "replace" || tag === "insert") added += j2 - j1;
  }
  return [added, removed];
}

/**
 * `SequenceMatcher.get_grouped_opcodes(n)`, with `autojunk` on as `unified_diff` has it.
 * @param {readonly string[]} a
 * @param {readonly string[]} b
 * @param {number} n lines of context
 * @returns {Opcode[][]}
 */
function groupedOpcodes(a, b, n) {
  /** @type {Opcode[]} */
  let codes = opcodes(a, b, true);
  if (codes.length === 0) codes = [["equal", 0, 1, 0, 1]];
  const first = codes[0];
  if (first && first[0] === "equal") {
    const [tag, i1, i2, j1, j2] = first;
    codes[0] = [tag, Math.max(i1, i2 - n), i2, Math.max(j1, j2 - n), j2];
  }
  const last = codes[codes.length - 1];
  if (last && last[0] === "equal") {
    const [tag, i1, i2, j1, j2] = last;
    codes[codes.length - 1] = [tag, i1, Math.min(i2, i1 + n), j1, Math.min(j2, j1 + n)];
  }
  const nn = n + n;
  /** @type {Opcode[][]} */
  const groups = [];
  /** @type {Opcode[]} */
  let group = [];
  for (const code of codes) {
    let [tag, i1, i2, j1, j2] = code;
    // End the group and start another wherever a long stretch changes nothing.
    if (tag === "equal" && i2 - i1 > nn) {
      group.push([tag, i1, Math.min(i2, i1 + n), j1, Math.min(j2, j1 + n)]);
      groups.push(group);
      group = [];
      i1 = Math.max(i1, i2 - n);
      j1 = Math.max(j1, j2 - n);
    }
    group.push([tag, i1, i2, j1, j2]);
  }
  if (group.length > 0 && !(group.length === 1 && group[0]?.[0] === "equal")) groups.push(group);
  return groups;
}

/**
 * @param {number} start
 * @param {number} stop
 * @returns {string} difflib's `_format_range_unified`
 */
function rangeOf(start, stop) {
  let beginning = start + 1;
  const length = stop - start;
  if (length === 1) return String(beginning);
  if (length === 0) beginning -= 1;
  return `${beginning},${length}`;
}

/**
 * `list(difflib.unified_diff(a, b, n=n, lineterm=""))`: two header lines with empty file names, then
 * each hunk.
 * @param {readonly string[]} a
 * @param {readonly string[]} b
 * @param {number} n lines of context
 * @returns {string[]}
 */
export function unifiedDiff(a, b, n) {
  /** @type {string[]} */
  const out = [];
  for (const group of groupedOpcodes(a, b, n)) {
    if (out.length === 0) out.push("--- ", "+++ ");
    const first = group[0];
    const last = group[group.length - 1];
    if (!first || !last) continue;
    out.push(`@@ -${rangeOf(first[1], last[2])} +${rangeOf(first[3], last[4])} @@`);
    for (const [tag, i1, i2, j1, j2] of group) {
      if (tag === "equal") {
        for (const line of a.slice(i1, i2)) out.push(` ${line}`);
        continue;
      }
      if (tag === "replace" || tag === "delete") for (const line of a.slice(i1, i2)) out.push(`-${line}`);
      if (tag === "replace" || tag === "insert") for (const line of b.slice(j1, j2)) out.push(`+${line}`);
    }
  }
  return out;
}
