// The flows of the session panel on a fake Host, for what the goldens (which are what the Python did over
// finished files) cannot say: how little a poll reads, what a cut or a missing answer does, what is kept
// between polls and what is written out.
import assert from "node:assert/strict";
import test from "node:test";
import { addReport } from "../../../config/herdr-app/mods/session-panel/core/call-details.js";
import { callFlow } from "../../../config/herdr-app/mods/session-panel/flows/calls.js";
import { createPanelService } from "../../../config/herdr-app/mods/session-panel/flows/service.js";
import { createStore } from "../../../config/herdr-app/mods/session-panel/flows/store.js";
import { newAgent } from "../../../config/herdr-app/mods/session-panel/core/subagents.js";
import { CHUNK_BYTES, readAppended } from "../../../config/herdr-app/mods/session-panel/shared/append-reader.js";
import { dueForRead, FINISHED_RECHECK, loadSession } from "../../../config/herdr-app/mods/session-panel/flows/transcripts.js";
import { SLICE_MS } from "../../../config/herdr-app/mods/session-panel/shared/slices.js";
import { HostError } from "../../../config/herdr-app/mods/session-panel/shared/errors.js";
import { CACHE, HOME, answer, createFakeHost } from "./support/fake-host.js";

const PROJECT = `${HOME}/.claude/projects/-home-tester-work-app`;
const TRANSCRIPT = `${PROJECT}/s1.jsonl`;

/**
 * @param {string} text
 * @param {number} n
 * @returns {string}
 */
const prompt = (text, n) =>
  `${JSON.stringify({ type: "user", timestamp: `2026-12-19T10:00:${String(n).padStart(2, "0")}.000Z`, uuid: `u${n}`, cwd: "/home/tester/work/app", message: { role: "user", content: text } })}\n`;

/**
 * @param {number} n
 * @param {string} id
 * @returns {string}
 */
const reply = (n, id) =>
  `${JSON.stringify({ type: "assistant", timestamp: `2026-12-19T10:00:${String(n).padStart(2, "0")}.500Z`, message: { id, model: "claude-sonnet-5-5", content: [{ type: "text", text: `done ${n}` }], usage: { input_tokens: 10, output_tokens: 5 } } })}\n`;

/**
 * The two ways a transcript is read, which must give the same answers: through herdr-core's own reader,
 * and by byte range for a file it refuses. A behaviour is written once and runs for each row, the
 * equivalent of `pytest.mark.parametrize`. `options` is for the fake host (`bigAt: 0` makes every file
 * one `hc file read` refuses), `resumes` says what the second read of a file that grew asked for, and
 * `cutFirstAnswer` makes the first answer end part way through a line, as a cut read does.
 * @type {{ name: string, options: { bigAt?: number }, resumes: (bytes: number, lines: number) => string,
 *   top: number, startOf: (read: string) => number | null, placed: (before: string) => number,
 *   cutFirstAnswer: (host: import("../../../config/herdr-app/mods/session-panel/flows/host-type.js").Host, at: number) => void }[]}
 */
const READERS = [
  {
    name: "through herdr-core",
    options: {},
    resumes: (_bytes, lines) => `lines ${TRANSCRIPT} ${lines + 1}`,
    top: 1,
    startOf: (read) => (read.startsWith("lines ") ? Number(read.split(" ").at(-1)) : null),
    // the call is on the line after the 60 prompts
    placed: (before) => before.split("\n").length,
    cutFirstAnswer: (host, at) => {
      const real = host.readLines;
      let cut = true;
      host.readLines = async (path, from) => {
        const got = await real(path, from);
        const now = cut;
        cut = false;
        return now && got.kind === "lines" ? { ...got, text: got.text.slice(0, at) } : got;
      };
    },
  },
  {
    name: "by byte range",
    options: { bigAt: 0 },
    resumes: (bytes) => `bytes ${TRANSCRIPT} ${bytes} ${CHUNK_BYTES}`,
    top: 0,
    startOf: (read) => (read.startsWith("bytes ") ? Number(read.split(" ").at(-2)) : null),
    placed: (before) => Buffer.byteLength(before),
    cutFirstAnswer: (host, at) => {
      const real = host.readFrom;
      let cut = true;
      host.readFrom = async (path, offset, count) => {
        const got = await real(path, offset, count);
        const now = cut;
        cut = false;
        return now ? got.slice(0, at) : got;
      };
    },
  },
];

/**
 * @param {string} text
 * @param {{ bigAt?: number, callBytes?: number }} [options]
 */
const hostWith = (text, options = {}) => createFakeHost({ files: { [TRANSCRIPT]: text }, ...options });

/** @returns {import("../../../config/herdr-app/mods/session-panel/shared/append-reader.js").Cursor} */
const fromStart = () => ({ offset: 0, lines: 0, big: false });

for (const reader of READERS) {
  test(`a poll of a transcript that has not grown asks once at most and takes nothing, ${reader.name}`, async () => {
    const fake = hostWith(prompt("hello", 1) + reply(2, "m1"), reader.options);
    const store = createStore();
    const first = await loadSession(fake.host, store, TRANSCRIPT);
    const before = fake.reads.length;
    const again = await loadSession(fake.host, store, TRANSCRIPT);
    assert.ok(fake.reads.length - before <= 1, "one question to the file, or none");
    assert.equal(again.offset, first.offset);
    assert.equal(again.turns.length, 1);
  });

  test(`a transcript that grows is read from where it ended, and a half written line waits, ${reader.name}`, async () => {
    const first = prompt("hello", 1);
    const fake = hostWith(first, reader.options);
    const store = createStore();
    await loadSession(fake.host, store, TRANSCRIPT);
    fake.files.set(TRANSCRIPT, first + reply(2, "m1").slice(0, 40));
    const waiting = await loadSession(fake.host, store, TRANSCRIPT);
    assert.equal(waiting.offset, Buffer.byteLength(first), "the cursor stays at the last whole line");
    assert.equal(waiting.lines, 1);
    assert.equal(waiting.turns[0]?.reply, "");
    fake.files.set(TRANSCRIPT, first + reply(2, "m1"));
    const done = await loadSession(fake.host, store, TRANSCRIPT);
    assert.equal(done.turns[0]?.reply, "done 2");
    assert.equal(done.lines, 2);
    assert.equal(fake.reads.at(-1), reader.resumes(Buffer.byteLength(first), 1));
  });

  test(`a run that starts with nothing in memory continues from what the last one wrote down, ${reader.name}`, async () => {
    const fake = hostWith(prompt("hello", 1) + reply(2, "m1"), reader.options);
    await loadSession(fake.host, createStore({ persistEveryMs: 0 }), TRANSCRIPT);
    assert.ok(fake.files.has(`${CACHE}/s1.json`));
    const reads = fake.reads.length;
    const state = await loadSession(fake.host, createStore(), TRANSCRIPT);
    assert.ok(fake.reads.length - reads <= 1, "at most the one question whether it grew");
    assert.equal(state.turns.length, 1);
    assert.equal(state.lines, 2);
  });

  test(`a file is cut at line ends, and a line longer than a piece is read whole, ${reader.name}`, async () => {
    const long = "x".repeat(CHUNK_BYTES + 100);
    const text = `${JSON.stringify({ a: 1 })}\n${JSON.stringify({ long })}\n${JSON.stringify({ b: 2 })}\n`;
    const fake = hostWith(text, reader.options);
    const cursor = fromStart();
    /** @type {string[]} */
    const lines = [];
    await readAppended(fake.host, TRANSCRIPT, cursor, (more) => {
      lines.push(...more);
    });
    assert.deepEqual(cursor.offset, Buffer.byteLength(text));
    assert.equal(cursor.lines, 3);
    assert.deepEqual(lines.filter(Boolean).map((line) => Object.keys(JSON.parse(line))[0]), ["a", "long", "b"]);
  });

  test(`a line too long to read is stepped over, and what follows it is read, ${reader.name}`, async () => {
    // Over the limit of either reader, with characters of several bytes that a piece can end inside of.
    const long = JSON.stringify({ type: "api-request-blob", data: "é😀x".repeat(1_300_000) });
    const text = `${prompt("before", 1)}${long}\n${prompt("after", 2)}`;
    const fake = hostWith(text, reader.options);
    const state = await loadSession(fake.host, createStore(), TRANSCRIPT);
    assert.deepEqual(state.turns.map((turn) => turn.prompt), ["before", "after"]);
    assert.deepEqual([state.offset, state.lines], [Buffer.byteLength(text), 3]);
  });

  test(`a line too long to read that is still being written waits, ${reader.name}`, async () => {
    const first = prompt("before", 1);
    const fake = hostWith(first + "é".repeat(4_500_000), reader.options);
    const state = await loadSession(fake.host, createStore(), TRANSCRIPT);
    assert.deepEqual([state.offset, state.lines], [Buffer.byteLength(first), 1]);
  });

  test(`a load that has a budget stops at it and the next poll goes on, ${reader.name}`, async () => {
    const body = Array.from({ length: 30 }, (_, n) => prompt(`question ${n} ${"y".repeat(300_000)}`, n % 60)).join("");
    const fake = hostWith(body, reader.options);
    const store = createStore({ loadBytes: CHUNK_BYTES });
    let state = await loadSession(fake.host, store, TRANSCRIPT);
    assert.ok(state.offset < Buffer.byteLength(body) && state.turns.length > 0, "the first load did not take it all");
    for (let i = 0; i < 6 && state.offset < Buffer.byteLength(body); i++) state = await loadSession(fake.host, store, TRANSCRIPT);
    assert.equal(state.offset, Buffer.byteLength(body));
    assert.equal(state.turns.length, 30);
  });

  test(`a long parse is cut into slices, and the script pauses before one can pass the engine's limit, ${reader.name}`, async () => {
    // Herdr's engine stops a script that runs half a second without a host call, and says nothing. A fake clock
    // stands for the engine's speed: every piece handed to the parser costs 25 ms.
    const pieceCostMs = 25;
    const body = Array.from({ length: 200 }, (_, n) => prompt(`question ${n} ${"z".repeat(10_000)}`, n % 60)).join("");
    const fake = hostWith(body, reader.options);
    const started = fake.clock.now;
    const cursor = fromStart();
    /** @type {string[]} */
    const lines = [];
    await readAppended(fake.host, TRANSCRIPT, cursor, (more) => {
      lines.push(...more);
      fake.clock.now += pieceCostMs;
    });
    assert.equal(cursor.offset, Buffer.byteLength(body), "all of it was read");
    assert.equal(lines.length, 200, "no line was lost or doubled by the cutting");
    const marks = [started, ...fake.pauses, fake.clock.now];
    const longest = Math.max(...marks.slice(1).map((mark, i) => mark - (marks[i] ?? mark)));
    assert.ok(fake.pauses.length >= 5, `it paused ${fake.pauses.length} times`);
    assert.ok(longest <= SLICE_MS + pieceCostMs, `the longest stretch without a pause was ${longest} ms`);
  });

  test(`a parse cut into pieces is the parse of the whole, and bytes are counted, not characters, ${reader.name}`, async () => {
    const body = Array.from({ length: 120 }, (_, n) => prompt(`question ${n} ${"é".repeat(2_000)}`, n % 60)).join("");
    const state = await loadSession(hostWith(body, reader.options).host, createStore(), TRANSCRIPT);
    assert.equal(state.offset, Buffer.byteLength(body));
    assert.equal(state.turns.length, 120);
  });

  test(`a transcript with fewer lines than were read was replaced, and is read again from its start, ${reader.name}`, async () => {
    const fake = hostWith(prompt("a", 1) + prompt("b", 2) + prompt("c", 3), reader.options);
    const store = createStore();
    assert.equal((await loadSession(fake.host, store, TRANSCRIPT)).turns.length, 3);
    fake.files.set(TRANSCRIPT, prompt("new", 9));
    const state = await loadSession(fake.host, store, TRANSCRIPT);
    assert.deepEqual([state.turns.length, state.lines], [1, 1]);
  });
}

/** A call made and answered, as two transcript lines. */
const bashCall = (/** @type {string} */ id, /** @type {number} */ n) =>
  `${JSON.stringify({ type: "assistant", timestamp: `2026-12-19T10:01:${String(n).padStart(2, "0")}.000Z`, message: { id: `m-${id}`, content: [{ type: "tool_use", id, name: "Bash", input: { command: "make" } }] } })}\n` +
  `${JSON.stringify({ type: "user", timestamp: `2026-12-19T10:01:${String(n + 1).padStart(2, "0")}.000Z`, message: { content: [{ type: "tool_result", tool_use_id: id, content: "built" }] } })}\n`;

for (const reader of READERS) {
  test(`opening a call reads from where it is, not from the top of the file, ${reader.name}`, async () => {
    const before = Array.from({ length: 60 }, (_, n) => prompt(`q${n} ${"f".repeat(20_000)}`, n % 60)).join("");
    const fake = hostWith(before + bashCall("late", 1), reader.options);
    const service = createPanelService(fake.host);
    await service.session({ id: "s1" });
    fake.reads.length = 0;

    const opened = await service.call({ id: "s1", call: ["late"] });

    const [call] = /** @type {{ output: string, done: boolean }[]} */ (opened.calls);
    assert.deepEqual([call?.output, call?.done], ["built", true]);
    const starts = fake.reads.map((read) => reader.startOf(read)).filter((start) => start !== null);
    assert.ok(starts.length > 0, "the call was read through the file reader");
    assert.ok(!starts.includes(reader.top), `no read started at the top (${starts.join(", ")})`);
    assert.ok(starts.includes(reader.placed(before)), `a read started at the call (${starts.join(", ")})`);
  });
}

test("a call is read only until its result is in, not to the end of the file", async () => {
  const after = Array.from({ length: 40 }, (_, n) => prompt(`later ${n} ${"a".repeat(3_000)}`, n % 60)).join("");
  const fake = hostWith(bashCall("early", 1) + after, { callBytes: 10_000 });
  const service = createPanelService(fake.host);
  await service.session({ id: "s1" });
  fake.reads.length = 0;

  await service.call({ id: "s1", call: ["early"] });

  const reads = fake.reads.filter((read) => read.startsWith("lines")).length;
  assert.ok(reads <= 3, `${reads} reads of a file that took many more to read whole`);
});

test("a call the parse did not place is still found, by reading from the top", async () => {
  const fake = hostWith(prompt("go", 1) + bashCall("odd", 2), {});
  const store = createStore();
  const state = await loadSession(fake.host, store, TRANSCRIPT);
  assert.ok(Object.hasOwn(state.call_at, "odd"), "the parse placed it");
  state.call_at = {}; // what the parse knows of a call it did not place
  const opened = await callFlow(fake.host, store, { id: "s1", call: ["odd"] });
  assert.equal(/** @type {{ output: string }[]} */ (opened.calls)[0]?.output, "built");
});
test("a file herdr-core reads in several calls is read to its end", async () => {
  const body = Array.from({ length: 12 }, (_, n) => prompt(`q${n} ${"w".repeat(2_000)}`, n)).join("");
  const fake = hostWith(body, { callBytes: 5_000 });
  const state = await loadSession(fake.host, createStore(), TRANSCRIPT);
  assert.equal(state.turns.length, 12);
  assert.ok(fake.reads.filter((read) => read.startsWith("lines")).length >= 4, "one call returned a few lines only");
});

test("a file that grows past what herdr-core will read goes on by byte range from exactly where it was", async () => {
  const small = prompt("one", 1) + prompt("two", 2);
  const fake = hostWith(small, { bigAt: Buffer.byteLength(small) + 50 });
  const store = createStore();
  const first = await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(first.big, false);
  fake.files.set(TRANSCRIPT, small + prompt("three", 3) + prompt("four", 4));
  const state = await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(state.big, true);
  assert.deepEqual([state.turns.length, state.lines], [4, 4]);
  assert.equal(state.offset, Buffer.byteLength(small + prompt("three", 3) + prompt("four", 4)));
  assert.equal(fake.reads.at(-1)?.startsWith("bytes"), true, "the last read was by byte range");
  fake.files.set(TRANSCRIPT, `${fake.files.get(TRANSCRIPT)}${prompt("five", 5)}`);
  assert.equal((await loadSession(fake.host, store, TRANSCRIPT)).turns.length, 5, "and it keeps going that way");
});

test("an answer that is cut ends the pass at the last whole line it holds, whichever way it was read", async () => {
  const text = prompt("a", 1) + prompt("b", 2);
  for (const reader of READERS) {
    const fake = hostWith(text, reader.options);
    reader.cutFirstAnswer(fake.host, prompt("a", 1).length + 20);
    const state = await loadSession(fake.host, createStore({ loadBytes: 1 }), TRANSCRIPT);
    assert.equal(state.turns.length, 1, `${reader.name}: the half line is not read`);
    assert.equal(state.offset, Buffer.byteLength(prompt("a", 1)));
    assert.equal((await loadSession(fake.host, createStore(), TRANSCRIPT)).turns.length, 2, `${reader.name}: the next pass goes on from there`);
  }
});
test("a transcript that is gone is an error the service names, and drops what it kept", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("a", 1) } });
  const service = createPanelService(fake.host);
  assert.equal((await service.session({ id: "s1" })).session, "s1");
  fake.files.delete(TRANSCRIPT);
  assert.deepEqual(await service.session({ id: "s1" }), { error: "transcript not found" });
  assert.deepEqual(await service.session({ id: "nope" }), { error: "transcript not found" });
});

test("a terminal with no process of a session under it is told so, and a pid that is not running too", async () => {
  const record = { pid: 50, sessionId: "s1", updatedAt: 1 };
  const fake = createFakeHost({
    files: { [TRANSCRIPT]: prompt("a", 1), [`${HOME}/.claude/sessions/50.json`]: JSON.stringify(record) },
    parents: new Map([[50, 40], [40, 1], [7, 1]]),
    bootMs: 0,
  });
  const service = createPanelService(fake.host);
  assert.equal((await service.session({ pid: 40 })).session, "s1");
  assert.deepEqual(await service.session({ pid: 7 }), { error: "no running Claude Code session under that process" });
  assert.deepEqual(await service.session({ pid: 12345 }), { error: "no running Claude Code session under that process" });
});

/** A terminal (40) showing the background session s1, whose own process (60) is under the service (9). */
const attachedTo = (/** @type {{ alive?: boolean, direct?: boolean }} */ { alive = true, direct = false } = {}) =>
  createFakeHost({
    files: {
      [TRANSCRIPT]: prompt("a", 1),
      [`${PROJECT}/s2.jsonl`]: prompt("b", 1),
      [`${HOME}/.claude/sessions/60.json`]: JSON.stringify({ pid: 60, sessionId: "s1", jobId: "3b930860", kind: "bg", updatedAt: 9 }),
      [`${HOME}/.claude/sessions/52.json`]: JSON.stringify({ pid: 52, sessionId: "s2", updatedAt: 1 }),
    },
    // A process that is not there has no row: its parent here is one nothing else has.
    parents: new Map([[40, 1], [51, 40], [9, 1], [alive ? 60 : 61, 9], [direct ? 52 : 53, 40]]),
    attached: new Map([[51, "3b930860"]]),
  });

test("a terminal that shows a background session finds it through its attach process", async () => {
  const service = createPanelService(attachedTo().host);
  assert.equal((await service.session({ pid: 40 })).session, "s1");
  assert.equal((await service.session({ pid: 40 })).session, "s1", "and again from what was kept");
  assert.deepEqual(await service.session({ pid: 9 + 1 }), { error: "no running Claude Code session under that process" });
});

test("a terminal still attached to a session that ended has none, and a session of its own comes first", async () => {
  const ended = createPanelService(attachedTo({ alive: false }).host);
  assert.deepEqual(await ended.session({ pid: 40 }), { error: "no running Claude Code session under that process" });
  const own = createPanelService(attachedTo({ direct: true }).host);
  assert.equal((await own.session({ pid: 40 })).session, "s2");
});

test("which session runs under a terminal is looked up once a minute, its status each time", async () => {
  const record = { pid: 50, sessionId: "s1", updatedAt: 1, status: "busy" };
  const fake = createFakeHost({
    files: { [TRANSCRIPT]: prompt("a", 1), [`${HOME}/.claude/sessions/50.json`]: JSON.stringify(record) },
    parents: new Map([[50, 40], [40, 1]]),
  });
  const service = createPanelService(fake.host);
  assert.equal((await service.session({ pid: 40 })).status, "busy");
  let tables = 0;
  const table = fake.host.processTable;
  fake.host.processTable = async () => {
    tables += 1;
    return table();
  };
  fake.files.set(`${HOME}/.claude/sessions/50.json`, JSON.stringify({ ...record, status: "idle" }));
  assert.equal((await service.session({ pid: 40 })).status, "idle");
  assert.equal(tables, 0, "no process table within the minute");
  fake.clock.now += 61_000;
  await service.session({ pid: 40 });
  assert.equal(tables, 1);
});

test("an unchanged session is answered with its stamp alone, and git is asked once in ten seconds", async () => {
  /** @type {string[]} */
  const asked = [];
  const fake = createFakeHost({
    files: { [TRANSCRIPT]: prompt("a", 1) },
    run: (command, args) => {
      asked.push(`${command} ${args.slice(4).join(" ")}`);
      return answer(args.includes("status") ? "# branch.head main\n" : "");
    },
  });
  const service = createPanelService(fake.host);
  const first = await service.session({ id: "s1" });
  assert.equal(first.facts && /** @type {{ branch: string }} */ (first.facts).branch, "main");
  const again = await service.session({ id: "s1", known: String(first.stamp) });
  assert.equal(again.unchanged, true);
  assert.equal(asked.filter((line) => line.startsWith("git status")).length, 1);
  fake.clock.now += 11_000;
  await service.session({ id: "s1" });
  assert.equal(asked.filter((line) => line.startsWith("git status")).length, 2);
});

test("git that fails or is missing leaves the facts without a branch rather than the answer without facts", async () => {
  const failing = createFakeHost({ files: { [TRANSCRIPT]: prompt("a", 1) }, run: () => answer("", 128) });
  const missing = createFakeHost({ files: { [TRANSCRIPT]: prompt("a", 1) } });
  for (const { host } of [failing, missing]) {
    const result = await createPanelService(host).session({ id: "s1" });
    assert.equal(result.session, "s1");
    assert.equal(/** @type {{ branch?: string }} */ (result.facts).branch, undefined);
  }
});

test("the Plans tab is there when plan-conveyor is installed and a Python can run it, and says why not", async () => {
  const script = `${HOME}/.agents/skills/plan-conveyor/scripts/plans.py`;
  const without = createPanelService(createFakeHost({ files: {} }).host);
  assert.deepEqual(await without.installed(), { plans: false });
  assert.deepEqual(await without.plans({ cwd: "/x" }), { error: "plan-conveyor is not installed" });

  const noPython = createPanelService(createFakeHost({ files: { [script]: "" } }).host);
  assert.deepEqual(await noPython.installed(), { plans: false });
  assert.match(String((await noPython.plans({ cwd: "/x" })).error), /python3 is not installed/u);

  const fallsBack = createFakeHost({
    files: { [script]: "" },
    run: (command) => (command === "python" ? answer("[]") : undefined),
  });
  const service = createPanelService(fallsBack.host);
  assert.deepEqual(await service.installed(), { plans: true });
  assert.equal((await service.plans({ cwd: "/x" })).counts && true, true, "python is tried after python3");
});

test("a Windows machine runs plans.py with python, then py", async () => {
  const script = `${HOME}/.agents/skills/plan-conveyor/scripts/plans.py`;
  /** @type {string[]} */
  const tried = [];
  const fake = createFakeHost({
    platform: "win32",
    files: { [script]: "" },
    run: (command, args) => {
      tried.push([command, ...args.slice(0, 1)].join(" "));
      return command === "py" ? answer("[]") : answer("", 9009);
    },
  });
  const result = await createPanelService(fake.host).plans({ cwd: "C:/work/app" });
  assert.equal(result.cwd, "C:/work/app");
  assert.deepEqual(tried.slice(0, 2), [`python ${script}`, "py -3"]);
});

test("a call is read from the transcript in pieces and a subagent's report is put where its launch was", async () => {
  const use = JSON.stringify({ type: "assistant", timestamp: "2026-12-19T10:00:02.000Z", message: { id: "m1", content: [{ type: "tool_use", id: "t-agent", name: "Agent", input: { description: "watch" } }] } });
  const result = JSON.stringify({ type: "user", timestamp: "2026-12-19T10:00:03.000Z", message: { content: [{ type: "tool_result", tool_use_id: "t-agent", content: "launched" }] } });
  const report = JSON.stringify({ type: "assistant", timestamp: "2026-12-19T10:00:09.000Z", message: { id: "s1", stop_reason: "end_turn", content: [{ type: "text", text: "all quiet" }] } });
  const fake = createFakeHost({
    files: {
      [TRANSCRIPT]: `${prompt("go", 1)}${use}\n${result}\n`,
      [`${PROJECT}/s1/subagents/agent-w.jsonl`]: `${report}\n`,
      [`${PROJECT}/s1/subagents/agent-w.meta.json`]: JSON.stringify({ toolUseId: "t-agent", requestShape: "background", finished: true }),
    },
  });
  const done = await createPanelService(fake.host).call({ id: "s1", call: ["t-agent"] });
  const [call] = /** @type {{ output: string, report: boolean, done: boolean }[]} */ (done.calls);
  assert.deepEqual([call?.output, call?.report, call?.done], ["all quiet", true, true]);
});

test("a call that is not in the transcript is left out of the answer, not an error", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("go", 1) } });
  assert.deepEqual(await createPanelService(fake.host).call({ id: "s1", call: ["nope"] }), { calls: [] });
});

test("a subagent that finished and stopped growing is not read again", async () => {
  const body = JSON.stringify({ type: "assistant", timestamp: "2026-12-19T10:00:09.000Z", message: { id: "x1", stop_reason: "end_turn", model: "claude-haiku-5-5", usage: { input_tokens: 5, output_tokens: 1 }, content: [] } });
  const meta = `${PROJECT}/s1/subagents/agent-a.meta.json`;
  const fake = createFakeHost({
    files: { [TRANSCRIPT]: prompt("go", 1), [`${PROJECT}/s1/subagents/agent-a.jsonl`]: `${body}\n`, [meta]: JSON.stringify({ toolUseId: "t1" }) },
  });
  const store = createStore();
  await loadSession(fake.host, store, TRANSCRIPT);
  let metaReads = 0;
  const readText = fake.host.readText;
  fake.host.readText = async (path) => {
    if (path === meta) metaReads += 1;
    return readText(path);
  };
  await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(metaReads, 0);
});

test("a row opened while the panel polls shares the poll's load, so no line is parsed twice", async () => {
  const use = JSON.stringify({ type: "assistant", timestamp: "2026-12-19T10:00:02.000Z", message: { id: "m1", content: [{ type: "tool_use", id: "t-read", name: "Read", input: { file_path: "/a" } }] } });
  const fake = createFakeHost({ files: { [TRANSCRIPT]: `${prompt("go", 1)}${use}\n` } });
  const service = createPanelService(fake.host);
  const [timeline, opened] = await Promise.all([service.session({ id: "s1" }), service.call({ id: "s1", call: ["t-read"] })]);
  assert.deepEqual([timeline.session, /** @type {unknown[]} */ (opened.calls).length], ["s1", 1]);
  const state = service.store.states.get("s1");
  assert.deepEqual([state?.turns.length, state?.turns[0]?.calls.length], [1, 1]);
  assert.equal(service.store.loads.size, 0);
});

test("a load the engine ended is given up with the read, and the next poll starts afresh", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("a", 1) } });
  const service = createPanelService(fake.host);
  await service.session({ id: "s1" });
  // Two pieces of text (shared/slices.js), and a clock on which the first has used up its slice.
  fake.files.set(TRANSCRIPT, `${prompt("a", 1)}${prompt("b".repeat(70_000), 2)}${prompt("c", 3)}`);
  fake.host.now = () => {
    fake.clock.now += 100;
    return fake.clock.now;
  };
  const pause = fake.host.pause;
  /** @type {() => void} */
  let stopped = () => {};
  const inside = new Promise((resolve) => {
    stopped = () => resolve(undefined);
  });
  // What the engine does to a script that runs too long: the lines are half in, and nothing ever comes back.
  fake.host.pause = () => {
    stopped();
    return new Promise(() => {});
  };
  const ended = service.session({ id: "s1" });
  await inside;
  const waiting = service.call({ id: "s1", call: ["none"] });
  fake.host.pause = pause;
  await service.lost();
  assert.deepEqual(await ended, { error: "the read of the session was given up" });
  assert.deepEqual(await waiting, { calls: [] }, "whoever waited for it goes on without a parse");
  const again = await service.session({ id: "s1" });
  assert.equal(/** @type {unknown[]} */ (again.turns).length, 3, "the half read lines are not in twice");
});

test("a host that fails is an error the service reports, never a rejection", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("go", 1) } });
  fake.host.readLines = async () => {
    throw new HostError("hc: cannot start");
  };
  assert.deepEqual(await createPanelService(fake.host).session({ id: "s1" }), { error: "hc: cannot start" });
});

/** @param {Partial<import("../../../config/herdr-app/mods/session-panel/core/types.js").Agent>} changes */
const agentWith = (changes) => ({ ...newAgent(), call: "t1", lines: 5, ...changes });

for (const { name, agent, running, poll, due } of [
  { name: "one never read", agent: agentWith({ call: null, lines: 0 }), running: false, poll: 3, due: true },
  { name: "one that is running, every poll", agent: agentWith({ ended: false }), running: true, poll: 3, due: true },
  { name: "one that ended, not on an ordinary poll", agent: agentWith({ ended: true }), running: false, poll: 3, due: false },
  { name: "one that ended, again every twentieth poll", agent: agentWith({ ended: true }), running: false, poll: FINISHED_RECHECK * 2, due: true },
  { name: "one that changed lately, every poll", agent: agentWith({ quiet: 2 }), running: false, poll: 3, due: true },
  { name: "one that has not changed for a while, not on an ordinary poll", agent: agentWith({ quiet: 3 }), running: false, poll: 3, due: false },
  { name: "one that has not changed for a while, now and then", agent: agentWith({ quiet: 9 }), running: false, poll: 16, due: true },
]) {
  test(`a subagent's file is asked about only when it is due: ${name}`, () => {
    assert.equal(dueForRead(agent, running, poll), due);
  });
}

for (const { name, done, running, then } of [
  { name: "one still at work is not done, whatever it wrote so far", done: true, running: true, then: false },
  { name: "one that ended is done", done: true, running: false, then: true },
  { name: "one whose call has no result yet is not done", done: false, running: false, then: false },
]) {
  test(`a subagent's call with its report in place: ${name}`, () => {
    /** @type {Record<string, unknown>} */
    const entry = { id: "t", kind: "agent", output: "", lines: 0, done };
    addReport(entry, "so far", running, false);
    assert.deepEqual([entry.output, entry.done], ["so far", then]);
  });
}

/** @param {string} id @param {object[]} content @param {string} [stop] @returns {string} a subagent's record, a whole line */
const said = (id, content, stop = "tool_use") =>
  `${JSON.stringify({ type: "assistant", timestamp: "2026-12-19T10:00:09.000Z", message: { id, stop_reason: stop, content } })}\n`;
/** @param {string} text */
const words = (text) => ({ type: "text", text });
/** @param {string} message */
const handback = (message) => ({ type: "tool_use", id: "t-back", name: "SubagentHandback", input: { message } });

/**
 * A session that launched one background subagent.
 * @param {string} work the subagent's transcript
 * @param {boolean} finished
 */
function withSubagent(work, finished) {
  const use = JSON.stringify({ type: "assistant", timestamp: "2026-12-19T10:00:02.000Z", message: { id: "m1", content: [{ type: "tool_use", id: "t-agent", name: "Agent", input: { description: "watch" } }] } });
  const result = JSON.stringify({ type: "user", timestamp: "2026-12-19T10:00:03.000Z", message: { content: [{ type: "tool_result", tool_use_id: "t-agent", content: "launched" }] } });
  const path = `${PROJECT}/s1/subagents/agent-w.jsonl`;
  const fake = createFakeHost({
    files: {
      [TRANSCRIPT]: `${prompt("go", 1)}${use}\n${result}\n`,
      [path]: work,
      [`${PROJECT}/s1/subagents/agent-w.meta.json`]: JSON.stringify({ toolUseId: "t-agent", requestShape: "background", finished }),
    },
  });
  /** @type {number[]} */
  const readFrom = [];
  const readLines = fake.host.readLines;
  fake.host.readLines = async (file, line) => {
    if (file === path) readFrom.push(line);
    return readLines(file, line);
  };
  return { fake, path, readFrom };
}

/**
 * @param {ReturnType<typeof createPanelService>} service
 * @returns {Promise<[unknown, unknown]>} the report the row shows, and whether the call is done
 */
async function openAgent(service) {
  const answered = await service.call({ id: "s1", call: ["t-agent"] });
  const [call] = /** @type {{ output: string, done: boolean }[]} */ (answered.calls);
  return [call?.output, call?.done];
}

test("a subagent's report is read from where the parse saw it, not from the top of its transcript", async () => {
  const work = said("a1", [words("looking")]) + said("a2", [words(" ")]) + said("a3", [handback("found it")]) + said("a4", [words("bye")], "end_turn");
  const { fake, readFrom } = withSubagent(work, true);
  const service = createPanelService(fake.host);
  await service.session({ id: "s1" });
  readFrom.length = 0;
  assert.deepEqual(await openAgent(service), ["found it", true]);
  assert.deepEqual(readFrom, [3]);
});

test("a subagent that wrote nothing yet is read on from where the parse stopped", async () => {
  const { fake, path, readFrom } = withSubagent(said("a1", [words(" ")]), false);
  const service = createPanelService(fake.host);
  await service.session({ id: "s1" });
  readFrom.length = 0;
  assert.deepEqual(await openAgent(service), ["", false]);
  assert.ok(readFrom.every((line) => line === 2), `read from ${readFrom}`);
  fake.files.set(path, `${fake.files.get(path)}${said("a2", [words("half way")])}`);
  assert.deepEqual(await openAgent(service), ["half way", false], "and what it writes is shown, still not done");
});

test("a parse kept by an earlier version, which did not note where the report is, is read from the top", async () => {
  const { fake, readFrom } = withSubagent(said("a1", [handback("the first")]) + said("a2", [words("more")], "end_turn"), true);
  const service = createPanelService(fake.host);
  await service.session({ id: "s1" });
  const agent = service.store.states.get("s1")?.agents["agent-w.jsonl"];
  assert.ok(agent !== undefined);
  delete agent.report;
  readFrom.length = 0;
  assert.deepEqual(await openAgent(service), ["the first", true]);
  assert.equal(readFrom[0], 1);
});
