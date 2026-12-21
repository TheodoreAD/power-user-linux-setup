// The commands of the herdr-sessions mod (flows/), under the names the golden files call them by. Each
// takes a scenario from the golden file, builds a fake host that holds exactly that world, runs the
// real flow against it and returns what the Python printed and did: the lines, the herdr-app calls,
// the files. The fakes answer only what the scenario scripted, and throw on anything else.

import { parseIsoInstant } from "../../../config/herdr-app/mods/herdr-sessions/shared/iso-time.js";
import { HostError } from "../../../config/herdr-app/mods/herdr-sessions/shared/errors.js";
import { question } from "../../../config/herdr-app/mods/herdr-sessions/core/namer.js";
import { nameTabs } from "../../../config/herdr-app/mods/herdr-sessions/flows/name-tabs.js";
import { pendingRestore } from "../../../config/herdr-app/mods/herdr-sessions/flows/pending.js";
import { restoreSessions } from "../../../config/herdr-app/mods/herdr-sessions/flows/restore.js";
import { newestBefore, writeSnapshot } from "../../../config/herdr-app/mods/herdr-sessions/flows/snapshots.js";
import { readClaudeSession } from "../../../config/herdr-app/mods/herdr-sessions/flows/transcript-reader.js";
import { createFakeHost, createMemoryFiles, sliceBytes } from "./support/fake-host.js";

/** @import { FunctionTable } from "../golden-runner.js" */
/** @import { Host } from "../../../config/herdr-app/mods/herdr-sessions/flows/host-type.js" */
/** @import { Candidate, Kept, NamingSession } from "../../../config/herdr-app/mods/herdr-sessions/core/namer.js" */

const STATE = "/state";
const SNAPSHOTS = `${STATE}/snapshots`;
const SETTINGS = { stateDir: STATE };

/**
 * @typedef {object} World the machine a scenario describes
 * @property {string} platform
 * @property {number} bootMs
 * @property {[number, number][]} parents
 * @property {Record<string, unknown>[]} claude
 * @property {string[]} transcripts
 * @property {string[]} existing the ids of the spaces the layout has now
 * @property {Record<string, unknown>[]} terminals
 * @property {number[]} [fail] which of the herdr-app calls and keystrokes fail, by position
 */

/**
 * The part of a host that answers about the layout, the process table, Claude Code's files and
 * what is run.
 * @param {World} world
 * @param {ReturnType<typeof createMemoryFiles>} fs
 * @param {unknown[][]} calls
 * @returns {Partial<Host>}
 */
function worldHost(world, fs, calls) {
  let made = 0;
  let attempts = 0;
  /** @type {string[]} */
  const newTerminals = [];
  const attempt = () => {
    attempts += 1;
    if (world.fail?.includes(attempts - 1)) throw new HostError("it did not start");
  };
  world.claude.forEach((record, i) => {
    fs.files.set(`/home/test/.claude/sessions/${i}.json`, JSON.stringify(record));
  });
  for (const id of world.transcripts) fs.files.set(`/home/test/.claude/projects/p/${id}.jsonl`, "");
  return {
    platform: world.platform,
    processTable: async () => ({ parents: new Map(world.parents), bootMs: world.bootMs }),
    hcCall: async (requests) => {
      const methods = requests.map((request) => request.method).join(",");
      if (methods === "doc.get,terminal.list") {
        return [{ version: 7, value: { spaces: world.existing.map((id) => ({ id })) } }, { terminals: world.terminals }];
      }
      if (methods !== "doc.get") throw new Error(`unscripted hc call ${methods}`);
      const blocks = newTerminals.map((terminal) => ({ type: "block", id: `pane-${terminal}`, content: { terminal } }));
      return [{ value: { spaces: [{ id: "spx", tabs: [{ id: "tbx", root: { type: "row", children: blocks } }] }] } }];
    },
    appDo: async (command, params) => {
      calls.push(["appDo", command, params]);
      attempt();
      made += 1;
      newTerminals.push(`n${made}`);
      return command === "space.new" ? { terminal: `n${made}`, space: `spn${made}` } : { terminal: `n${made}` };
    },
    hcSend: async (terminal, text) => {
      calls.push(["hcSend", terminal, text]);
      attempt();
    },
    sleep: async () => {},
    readText: fs.readText,
    writeText: fs.writeText,
    listDir: fs.listDir,
    exists: fs.exists,
    makeDir: async () => {},
  };
}

/**
 * @typedef {World & { snapshotName: string, snap: unknown, dryRun: boolean }} RestoreScenario
 */

/**
 * @typedef {World & {
 *   snapshots: Record<string, unknown>,
 *   marker: string | null,
 *   once: boolean,
 * }} PendingScenario
 */

/**
 * @typedef {object} NameScenario
 * @property {Candidate[]} tabs
 * @property {Record<string, Kept>} state
 * @property {boolean} force
 * @property {boolean} dryRun
 * @property {number} nowMs
 * @property {Record<string, { lines: string[], mtimeMs: number }>} transcripts
 * @property {Record<string, string>} screens
 * @property {Record<string, string | undefined>} answers
 * @property {string | null} namerCommand
 */

/** @type {FunctionTable} */
export const flowFunctions = {
  restoreFlow: async (/** @type {RestoreScenario} */ s) => {
    const fs = createMemoryFiles({ [`${SNAPSHOTS}/${s.snapshotName}`]: JSON.stringify(s.snap) });
    /** @type {unknown[][]} */
    const calls = [];
    const { host } = createFakeHost(worldHost(s, fs, calls));
    const stdout = await restoreSessions(host, SETTINGS, { dryRun: s.dryRun });
    return { stdout, calls };
  },

  pendingFlow: async (/** @type {PendingScenario} */ s) => {
    const files = Object.fromEntries(
      Object.entries(s.snapshots).map(([name, snap]) => [`${SNAPSHOTS}/${name}`, JSON.stringify(snap)]),
    );
    if (s.marker !== null) files[`${STATE}/offered-boot`] = s.marker;
    const fs = createMemoryFiles(files);
    const { host } = createFakeHost(worldHost(s, fs, []));
    const printed = await pendingRestore(host, SETTINGS, { once: s.once });
    return { printed, markerWritten: (fs.files.get(`${STATE}/offered-boot`) ?? null) !== s.marker };
  },

  writeSnapshotFlow: async (
    /** @type {{ existing: Record<string, unknown>, snap: Parameters<typeof writeSnapshot>[2], keep: number }} */ s,
  ) => {
    const before = Object.fromEntries(
      Object.entries(s.existing).map(([name, content]) => [
        `${SNAPSHOTS}/${name}`,
        typeof content === "string" ? content : JSON.stringify(content),
      ]),
    );
    const fs = createMemoryFiles(before);
    // The moment the Python's stand-in clock gave: 2026-12-21T04:05:06+02:00.
    const instant = parseIsoInstant("2026-12-21T04:05:06+02:00");
    const { host } = createFakeHost({
      now: () => instant,
      utcOffsetMinutes: () => 120,
      readText: fs.readText,
      writeText: fs.writeText,
      listDir: fs.listDir,
      exists: async () => true,
      makeDir: async () => {},
      removeFiles: fs.removeFiles,
    });
    const target = await writeSnapshot(host, SNAPSHOTS, s.snap, { keep: s.keep });
    const files = Object.fromEntries(
      [...fs.files]
        .sort(([a], [b]) => (a < b ? -1 : 1))
        .map(([path, text]) => [path.slice(SNAPSHOTS.length + 1), before[path] === text ? "<untouched>" : text]),
    );
    return { written: target === undefined ? null : target.slice(SNAPSHOTS.length + 1), files };
  },

  claudeSessionFromFile: async (
    /** @type {string[]} */ records,
    /** @type {{ tailBytes: number, enoughTurns: number }} */ options,
  ) => {
    const text = `${records.join("\n")}\n`;
    const { host } = createFakeHost({
      statFile: async () => ({ mtimeMs: 0, size: new TextEncoder().encode(text).length }),
      readFrom: async (_path, offset, count) => sliceBytes(text, offset, count),
    });
    return readClaudeSession(host, "/p/s.jsonl", options);
  },

  nameTabsFlow: async (/** @type {NameScenario} */ s) => {
    /** @type {unknown[][]} */
    const renames = [];
    /** @type {string[][]} */
    const asked = [];
    const { host } = createFakeHost({
      statFile: async (path) => {
        const found = s.transcripts[path.replace(/^\/p\/|\.jsonl$/gu, "")];
        return found === undefined ? undefined : { mtimeMs: found.mtimeMs, size: 0 };
      },
    });
    const deps = {
      findTranscript: async (/** @type {string} */ session) => (session in s.transcripts ? `/p/${session}.jsonl` : undefined),
      statFile: (/** @type {string} */ path) => host.statFile(path),
      readSession: async (/** @type {string} */ _path, /** @type {string} */ session) => {
        const found = s.transcripts[session];
        const text = `${(found?.lines ?? []).join("\n")}\n`;
        const reading = createFakeHost({
          statFile: async () => ({ mtimeMs: 0, size: new TextEncoder().encode(text).length }),
          readFrom: async (_p, offset, count) => sliceBytes(text, offset, count),
        });
        return readClaudeSession(reading.host, "/p/s.jsonl");
      },
      screenText: async (/** @type {string} */ terminal) => s.screens[terminal] ?? "",
      ask: async (/** @type {string} */ current, /** @type {NamingSession} */ session) => {
        asked.push([current, question(current, session)]);
        return s.answers[current] ?? s.answers["*"];
      },
      renameTab: async (/** @type {string | null} */ tab, /** @type {string} */ name) => {
        renames.push(["appDo", "tab.rename", { id: tab, name }]);
      },
      saveState: async () => {},
      hasNamerCommand: s.namerCommand !== null,
    };
    const { said, state } = await nameTabs(deps, s.tabs, s.state, { force: s.force, dryRun: s.dryRun, now: s.nowMs });
    return {
      // The one deliberate difference from the Python: the setting that names a model is a file's key now.
      said: said.map((line) =>
        line.replace("set namer_command in herdr-sessions.json to name it", "set HERDR_NAMER_COMMAND to name it"),
      ),
      renames,
      asked,
      state,
    };
  },

  pickSnapshot: async (/** @type {[string, number][]} */ entries, /** @type {number} */ bootMs) => {
    const taken = new Map(entries);
    return newestBefore(
      entries.map(([name]) => name),
      async (name) => taken.get(name) ?? 0,
      bootMs,
    );
  },
};
