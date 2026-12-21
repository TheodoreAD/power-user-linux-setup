// The sessions Claude Code kept for a folder, each described from the two ends of its transcript
// without reading the middle: a title if one was written, the first prompt, the last.

import { getOr } from "../shared/json.js";
import { pyStr } from "./python.js";
import { bestTitle, firstLine, noteTitle, PROMPT_CHARS, parseRecord, promptText } from "./records.js";

/** Bytes read from each end of a transcript to describe it. */
export const SAMPLE_BYTES = 64 * 1024;

/**
 * Claude Code names a project's folder after its path with every other character a dash.
 * @param {string} cwd
 * @returns {string}
 */
export function projectName(cwd) {
  return cwd.replace(/[^A-Za-z0-9]/gu, "-");
}

/**
 * Describes one transcript from its two ends.
 * @param {string} head the first bytes of the file, as text
 * @param {string} tail the last bytes of it; the first line of which may be cut in half and is not read
 * @returns {{ title: string | null, first: string, last: string }}
 */
export function describeTranscript(head, tail) {
  let first = "";
  for (const line of head.split("\n")) {
    const record = parseRecord(line);
    const text = record === null ? null : promptText(record);
    if (text) {
      first = firstLine(text, PROMPT_CHARS);
      break;
    }
  }
  /** @type {Record<string, string>} */
  const titles = {};
  let last = "";
  for (const line of tail.split("\n").slice(1)) {
    const record = parseRecord(line);
    if (record === null) continue;
    noteTitle(titles, record);
    if (record.type === "last-prompt") last = firstLine(pyStr(getOr(record, "lastPrompt", "")), PROMPT_CHARS);
  }
  return { title: bestTitle(titles), first, last: last || first };
}
