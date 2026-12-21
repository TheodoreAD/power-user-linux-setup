// What the namer's reader of a transcript keeps between looks, and what a look costs. The goldens pin
// what it answers for a finished file; these say how little it reads when the file has only grown, what
// a file `hc` will not read does, and what a replaced or missing file does. The files are the shared model
// of `hc file read` (../support/memory-files.js), which tests/herdr_mods_integration checks against the
// real program.
import assert from "node:assert/strict";
import test from "node:test";
import { TranscriptGone } from "../../../config/herdr-app/mods/herdr-sessions/shared/append-reader.js";
import { HostError } from "../../../config/herdr-app/mods/herdr-sessions/shared/errors.js";
import { newReadState, readClaudeSession } from "../../../config/herdr-app/mods/herdr-sessions/flows/transcript-reader.js";
import { memoryFileAccess } from "../support/memory-files.js";
import { createFakeHost } from "./support/fake-host.js";

const PATH = "/p/s.jsonl";

/**
 * @param {number} n
 * @returns {string} a request the person typed, as one transcript line
 */
const ask = (n) =>
  JSON.stringify({
    type: "user",
    timestamp: `2026-12-20T10:${String(n % 60).padStart(2, "0")}:00.000Z`,
    message: { content: `request number ${n}, long enough to be a request` },
  });

/** @returns {string} what Claude Code writes when the person names the session */
const rename = () => JSON.stringify({ type: "custom-title", customTitle: "mine" });

/**
 * @param {string[]} lines the file's lines, each completed with a break
 * @param {{ bigAt?: number }} [limits]
 */
function world(lines, limits = {}) {
  /** @type {string[]} */
  const reads = [];
  const files = new Map([[PATH, lines.map((line) => `${line}\n`).join("")]]);
  const { host } = createFakeHost(
    memoryFileAccess(files, { ...limits, record: (what) => reads.push(what), failure: (message) => new HostError(message) }),
  );
  return {
    host,
    reads,
    files,
    /** @param {string[]} more */
    append: (more) => files.set(PATH, (files.get(PATH) ?? "") + more.map((line) => `${line}\n`).join("")),
  };
}

test("a look at a file that has not changed is one call and reads nothing", async () => {
  const w = world([ask(1), ask(2)]);
  const state = newReadState();
  const first = await readClaudeSession(w.host, PATH, { state });
  w.reads.length = 0;

  const again = await readClaudeSession(w.host, PATH, { state });

  assert.deepEqual(again, first);
  assert.deepEqual(w.reads, [`lines ${PATH} 3`]);
});

test("a look after the file grew reads from the next line and has the new turn", async () => {
  const w = world([ask(1), ask(2)]);
  const state = newReadState();
  await readClaudeSession(w.host, PATH, { state });
  w.append([ask(3)]);
  w.reads.length = 0;

  const grown = await readClaudeSession(w.host, PATH, { state });

  assert.equal(grown.turns.length, 3);
  assert.equal(grown.lines, 3);
  assert.deepEqual(w.reads, [`lines ${PATH} 3`]);
});

test("a last line with no break yet waits for it", async () => {
  const w = world([ask(1)]);
  w.files.set(PATH, `${w.files.get(PATH)}${ask(2)}`); // written, not finished
  const state = newReadState();

  const early = await readClaudeSession(w.host, PATH, { state });
  w.files.set(PATH, `${w.files.get(PATH)}\n`);
  const done = await readClaudeSession(w.host, PATH, { state });

  assert.equal(early.turns.length, 1);
  assert.equal(done.turns.length, 2);
});

test("a name given by /rename long after the first look is seen, and stays seen", async () => {
  const w = world([ask(1), ask(2)]);
  const state = newReadState();
  assert.equal((await readClaudeSession(w.host, PATH, { state })).renamed, false);

  w.append([rename(), ask(3)]);
  assert.equal((await readClaudeSession(w.host, PATH, { state })).renamed, true);
  w.append([ask(4)]);

  assert.equal((await readClaudeSession(w.host, PATH, { state })).renamed, true);
});

test("a file `hc` will not read gives the same answer, by byte range, and a file that outgrows `hc` changes over", async () => {
  const lines = [ask(1), ask(2), ask(3)];
  const small = world(lines);
  const big = world(lines, { bigAt: 100 });

  const viaHc = await readClaudeSession(small.host, PATH);
  const viaBytes = await readClaudeSession(big.host, PATH);

  assert.deepEqual(viaBytes, viaHc);
  assert.ok(big.reads.some((read) => read.startsWith("bytes ")));
  assert.ok(!small.reads.some((read) => read.startsWith("bytes ")));

  const grows = world([ask(1)]);
  const state = newReadState();
  await readClaudeSession(grows.host, PATH, { state });
  const bigger = world([ask(1), ask(2), ask(3)], { bigAt: 100 });
  bigger.files.set(PATH, grows.files.get(PATH) + [ask(2), ask(3)].map((line) => `${line}\n`).join(""));
  const across = await readClaudeSession(bigger.host, PATH, { state });
  assert.equal(across.turns.length, 3);
});

test("a file replaced by a shorter one is read again from its start", async () => {
  const w = world([ask(1), ask(2), ask(3)]);
  const state = newReadState();
  await readClaudeSession(w.host, PATH, { state });
  w.files.set(PATH, `${ask(7)}\n`);

  const replaced = await readClaudeSession(w.host, PATH, { state });

  assert.equal(replaced.turns.length, 1);
  assert.match(replaced.turns[0]?.prompt ?? "", /number 7/u);
  assert.equal(replaced.lines, 1);
});

test("a file that is not there is TranscriptGone", async () => {
  const w = world([]);
  w.files.delete(PATH);

  await assert.rejects(readClaudeSession(w.host, PATH), TranscriptGone);
});

test("a tail with too few turns parses the whole file, once, and then reads only what was appended", async () => {
  const w = world(Array.from({ length: 30 }, (_, i) => ask(i)));
  const state = newReadState();
  const options = { tailBytes: 300, enoughTurns: 20, state };

  const first = await readClaudeSession(w.host, PATH, options);
  assert.equal(first.turns.length, 30);
  w.append([ask(31)]);
  w.reads.length = 0;

  const grown = await readClaudeSession(w.host, PATH, options);

  assert.equal(grown.turns.length, 31);
  assert.deepEqual(w.reads, [`lines ${PATH} 31`]);
});
