// The commands a person runs (save, list) and the operating-system access under them, against fakes
// that answer only what a test scripted.
import assert from "node:assert/strict";
import test from "node:test";
import { HostError } from "../../../config/herdr-app/mods/herdr-sessions/shared/errors.js";
import { parseIsoInstant } from "../../../config/herdr-app/mods/herdr-sessions/shared/iso-time.js";
import { listSnapshots } from "../../../config/herdr-app/mods/herdr-sessions/flows/list.js";
import { READ_LIMIT_BYTES, createOsAccess } from "../../../config/herdr-app/mods/herdr-sessions/shared/os-access.js";
import { createOsActions } from "../../../config/herdr-app/mods/herdr-sessions/flows/os-actions.js";
import { saveSnapshot } from "../../../config/herdr-app/mods/herdr-sessions/flows/save.js";
import { createFakeHost, createMemoryFiles } from "./support/fake-host.js";

/** @import { Host } from "../../../config/herdr-app/mods/herdr-sessions/flows/host-type.js" */

const STATE = "/state";
const TAKEN = parseIsoInstant("2026-12-21T04:05:06+02:00");

const LAYOUT = {
  version: 3,
  value: {
    spaces: [
      {
        id: "sp1",
        name: "site",
        tabs: [
          { id: "tb1", name: "web", root: { type: "block", id: "p1", content: { terminal: "t1" } } },
        ],
      },
    ],
  },
};
const TERMINALS = { terminals: [{ address: "t1", state: "live", cwd: "/work/site", title: "bash" }] };

/**
 * @param {ReturnType<typeof createMemoryFiles>} fs
 * @param {Partial<Host>} [over]
 * @returns {Host}
 */
function hostOver(fs, over = {}) {
  return createFakeHost({
    now: () => TAKEN,
    utcOffsetMinutes: () => 120,
    processTable: async () => ({ parents: new Map(), attached: new Map(), bootMs: TAKEN - 3_600_000 }),
    hcCall: async () => [LAYOUT, TERMINALS],
    readText: fs.readText,
    writeText: fs.writeText,
    listDir: fs.listDir,
    exists: fs.exists,
    makeDir: async () => {},
    removeFiles: fs.removeFiles,
    ...over,
  }).host;
}

test("saving writes a snapshot named by the local time, and saving the same layout again writes nothing", async () => {
  const fs = createMemoryFiles();
  const host = hostOver(fs);

  const first = await saveSnapshot(host, { stateDir: STATE });
  const second = await saveSnapshot(host, { stateDir: STATE });

  assert.equal(first.status, "saved");
  assert.deepEqual([...fs.files.keys()], [`${STATE}/snapshots/20261221T040506.json`]);
  assert.equal(second.status, "unchanged");
  const snap = JSON.parse(fs.files.get(`${STATE}/snapshots/20261221T040506.json`) ?? "null");
  assert.equal(snap.taken, "2026-12-21T04:05:06+02:00");
  assert.equal(snap.spaces[0].tabs[0].panes[0].cwd, "/work/site");
});

test("a layout with no spaces is not saved", async () => {
  const fs = createMemoryFiles();
  const host = hostOver(fs, { hcCall: async () => [{ version: 1, value: { spaces: [] } }, { terminals: [] }] });

  assert.equal((await saveSnapshot(host, { stateDir: STATE })).status, "empty");
  assert.equal(fs.files.size, 0);
});

test("a snapshot that cannot be read stops saving with an error that names it, and writes nothing", async () => {
  const fs = createMemoryFiles({ [`${STATE}/snapshots/20260101T000000.json`]: "{not json" });
  const host = hostOver(fs);

  await assert.rejects(saveSnapshot(host, { stateDir: STATE }), /20260101T000000\.json is not JSON/u);
  assert.equal(fs.files.size, 1);
});

test("an answer from herdr-core of the wrong shape is a host error, not an error about undefined", async () => {
  const fs = createMemoryFiles();
  const host = hostOver(fs, { hcCall: async () => [LAYOUT, { nothing: true }] });

  await assert.rejects(saveSnapshot(host, { stateDir: STATE }), HostError);
});

test("listing says what each snapshot holds and which are from before this boot", async () => {
  const fs = createMemoryFiles();
  const host = hostOver(fs);
  await saveSnapshot(host, { stateDir: STATE });
  const later = hostOver(fs, { processTable: async () => ({ parents: new Map(), attached: new Map(), bootMs: TAKEN + 1000 }) });

  const lines = await listSnapshots(later, { stateDir: STATE });

  assert.equal(lines.length, 1);
  assert.match(lines[0] ?? "", /^20261221T040506\.json {2}1 space.*\(before this boot\)$/u);
  assert.deepEqual(await listSnapshots(hostOver(createMemoryFiles()), { stateDir: STATE }), [
    `no snapshots in ${STATE}/snapshots`,
  ]);
});

test("the default state folder is under the home directory", async () => {
  const fs = createMemoryFiles();
  const host = hostOver(fs);

  await saveSnapshot(host, { stateDir: undefined });

  assert.deepEqual([...fs.files.keys()], ["/home/test/.local/state/herdr-sessions/snapshots/20261221T040506.json"]);
});

/**
 * @param {{ code?: number, stdout?: string, stderr?: string }} [answer]
 * @returns {{ access: ReturnType<typeof createOsAccess> & ReturnType<typeof createOsActions>, ran: { command: string, args: string[], timeout?: number }[] }}
 */
function accessAnswering(answer = {}) {
  /** @type {{ command: string, args: string[], timeout?: number }[]} */
  const ran = [];
  /** @type {import("../../../config/herdr-app/mods/herdr-sessions/shared/os-types.js").Run} */
  const run = async (command, args, options) => {
    ran.push({ command, args, timeout: options?.timeout });
    return { code: answer.code ?? 0, stdout: answer.stdout ?? "", stderr: answer.stderr ?? "" };
  };
  return { access: { ...createOsAccess(run, "linux", async () => { throw new Error("unscripted hc"); }), ...createOsActions(run, "linux") }, ran };
}

test("every program the access layer starts has a deadline", async () => {
  const { access, ran } = accessAnswering({ stdout: "boot 1000000\n 1 0\n" });

  await access.statFile("/p");
  await access.readFrom("/p", 0, 10);
  await access.processTable();

  assert.equal(ran.length, 3);
  assert.ok(ran.every((one) => typeof one.timeout === "number" && one.timeout > 0));
});

test("a missing file is no stat, and a failed read is an error that carries what the program said", async () => {
  const gone = accessAnswering({ code: 1, stderr: "No such file" });
  assert.equal(await gone.access.statFile("/p"), undefined);
  await assert.rejects(gone.access.readFrom("/p", 0, 10), /No such file/u);
});

test("a read larger than exec can carry is refused before anything runs", async () => {
  const { access, ran } = accessAnswering();

  await assert.rejects(access.readFrom("/p", 0, READ_LIMIT_BYTES + 1), RangeError);
  assert.equal(ran.length, 0);
});

test("a process table without a boot time is an error, and with one gives the parents", async () => {
  await assert.rejects(accessAnswering({ stdout: " 1 0\n" }).access.processTable(), HostError);
  const table = await accessAnswering({ stdout: "boot 1700000000000\n  1 0\n  5 1\n" }).access.processTable();
  assert.equal(table.bootMs, 1_700_000_000_000);
  assert.equal(table.attached.size, 0);
  const viewing = await accessAnswering({ stdout: "boot 1700000000000\r\n5 1\r\nattach 5 3b930860\r\n" }).access.processTable();
  assert.deepEqual([[...viewing.parents], [...viewing.attached]], [[[5, 1]], [[5, "3b930860"]]]);
  assert.deepEqual([...table.parents], [
    [1, 0],
    [5, 1],
  ]);
});

test("a reply of herdr-core with an error is a host error naming the method", async () => {
  const { access } = accessAnswering({ stdout: '{"id":1,"error":{"message":"nope"}}\n' });

  await assert.rejects(access.hcCall([{ method: "a", params: {} }, { method: "terminal.read", params: {} }]), HostError);
});
