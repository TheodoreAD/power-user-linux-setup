// One model of "a folder of files in memory" for every mod's fake Host, so the answers that matter are
// written once and tested once: what `hc file read` says (the line count, the text from a line, an offset
// past the end, a file too large, a last line not finished), and what a byte-range read and a stat say.
// A flow that reads a transcript cannot tell this from the machine, which is the point: the behaviour
// found by running `hc` in the app (shared/hc-file.js) is reproduced here, not re-guessed in each test.

import { Buffer } from "node:buffer";

/** @import { HcFileAnswer } from "../../../config/herdr-app/shared/hc-file.js" */

/** What `hc file read` returns in one call, and refuses beyond, as measured in Herdr. */
export const HC_CALL_BYTES = 8 * 1024 * 1024;
export const HC_FILE_LIMIT = 64 * 1024 * 1024;

/**
 * What `hc file read --offset fromLine --json` answers for a file holding `text`.
 * @param {string} text
 * @param {number} fromLine from 1
 * @param {{ bigAt?: number, callBytes?: number }} [limits] smaller than Herdr's, to try a limit cheaply
 * @returns {HcFileAnswer}
 */
export function hcAnswer(text, fromLine, limits = {}) {
  if (Buffer.byteLength(text, "utf8") > (limits.bigAt ?? HC_FILE_LIMIT)) return { kind: "too-big" };
  const lines = text === "" ? [] : text.split("\n");
  if (lines.at(-1) === "") lines.pop(); // the break after the last line
  const total = lines.length;
  if (total === 0 && fromLine === 1) return { kind: "lines", first: 1, last: 0, total: 0, text: "" };
  if (fromLine > total) return { kind: "past-end", total };
  const finished = text.endsWith("\n");
  const cap = limits.callBytes ?? HC_CALL_BYTES;
  let used = 0;
  let last = fromLine - 1;
  while (last < total && (last < fromLine || used + Buffer.byteLength(`${lines[last]}\n`, "utf8") <= cap)) {
    used += Buffer.byteLength(`${lines[last]}\n`, "utf8");
    last += 1;
  }
  const given = lines.slice(fromLine - 1, last);
  const unfinished = last === total && !finished; // the last line has no break yet, and is given without one
  return { kind: "lines", first: fromLine, last, total, text: given.join("\n") + (unfinished ? "" : "\n") };
}

/**
 * @typedef {object} MemoryFileOptions
 * @property {Map<string, number>} [mtimes] path to modification time, in seconds
 * @property {number} [bigAt] a file larger than this many bytes is one `hc file read` refuses
 * @property {number} [callBytes] the most text one `hc file read` returns
 * @property {(what: string) => void} [record] told of every read, so a test can count them
 * @property {(message: string) => Error} [failure] makes the error a failed read raises: each mod has its own
 *   `HostError` class, and its flows catch that one
 */

/**
 * The reading half of a Host, over a map of path to text.
 * @param {Map<string, string>} files
 * @param {MemoryFileOptions} [options]
 */
export function memoryFileAccess(files, options = {}) {
  /** @param {string} path */
  const bytes = (path) => Buffer.from(files.get(path) ?? "", "utf8");
  /** @param {string} path */
  const modified = (path) => (options.mtimes?.get(path) ?? 1_766_000_000) * 1000;
  /** @param {string} dir */
  const below = (dir) => [...files.keys()].filter((path) => path.startsWith(`${dir.replace(/\/$/u, "")}/`));
  /**
   * @param {string} dir
   * @param {(name: string) => boolean} wanted
   */
  const listed = (dir, wanted) =>
    below(dir)
      .map((path) => path.slice(dir.replace(/\/$/u, "").length + 1))
      .filter(wanted)
      .map((name) => ({ mtimeMs: modified(`${dir.replace(/\/$/u, "")}/${name}`), size: bytes(`${dir.replace(/\/$/u, "")}/${name}`).length, name }));

  return {
    /** @param {string} path */
    statFile: async (path) => (files.has(path) ? { mtimeMs: modified(path), size: bytes(path).length } : undefined),
    /**
     * @param {string} path
     * @param {number} offset
     * @param {number} count
     */
    readFrom: async (path, offset, count) => {
      if (!files.has(path)) throw (options.failure ?? ((message) => new Error(message)))(`reading ${path} failed (exit 2)`);
      options.record?.(`bytes ${path} ${offset} ${count}`);
      return bytes(path).subarray(offset, offset + count).toString("utf8");
    },
    /**
     * @param {string} path
     * @param {number} fromLine
     * @returns {Promise<HcFileAnswer>}
     */
    readLines: async (path, fromLine) => {
      options.record?.(`lines ${path} ${fromLine}`);
      const text = files.get(path);
      return text === undefined ? { kind: "missing" } : hcAnswer(text, fromLine, options);
    },
    /**
     * @param {string} dir
     * @param {string} [extension]
     */
    listJsonl: async (dir, extension = "jsonl") =>
      listed(dir, (name) => !name.includes("/") && name.endsWith(`.${extension}`)).sort((a, b) => b.mtimeMs - a.mtimeMs),
    /** @param {string} dir */
    listTree: async (dir) => listed(dir, (name) => name.endsWith(".jsonl")),
    /** @param {string} dir */
    listDir: async (dir) => [...new Set(below(dir).map((path) => path.slice(dir.replace(/\/$/u, "").length + 1).split("/")[0] ?? ""))].sort(),
    /** @param {string} path */
    exists: async (path) => files.has(path) || below(path).length > 0,
  };
}
