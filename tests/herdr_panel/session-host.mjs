// The session panel's Host (flows/host-type.js) for the headless harness, in the place of the mod's own
// host.js, which imports Herdr: tasks/herdr_preview.py copies this over `mods/session-panel/host.js`.
// Everything else of the mod runs as shipped, over the real files of the scenario's transcript, read with
// node's `fs` instead of through programs, which keeps a scenario fast on every OS.
//
// What is made up: the process table has one process, pid 1, the stand-in terminal's shell, and Claude
// Code's record of the session running under it, so the panel finds the scenario's transcript the way it
// finds a real one. The home folder is the one the transcript is under. Programs: git runs for real, a
// Python answers an empty plan listing, and anything else cannot start.
import { execFileSync } from "node:child_process";
import { closeSync, existsSync, mkdirSync, openSync, readdirSync, readFileSync, readSync, statSync, writeFileSync } from "node:fs";
import { basename } from "node:path";
import { HostError } from "./shared/errors.js";

const slash = (path) => path.replaceAll("\\", "/");
const PYTHONS = new Set(["python", "python3", "py"]);

/** @returns {import("./flows/host-type.js").Host} */
export function createHost() {
  const scenario = globalThis.scenario;
  const transcript = slash(scenario.transcript);
  const at = transcript.indexOf("/.claude/");
  const home = at >= 0 ? transcript.slice(0, at) : slash(scenario.home);
  const sessions = `${home}/.claude/sessions`;
  const record = JSON.stringify({ pid: 1, sessionId: basename(transcript, ".jsonl"), updatedAt: 1 });
  const cache = `${slash(scenario.root)}/data/session-panel`;

  const files = (dir, keep) => {
    try {
      return readdirSync(dir, { withFileTypes: true, recursive: true })
        .filter((entry) => entry.isFile() && keep(entry.name))
        .map((entry) => {
          const path = `${slash(entry.parentPath ?? entry.path)}/${entry.name}`;
          const { mtimeMs, size } = statSync(path);
          return { mtimeMs, size, name: path.slice(slash(dir).replace(/\/$/u, "").length + 1) };
        });
    } catch {
      return [];
    }
  };

  return {
    platform: process.platform,
    home,
    now: () => Date.now(),
    utcOffsetMinutes: (instant) => -new Date(instant).getTimezoneOffset(),
    pause: async () => {},
    run: async (command, args, options = {}) => {
      if (PYTHONS.has(command)) return { code: 0, stdout: "[]", stderr: "" };
      if (command !== "git") throw new HostError(`${command}: cannot start in the harness`);
      try {
        const stdout = execFileSync(command, args, { cwd: options.cwd, encoding: "utf8", timeout: 20_000, stdio: ["ignore", "pipe", "pipe"] });
        return { code: 0, stdout, stderr: "" };
      } catch (error) {
        if (error.status === undefined) throw new HostError(`git: ${error.message}`);
        return { code: error.status, stdout: String(error.stdout ?? ""), stderr: String(error.stderr ?? "") };
      }
    },
    readText: async (path) => {
      if (slash(path) === `${sessions}/1.json`) return record;
      try {
        return readFileSync(path, "utf8");
      } catch {
        return null;
      }
    },
    listDir: async (path) => {
      if (slash(path) === sessions) return ["1.json"];
      try {
        return readdirSync(path);
      } catch {
        return [];
      }
    },
    exists: async (path) => existsSync(path),
    readCache: async (name) => (existsSync(`${cache}/${name}`) ? readFileSync(`${cache}/${name}`, "utf8") : null),
    writeCache: async (name, text) => {
      mkdirSync(cache, { recursive: true });
      writeFileSync(`${cache}/${name}`, text);
    },
    statFile: async (path) => {
      try {
        const { mtimeMs, size } = statSync(path);
        return { mtimeMs, size };
      } catch {
        return undefined;
      }
    },
    readFrom: async (path, offset, count) => {
      const handle = openSync(path, "r");
      try {
        const buffer = Buffer.alloc(count);
        const got = readSync(handle, buffer, 0, count, offset);
        return buffer.subarray(0, got).toString("utf8");
      } finally {
        closeSync(handle);
      }
    },
    // What `hc file read` answers (shared/hc-file.js), for the small files of a scenario: all the lines from
    // `fromLine` in one answer, a last line with no break given without one.
    readLines: async (path, fromLine) => {
      let text;
      try {
        text = readFileSync(path, "utf8");
      } catch {
        return { kind: "missing" };
      }
      const lines = text === "" ? [] : text.split("\n");
      if (lines.at(-1) === "") lines.pop();
      const total = lines.length;
      if (fromLine > total && !(total === 0 && fromLine === 1)) return { kind: "past-end", total };
      const given = lines.slice(fromLine - 1);
      return { kind: "lines", first: fromLine, last: total, total, text: given.join("\n") + (text.endsWith("\n") && given.length > 0 ? "\n" : "") };
    },
    listJsonl: async (dir, extension = "jsonl") => {
      try {
        return readdirSync(dir, { withFileTypes: true })
          .filter((entry) => entry.isFile() && entry.name.endsWith(`.${extension}`))
          .map((entry) => ({ ...statSync(`${dir}/${entry.name}`), name: entry.name }))
          .map(({ mtimeMs, size, name }) => ({ mtimeMs, size, name }))
          .sort((a, b) => b.mtimeMs - a.mtimeMs);
      } catch {
        return [];
      }
    },
    listTree: async (dir) => files(dir, (name) => name.endsWith(".jsonl")),
    processTable: async () => ({ parents: new Map([[1, 0]]), bootMs: 0 }),
  };
}
