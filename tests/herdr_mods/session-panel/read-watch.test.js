// What is kept about a read of the session that was slow or never answered, so that the next stall names
// its cause: the call it was waiting for, or that it was waiting for none.
import assert from "node:assert/strict";
import test from "node:test";
import { LOG_LINES, LOG_NAME, logRead, SLOW_LOG_MS, watchRead } from "../../../config/herdr-app/mods/session-panel/flows/read-watch.js";
import { createPanelService } from "../../../config/herdr-app/mods/session-panel/flows/service.js";
import { CACHE, HOME, createFakeHost } from "./support/fake-host.js";

const TRANSCRIPT = `${HOME}/.claude/projects/-home-tester-work-app/s1.jsonl`;
const SECRET = "a prompt nobody else should read";
const LINE = `${JSON.stringify({ type: "user", timestamp: "2026-12-19T10:00:01.000Z", uuid: "u1", cwd: "/home/tester/work/app", message: { role: "user", content: SECRET } })}\n`;

/** @param {ReturnType<typeof createFakeHost>} fake */
const logged = (fake) => JSON.parse(fake.files.get(`${CACHE}/${LOG_NAME}`) ?? "[]");
const session = () => createFakeHost({ files: { [TRANSCRIPT]: LINE } });

/** Every pending promise that can settle does. */
const settle = () => new Promise((resolve) => setImmediate(resolve));

test("a quick read leaves no line", async () => {
  const fake = session();
  assert.equal((await createPanelService(fake.host).session({ id: "s1" })).session, "s1");
  assert.deepEqual(logged(fake), []);
});

test("a slow read leaves one, which names the slowest call and the sizes and nothing of the session", async () => {
  const fake = session();
  const real = fake.host.readLines;
  fake.host.readLines = async (path, from) => {
    fake.clock.now += SLOW_LOG_MS;
    return real(path, from);
  };

  await createPanelService(fake.host).session({ id: "s1" });

  const [line, ...others] = logged(fake);
  assert.deepEqual(others, []);
  assert.equal(line.outcome, "slow");
  assert.ok(line.ms >= SLOW_LOG_MS);
  assert.equal(line.slowest.call, "readLines");
  assert.equal(line.waiting, null);
  assert.equal(line.textRead, LINE.length);
  const text = fake.files.get(`${CACHE}/${LOG_NAME}`) ?? "";
  for (const private_ of [SECRET, HOME, "s1"]) assert.ok(!text.includes(private_), `the log holds ${private_}`);
});

test("a read given up on names the call that never answered", async () => {
  const fake = session();
  fake.host.readLines = () => new Promise(() => {});
  const service = createPanelService(fake.host);
  void service.session({ id: "s1" });
  await settle();
  fake.clock.now += 60_000;

  await service.lost();

  const [line] = logged(fake);
  assert.deepEqual([line.outcome, line.waiting, line.quietMs], ["lost", "readLines", 60_000]);
});

test("a read the engine ended between two calls waits for none, and names the last one", async () => {
  const fake = session();
  const read = watchRead(fake.host);
  await read.host.exists(TRANSCRIPT);
  fake.clock.now += 60_000;

  const line = read.line("lost");

  assert.deepEqual([line.waiting, line.last, line.calls, line.quietMs], [null, "exists", 1, 60_000]);
});

test("giving up with no read in flight writes nothing", async () => {
  const fake = session();
  await createPanelService(fake.host).lost();
  assert.deepEqual(logged(fake), []);
});

test("the log keeps the newest lines, starts over when it is garbage, and never fails a read", async () => {
  const fake = session();
  fake.files.set(`${CACHE}/${LOG_NAME}`, "{ not json");
  for (let i = 0; i < LOG_LINES + 5; i++) {
    fake.clock.now += 1000;
    await logRead(fake.host, watchRead(fake.host).line("slow"));
  }
  const lines = logged(fake);
  assert.equal(lines.length, LOG_LINES);
  assert.equal(lines.at(-1).at, new Date(fake.clock.now).toISOString());

  fake.host.writeCache = async () => {
    throw new Error("no room");
  };
  await logRead(fake.host, watchRead(fake.host).line("slow"));
});
