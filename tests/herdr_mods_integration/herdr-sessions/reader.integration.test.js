// What the namer's reader does over the real thing: real files, the real `hc file read`, and, for a file
// `hc` refuses (over 64 MB), the real system shell. The unit tests of the reader run over a model of
// `hc` (tests/herdr_mods/support/memory-files.js); this is what keeps that model honest for this mod.
//
// Skipped where `hc` is not installed (a machine without Herdr, CI): the unit tests still run there.
import assert from "node:assert/strict";
import { appendFileSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { newReadState, readClaudeSession } from "../../../config/herdr-app/mods/herdr-sessions/flows/transcript-reader.js";
import { HC_FILE_LIMIT_BYTES } from "../../../config/herdr-app/mods/herdr-sessions/shared/hc-file.js";
import { hcAvailable } from "../support/process.js";
import { createRealHost } from "./support/real-host.js";

const available = await hcAvailable();
const options = { skip: !available && "herdr-core's hc is not installed" };

/**
 * @param {number} n
 * @returns {string} a request the person typed, as one transcript line with its break
 */
const ask = (n) =>
  `${JSON.stringify({
    type: "user",
    timestamp: `2026-12-20T10:${String(n % 60).padStart(2, "0")}:00.000Z`,
    message: { content: `request number ${n}, long enough to be a request` },
  })}\n`;

/** @param {import("node:test").TestContext} t */
function world(t) {
  const root = mkdtempSync(join(tmpdir(), "herdr-sessions-integration-")).replaceAll("\\", "/");
  t.after(() => rmSync(root, { recursive: true, force: true }));
  return { root, path: `${root}/s1.jsonl`, ...createRealHost(root) };
}

/** @param {string[][]} runs @returns {string[][]} the programs that are a shell, not `hc` */
const shells = (runs) => runs.filter(([command]) => command !== "hc");

test("a transcript is read through hc without starting a shell, and read again only from where it ended", options, async (t) => {
  const w = world(t);
  writeFileSync(w.path, ask(1) + ask(2));
  const state = newReadState();

  const first = await readClaudeSession(w.host, w.path, { state });
  appendFileSync(w.path, ask(3));
  w.runs.length = 0;
  const grown = await readClaudeSession(w.host, w.path, { state });
  w.runs.length = 0;
  const same = await readClaudeSession(w.host, w.path, { state });

  assert.equal(first.turns.length, 2);
  assert.equal(grown.turns.length, 3);
  assert.equal(grown.lines, 3);
  assert.deepEqual(same, grown);
  assert.deepEqual(w.runs.map(([command, ...args]) => [command, args[4]]), [["hc", "4"]]); // `--offset 4`: one call, nothing read
  assert.deepEqual(shells(w.runs), []);
});

test("a name given with /rename is seen by the real reader, and a missing file is gone", options, async (t) => {
  const w = world(t);
  writeFileSync(w.path, ask(1) + `${JSON.stringify({ type: "custom-title", customTitle: "mine" })}\n` + ask(2));

  assert.equal((await readClaudeSession(w.host, w.path)).renamed, true);
  await assert.rejects(readClaudeSession(w.host, `${w.root}/nothing.jsonl`), /is gone/u);
});

test("a file over 64 MB, which hc refuses, is read by byte range through the shell, and gives the same answer", options, async (t) => {
  const w = world(t);
  const pad = ask(0).length;
  const lines = Math.ceil(HC_FILE_LIMIT_BYTES / pad) + 500;
  writeFileSync(w.path, ask(0).repeat(lines));
  appendFileSync(w.path, ask(1) + ask(2));
  const state = newReadState();

  const big = await readClaudeSession(w.host, w.path, { state });

  assert.equal(big.lines, lines + 2);
  assert.equal(state.cursor.big, true);
  assert.ok(shells(w.runs).length > 0, "a byte range is read by a program");
  assert.match(big.turns.at(-1)?.prompt ?? "", /number 2,/u);

  appendFileSync(w.path, ask(3));
  w.runs.length = 0;
  const grown = await readClaudeSession(w.host, w.path, { state });
  assert.equal(grown.lines, lines + 3);
  assert.match(grown.turns.at(-1)?.prompt ?? "", /number 3,/u);
  assert.ok(shells(w.runs).length <= 2, `the new line took ${shells(w.runs).length} launches`);
});