// The flows of the session panel on a fake Host, for what the goldens (which are what the Python did over
// finished files) cannot say: how little a poll reads, what a cut or a missing answer does, what is kept
// between polls and what is written out.
import assert from "node:assert/strict";
import test from "node:test";
import { addReport } from "../../../config/herdr-app/mods/session-panel/core/call-details.js";
import { createPanelService } from "../../../config/herdr-app/mods/session-panel/flows/service.js";
import { createStore } from "../../../config/herdr-app/mods/session-panel/flows/store.js";
import { CHUNK_BYTES, loadSession, readAppended } from "../../../config/herdr-app/mods/session-panel/flows/transcripts.js";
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

test("a poll of a transcript that has not grown reads nothing of it", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("hello", 1) + reply(2, "m1") } });
  const store = createStore();
  await loadSession(fake.host, store, TRANSCRIPT);
  const before = fake.reads.length;
  await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(fake.reads.length, before, "no read of the transcript the second time");
});

test("a transcript that grows is read from where it ended, and a half written line waits", async () => {
  const first = prompt("hello", 1);
  const fake = createFakeHost({ files: { [TRANSCRIPT]: first } });
  const store = createStore();
  await loadSession(fake.host, store, TRANSCRIPT);
  const half = reply(2, "m1").slice(0, 40);
  fake.files.set(TRANSCRIPT, first + half);
  const waiting = await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(waiting.offset, Buffer.byteLength(first), "the offset stays at the last whole line");
  assert.equal(waiting.turns[0]?.reply, "");
  fake.files.set(TRANSCRIPT, first + reply(2, "m1"));
  const done = await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(done.turns[0]?.reply, "done 2");
  assert.deepEqual(fake.reads.at(-1)?.split(" ").slice(1, 2), [String(Buffer.byteLength(first))]);
});

test("a run that starts with nothing in memory continues from what the last one wrote down", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("hello", 1) + reply(2, "m1") } });
  await loadSession(fake.host, createStore({ persistEveryMs: 0 }), TRANSCRIPT);
  assert.ok(fake.files.has(`${CACHE}/s1.json`));
  const reads = fake.reads.length;
  const state = await loadSession(fake.host, createStore(), TRANSCRIPT);
  assert.equal(fake.reads.length, reads, "nothing of the transcript is read again");
  assert.equal(state.turns.length, 1);
});

test("a changed parse is written out at most once in the time asked for", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("hello", 1) } });
  const store = createStore({ persistEveryMs: 15_000 });
  await loadSession(fake.host, store, TRANSCRIPT);
  const first = fake.files.get(`${CACHE}/s1.json`);
  fake.files.set(TRANSCRIPT, prompt("hello", 1) + reply(2, "m1"));
  fake.clock.now += 5000;
  await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(fake.files.get(`${CACHE}/s1.json`), first, "five seconds on, still the first write");
  fake.files.set(TRANSCRIPT, prompt("hello", 1) + reply(2, "m1") + prompt("again", 3));
  fake.clock.now += 11_000;
  await loadSession(fake.host, store, TRANSCRIPT);
  assert.notEqual(fake.files.get(`${CACHE}/s1.json`), first);
});

test("a file read in pieces is cut at line ends, and a line longer than a piece is read whole", async () => {
  const long = "x".repeat(CHUNK_BYTES + 100);
  const text = `${JSON.stringify({ a: 1 })}\n${JSON.stringify({ long })}\n${JSON.stringify({ b: 2 })}\n`;
  const fake = createFakeHost({ files: { [TRANSCRIPT]: text } });
  /** @type {string[]} */
  const lines = [];
  const end = await readAppended(fake.host, TRANSCRIPT, 0, Buffer.byteLength(text), (more) => lines.push(...more));
  assert.equal(end, Buffer.byteLength(text));
  assert.deepEqual(lines.filter(Boolean).map((line) => Object.keys(JSON.parse(line))[0]), ["a", "long", "b"]);
});

test("a load that has a budget stops at it and the next poll goes on", async () => {
  const body = Array.from({ length: 30 }, (_, n) => prompt(`question ${n} ${"y".repeat(300_000)}`, n % 60)).join("");
  const fake = createFakeHost({ files: { [TRANSCRIPT]: body } });
  const store = createStore({ loadBytes: CHUNK_BYTES });
  const first = await loadSession(fake.host, store, TRANSCRIPT);
  assert.ok(first.offset < Buffer.byteLength(body) && first.turns.length > 0);
  let state = first;
  for (let i = 0; i < 5 && state.offset < Buffer.byteLength(body); i++) state = await loadSession(fake.host, store, TRANSCRIPT);
  assert.equal(state.offset, Buffer.byteLength(body));
  assert.equal(state.turns.length, 30);
});

test("a long parse is cut into slices, and the script pauses before one can pass the engine's limit", async () => {
  // Herdr's engine stops a script that runs half a second without a host call, and says nothing. A fake clock
  // stands for the engine's speed: every piece handed to the parser costs 25 ms.
  const pieceCostMs = 25;
  const body = Array.from({ length: 200 }, (_, n) => prompt(`question ${n} ${"z".repeat(10_000)}`, n % 60)).join("");
  const fake = createFakeHost({ files: { [TRANSCRIPT]: body } });
  const started = fake.clock.now;
  /** @type {string[]} */
  const lines = [];
  const end = await readAppended(fake.host, TRANSCRIPT, 0, Buffer.byteLength(body), (more) => {
    lines.push(...more);
    fake.clock.now += pieceCostMs;
  });
  assert.equal(end, Buffer.byteLength(body), "all of it was read");
  assert.equal(lines.length, 200, "no line was lost or doubled by the cutting");
  const marks = [started, ...fake.pauses, fake.clock.now];
  const longest = Math.max(...marks.slice(1).map((mark, i) => mark - (marks[i] ?? mark)));
  assert.ok(fake.pauses.length >= 5, `it paused ${fake.pauses.length} times`);
  assert.ok(longest <= SLICE_MS + pieceCostMs, `the longest stretch without a pause was ${longest} ms`);
});

test("a parse that is cut into pieces is the parse of the whole", async () => {
  const body = Array.from({ length: 120 }, (_, n) => prompt(`question ${n} ${"é".repeat(2_000)}`, n % 60)).join("");
  const sliced = createFakeHost({ files: { [TRANSCRIPT]: body } });
  const state = await loadSession(sliced.host, createStore(), TRANSCRIPT);
  assert.equal(state.offset, Buffer.byteLength(body), "the offset counts bytes, though the text is multibyte");
  assert.equal(state.turns.length, 120);
});

test("an answer that is cut ends the pass at the last whole line it holds", async () => {
  const text = prompt("a", 1) + prompt("b", 2);
  const fake = createFakeHost({ files: { [TRANSCRIPT]: text } });
  const real = fake.host.readFrom;
  let cut = true;
  fake.host.readFrom = async (path, offset, count) => {
    const got = await real(path, offset, count);
    const shown = cut ? got.slice(0, prompt("a", 1).length + 20) : got;
    cut = false;
    return shown;
  };
  const state = await loadSession(fake.host, createStore({ loadBytes: 1 }), TRANSCRIPT);
  assert.equal(state.turns.length, 1, "the half line is not read");
  assert.equal(state.offset, Buffer.byteLength(prompt("a", 1)));
  assert.equal((await loadSession(fake.host, createStore(), TRANSCRIPT)).turns.length, 2, "the next pass goes on from there");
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

test("history lists a folder's sessions newest first with whether one runs", async () => {
  const fake = createFakeHost({
    files: { [`${PROJECT}/a.jsonl`]: prompt("first", 1), [`${PROJECT}/b.jsonl`]: prompt("second", 2) },
    mtimes: { [`${PROJECT}/a.jsonl`]: 100, [`${PROJECT}/b.jsonl`]: 200 },
  });
  const result = await createPanelService(fake.host).history({ cwd: "/home/tester/work/app" });
  assert.deepEqual(
    /** @type {{ id: string, first: string }[]} */ (result.sessions).map((one) => [one.id, one.first]),
    [["b", "second"], ["a", "first"]],
  );
});

test("a host that fails is an error the service reports, never a rejection", async () => {
  const fake = createFakeHost({ files: { [TRANSCRIPT]: prompt("go", 1) } });
  fake.host.statFile = async () => {
    throw new HostError("stat: cannot start");
  };
  assert.deepEqual(await createPanelService(fake.host).session({ id: "s1" }), { error: "stat: cannot start" });
});

test("addReport marks a background subagent still at work as not done", () => {
  /** @type {Record<string, unknown>} */
  const entry = { id: "t", kind: "agent", output: "", lines: 0, done: true };
  addReport(entry, "", { requestShape: "background" }, false);
  assert.equal(entry.done, false);
});
