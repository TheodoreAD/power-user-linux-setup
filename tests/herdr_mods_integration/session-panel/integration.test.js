// What the unit tests fake, run for real: real files in a folder of the test's own, herdr-core's real
// `hc file read`, and the real system shell for the byte-range reads. The fake host of the other tests
// is only as good as its likeness to these, so the first block checks that likeness case by case; the
// rest read transcripts the way the app does and ask for the answers the panel is built on.
//
// Skipped where `hc` is not installed (a machine without Herdr, CI): the unit tests still run there.
// This is the integration tier (`inv javascript.test --tier integration`, `integration-dirs` in
// repo-tasks.toml): 14 s of real processes against a suite of 3 s without them, so the gate does not run it.
import assert from "node:assert/strict";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { callFlow } from "../../../config/herdr-app/mods/session-panel/flows/calls.js";
import { createStore } from "../../../config/herdr-app/mods/session-panel/flows/store.js";
import { powershell } from "../../../config/herdr-app/mods/session-panel/shared/os-commands.js";
import { readAppended } from "../../../config/herdr-app/mods/session-panel/shared/append-reader.js";
import { loadSession } from "../../../config/herdr-app/mods/session-panel/flows/transcripts.js";
import { hcAnswer } from "../../herdr_mods/support/memory-files.js";
import { execute, hcAvailable } from "../support/process.js";
import { createRealHost } from "./support/real-host.js";

const available = await hcAvailable();
const options = { skip: !available && "herdr-core's hc is not installed" };

/** @returns {{ root: string, path: string, host: import("../../../config/herdr-app/mods/session-panel/flows/host-type.js").Host, runs: string[][], done: () => void }} */
function world() {
  const root = mkdtempSync(join(tmpdir(), "herdr-integration-")).replaceAll("\\", "/");
  const { host, runs } = createRealHost(root);
  return { root, path: `${root}/s1.jsonl`, host, runs, done: () => rmSync(root, { recursive: true, force: true }) };
}

/**
 * @param {number} n
 * @param {string} [pad]
 * @returns {string} one user record, a whole line
 */
const record = (n, pad = "") =>
  `${JSON.stringify({ type: "user", timestamp: `2026-12-19T10:00:${String(n % 60).padStart(2, "0")}.000Z`, uuid: `u${n}`, cwd: "/work", message: { role: "user", content: `question ${n} ${pad}` } })}\n`;

// The fake's `hcAnswer` against the real thing. A difference here is the fake being wrong, which would
// make every unit test that relies on it a test of something that does not happen.
const SHAPES = [
  { name: "an empty file", text: "", from: 1 },
  { name: "one whole line", text: "a\n", from: 1 },
  { name: "a last line with no break", text: "a\nb", from: 1 },
  { name: "from the second line", text: "a\nb\nc\n", from: 2 },
  { name: "from the last line", text: "a\nb\nc\n", from: 3 },
  { name: "exactly past the end", text: "a\nb\n", from: 3 },
  { name: "far past the end", text: "a\nb\n", from: 40 },
  { name: "carriage returns", text: "a\r\nb\r\n", from: 1 },
  { name: "multibyte text", text: "é à ü\n日本語\n", from: 1 },
  { name: "blank lines", text: "a\n\n\nb\n", from: 1 },
];

for (const shape of SHAPES) {
  test(`the fake answers like hc file read: ${shape.name}`, options, async () => {
    const w = world();
    try {
      writeFileSync(w.path, shape.text);
      assert.deepEqual(await w.host.readLines(w.path, shape.from), hcAnswer(shape.text, shape.from));
    } finally {
      w.done();
    }
  });
}

test("the fake answers like hc file read for a file bigger than one answer, from where the last stopped", options, async () => {
  const w = world();
  try {
    const text = Array.from({ length: 40 }, (_, n) => record(n, "p".repeat(300_000))).join(""); // about 12 MB
    writeFileSync(w.path, text);
    const first = await w.host.readLines(w.path, 1);
    assert.equal(first.kind, "lines");
    assert.deepEqual(first, hcAnswer(text, 1));
    assert.ok(first.kind === "lines" && first.last < first.total, "one answer did not hold it all");
    const next = await w.host.readLines(w.path, first.kind === "lines" ? first.last + 1 : 1);
    assert.deepEqual(next, hcAnswer(text, first.kind === "lines" ? first.last + 1 : 1));
  } finally {
    w.done();
  }
});

test("a line longer than one answer is refused as the fake says, and the reader steps over it", options, async () => {
  const w = world();
  try {
    const text = `${record(1)}${"é😀x".repeat(1_300_000)}\n${record(2)}`;
    writeFileSync(w.path, text);
    assert.deepEqual(await w.host.readLines(w.path, 1), hcAnswer(text, 1));
    assert.deepEqual(await w.host.readLines(w.path, 2), { kind: "long-line" });
    assert.deepEqual(hcAnswer(text, 2), { kind: "long-line" });
    for (const big of [false, true]) {
      const cursor = { offset: 0, lines: 0, big };
      /** @type {string[]} */
      const read = [];
      await readAppended(w.host, w.path, cursor, (lines) => {
        read.push(...lines);
      });
      assert.deepEqual(read, [record(1).trimEnd(), record(2).trimEnd()]);
      assert.deepEqual([cursor.offset, cursor.lines], [Buffer.byteLength(text), 3]);
    }
  } finally {
    w.done();
  }
});

test("a missing file and a folder are the answers the reader treats as gone and as failed", options, async () => {
  const w = world();
  try {
    assert.deepEqual(await w.host.readLines(`${w.root}/nope.jsonl`, 1), { kind: "missing" });
    const folder = await w.host.readLines(w.root, 1);
    assert.equal(folder.kind, "failed");
  } finally {
    w.done();
  }
});

test("a transcript is read as it grows, through the real hc, and a half written line waits", options, async () => {
  const w = world();
  try {
    writeFileSync(w.path, record(1));
    const store = createStore();
    const first = await loadSession(w.host, store, w.path);
    assert.deepEqual([first.lines, first.turns.length, first.big], [1, 1, false]);

    writeFileSync(w.path, record(1) + record(2).slice(0, 30));
    const waiting = await loadSession(w.host, store, w.path);
    assert.deepEqual([waiting.lines, waiting.turns.length], [1, 1]);

    writeFileSync(w.path, record(1) + record(2) + record(3));
    const grown = await loadSession(w.host, store, w.path);
    assert.deepEqual([grown.lines, grown.turns.length], [3, 3]);
    assert.equal(grown.offset, Buffer.byteLength(record(1) + record(2) + record(3)));
    assert.equal(w.runs.filter(([command]) => command !== "hc").length, 0, "no shell was started for a file hc reads");
  } finally {
    w.done();
  }
});

test("a transcript that is replaced by a shorter one is read again from its start", options, async () => {
  const w = world();
  try {
    writeFileSync(w.path, record(1) + record(2) + record(3));
    const store = createStore();
    await loadSession(w.host, store, w.path);
    writeFileSync(w.path, record(9));
    const state = await loadSession(w.host, store, w.path);
    assert.deepEqual([state.lines, state.turns.length], [1, 1]);
  } finally {
    w.done();
  }
});

test("a file bigger than hc will read is read by byte range through the system shell, from where it stood", options, async () => {
  const w = world();
  try {
    const line = record(1, "z".repeat(60_000));
    const count = Math.ceil((65 * 1024 * 1024) / Buffer.byteLength(line));
    writeFileSync(w.path, line.repeat(count));
    assert.deepEqual(await w.host.readLines(w.path, 1), { kind: "too-big" });

    // A budget keeps the test to a few launches; the next load goes on from the cursor.
    const store = createStore({ loadBytes: 6 * 1024 * 1024 });
    const first = await loadSession(w.host, store, w.path);
    assert.equal(first.big, true);
    assert.ok(first.lines > 0 && first.lines < count, `read ${first.lines} of ${count} lines`);
    assert.equal(first.offset, first.lines * Buffer.byteLength(line), "the byte offset is exactly the lines read");
    const linesBefore = first.lines; // the store hands back the one state it keeps, so `first` is `second` after the next load
    const second = await loadSession(w.host, store, w.path);
    assert.equal(second.lines > linesBefore, true, "the next load went on");
    assert.equal(second.offset, second.lines * Buffer.byteLength(line));
    assert.ok(w.runs.some(([command]) => /powershell|sh$/u.test(command)), "the system shell did the reading");
  } finally {
    w.done();
  }
});

test("opening a call near the end of a file too big for hc starts a few shells, not one per megabyte", options, async () => {
  const w = world();
  try {
    const filler = record(1, "z".repeat(60_000));
    const count = Math.ceil((65 * 1024 * 1024) / Buffer.byteLength(filler));
    const use = JSON.stringify({ type: "assistant", timestamp: "2026-12-19T10:01:00.000Z", message: { id: "m", content: [{ type: "tool_use", id: "late", name: "Bash", input: { command: "make" } }] } });
    const result = JSON.stringify({ type: "user", timestamp: "2026-12-19T10:01:01.000Z", message: { content: [{ type: "tool_result", tool_use_id: "late", content: "built" }] } });
    // Where Claude Code keeps it, so that the call is found by the session id as the panel asks.
    const path = `${w.root}/.claude/projects/-work/s1.jsonl`;
    mkdirSync(`${w.root}/.claude/projects/-work`, { recursive: true });
    writeFileSync(path, `${filler.repeat(count)}${use}\n${result}\n`);

    const store = createStore(); // the whole file, as the panel's own reads would have taken it
    const state = await loadSession(w.host, store, path);
    assert.ok(Object.hasOwn(state.call_at, "late"), `the parse placed the call (read ${state.lines} lines)`);
    w.runs.length = 0;

    const started = Date.now();
    const opened = await callFlow(w.host, store, { id: "s1", call: ["late"] });
    const took = Date.now() - started;

    assert.equal(/** @type {{ output: string }[]} */ (opened.calls)[0]?.output, "built");
    const shells = w.runs.filter(([command]) => command !== "hc").length;
    assert.ok(shells <= 3, `${shells} shells for one call of a 65 MB file`);
    assert.ok(took < 5000, `opening took ${took} ms`);
  } finally {
    w.done();
  }
});

// The shell commands are written around Windows PowerShell 5.1 (it matches `-Filter` against 8.3 short
// names, for one), which is the one every Windows 11 ships. `pwsh` 7 behaves differently and is not
// everywhere, so a change of the command to `pwsh` would change what every listing means. This pins both
// the command and what it is. (The shell a developer types in may well be 7; that is not this one.)
test(
  "on Windows the mods' shell is Windows PowerShell 5.1, not pwsh",
  { skip: process.platform !== "win32" && "Windows only" },
  async () => {
    assert.equal(powershell("1").command, "powershell.exe");
    const version = await execute("powershell.exe", ["-NoProfile", "-NonInteractive", "-Command", "$PSVersionTable.PSVersion.Major"]);
    assert.equal(version.stdout.trim(), "5");
  },
);

test("readAppended hands over the same lines whichever way the file is read", options, async () => {
  const w = world();
  try {
    const text = Array.from({ length: 50 }, (_, n) => record(n, "é".repeat(100))).join("");
    writeFileSync(w.path, text);
    /** @type {string[]} */
    const viaHc = [];
    await readAppended(w.host, w.path, { offset: 0, lines: 0, big: false }, (lines) => {
      viaHc.push(...lines);
    });
    /** @type {string[]} */
    const viaShell = [];
    await readAppended(w.host, w.path, { offset: 0, lines: 0, big: true }, (lines) => {
      viaShell.push(...lines);
    });
    assert.equal(viaHc.length, 50);
    assert.deepEqual(viaShell, viaHc);
  } finally {
    w.done();
  }
});
