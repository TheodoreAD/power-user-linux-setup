// How a Claude Code session is started again after a reboot: the command line of a recreated pane, the
// line typed into a pane that survived, and which saved panes are due either. What the machine
// has (the platform, the user's shell, which transcripts exist) comes in as parameters.

import { getOr, isRecord } from "../shared/json.js";
import { descendsFrom } from "../shared/process-tree.js";
import { baseName } from "../shared/text.js";

/** A terminal reporting one of these is doing something; typing into it would answer or interrupt. */
const BUSY_STATES = new Set(["working", "blocked"]);

/**
 * @typedef {object} MachineEnv what the machine is, as far as a resume command depends on it
 * @property {string} platform "win32" or "windows" for Windows; anything else is Unix
 * @property {string | null} shell the user's login shell (`$SHELL`), if it has one
 */

/**
 * @param {string} platform
 * @returns {boolean}
 */
export function isWindows(platform) {
  return platform === "win32" || platform === "windows";
}

/** What an earlier restore put at the end of a pane's -Command script, once or, before 2026-12-22, once per restore. */
const EARLIER_RESUMES = /(?:(?:^|;)\s*claude --resume [\w-]+\s*)+$/u;

/**
 * The pane's own shell, running `claude --resume` and staying a shell after claude exits. A pane that was
 * itself restored has the last restore's command in its saved argv, which this one takes the place of.
 * @param {readonly string[]} saved the pane's saved argv
 * @param {string} session
 * @param {MachineEnv} env
 * @returns {string[]}
 */
export function resumeArgv(saved, session, env) {
  const resume = `claude --resume ${session}`;
  const [penultimate, last] = saved.slice(-2);
  if (saved.length >= 2 && penultimate?.toLowerCase() === "-command") {
    // PowerShell: keep Herdr's own -Command script (its prompt hook reports the folder).
    const own = (last ?? "").replace(EARLIER_RESUMES, "");
    return [...saved.slice(0, -1), own === "" ? resume : `${own}; ${resume}`];
  }
  if (isWindows(env.platform)) return ["pwsh", "-NoExit", "-Command", resume];
  const shell = saved[0] || env.shell || "/bin/sh";
  return [shell, "-c", `${resume}; exec "${shell}"`];
}

/**
 * @param {string} path
 * @param {boolean} powershell
 * @returns {string} the path as one quoted word of that shell
 */
function quote(path, powershell) {
  return powershell ? `'${path.replaceAll("'", "''")}'` : `'${path.replaceAll("'", "'\\''")}'`;
}

/**
 * What to type into a live shell to resume a session in its folder.
 * @param {readonly string[]} argv the shell's argv, which says whether it is PowerShell
 * @param {string | null | undefined} cwd
 * @param {string} session
 * @param {MachineEnv} env
 * @returns {string}
 */
export function resumeLine(argv, cwd, session, env) {
  const exe = argv.length > 0 ? baseName(argv[0] ?? "").toLowerCase() : "";
  const powershell = exe.startsWith("pwsh") || exe.startsWith("powershell") || (exe === "" && isWindows(env.platform));
  const resume = `claude --resume ${session}`;
  if (!cwd) return resume;
  if (powershell) return `Set-Location -LiteralPath ${quote(cwd, true)}; ${resume}`;
  return `cd ${quote(cwd, false)} && ${resume}`;
}

/**
 * @typedef {object} SavedPane a pane as a snapshot holds it
 * @property {string} [direction]
 * @property {string | null} [terminal]
 * @property {string[] | null} [argv]
 * @property {string | null} [cwd]
 * @property {{ session: string, cwd?: string | null } | null} [claude]
 */

/**
 * @typedef {object} LiveTerminal
 * @property {string} address
 * @property {string} [state]
 * @property {number | string | null} [pid]
 * @property {string[] | null} [argv]
 * @property {{ state?: string | null } | null} [status]
 */

/**
 * For a space that survived the reboot: (terminal, text to type, description) per pane whose saved
 * Claude session can be resumed where it was.
 *
 * Terminal addresses survive a reboot (herdr-core recovers a kept terminal as a shell with the same
 * address), so a saved pane is matched to its live terminal by address. Typing into the surviving
 * pane keeps the splits at their sizes, which recreating the space could not. A pane is skipped when
 * its terminal is gone, it reports a busy status, any Claude process runs under it, the session is
 * running anywhere, or the session has no transcript.
 * @param {{ tabs?: readonly { panes?: readonly SavedPane[] }[] }} space
 * @param {readonly LiveTerminal[]} terminals
 * @param {readonly { pid: number | string, sessionId: string }[]} claude the running sessions
 * @param {ReadonlyMap<number, number>} parents
 * @param {(session: string) => boolean} hasTranscript
 * @param {MachineEnv} env
 * @returns {[string, string, string][]}
 */
export function resumesInPlace(space, terminals, claude, parents, hasTranscript, env) {
  const live = new Map(terminals.filter((t) => t.state === "live").map((t) => [t.address, t]));
  const running = new Set(claude.map((s) => s.sessionId));
  /** @type {[string, string, string][]} */
  const out = [];
  for (const tab of space.tabs ?? []) {
    for (const pane of tab.panes ?? []) {
      const session = pane.claude;
      const t = live.get(pane.terminal ?? "");
      if (!session || t === undefined) continue;
      const sid = session.session;
      if (running.has(sid) || !hasTranscript(sid)) continue;
      if (BUSY_STATES.has(t.status?.state ?? "")) continue;
      const pid = Number(t.pid ?? 0);
      if (pid && claude.some((s) => descendsFrom(Number(s.pid), pid, parents))) continue;
      const line = resumeLine(t.argv ?? [], session.cwd || pane.cwd, sid, env);
      out.push([t.address, line, `claude --resume ${sid}`]);
    }
  }
  return out;
}

/**
 * Folder, argv (null: Herdr's default shell) and a description for recreating one pane.
 * @param {SavedPane} pane
 * @param {ReadonlySet<string>} running the session ids that are running
 * @param {(session: string) => boolean} hasTranscript
 * @param {MachineEnv} env
 * @returns {[string | null, string[] | null, string]}
 */
export function paneLaunch(pane, running, hasTranscript, env) {
  const session = pane.claude;
  if (session && !running.has(session.session) && hasTranscript(session.session)) {
    const argv = resumeArgv(pane.argv ?? [], session.session, env);
    return [session.cwd || pane.cwd || null, argv, `claude --resume ${session.session}`];
  }
  if (session) {
    const why = running.has(session.session) ? "still running" : "no transcript";
    return [pane.cwd ?? null, null, `shell (Claude session ${session.session} ${why})`];
  }
  return [pane.cwd ?? null, null, "shell"];
}

/**
 * How many things restore would do: lost spaces to recreate plus sessions to resume in place.
 * @param {{ spaces: readonly { id?: unknown, tabs?: readonly { panes?: readonly SavedPane[] }[] }[] }} snap
 * @param {{ value?: { spaces?: unknown } | null }} doc herdr-core's layout document now
 * @param {readonly LiveTerminal[]} terminals
 * @param {readonly { pid: number | string, sessionId: string }[]} claude
 * @param {ReadonlyMap<number, number>} parents
 * @param {(session: string) => boolean} hasTranscript
 * @param {MachineEnv} env
 * @returns {number}
 */
export function pendingWork(snap, doc, terminals, claude, parents, hasTranscript, env) {
  const existing = spaceIds(doc);
  let count = 0;
  for (const space of snap.spaces) {
    if (existing.has(String(space.id))) {
      count += resumesInPlace(space, terminals, claude, parents, hasTranscript, env).length;
    } else if ((space.tabs ?? []).some((tab) => (tab.panes ?? []).some((pane) => hasOwnTerminal(pane)))) {
      count += 1;
    }
  }
  return count;
}

/**
 * @param {{ value?: { spaces?: unknown } | null }} doc
 * @returns {Set<string>} the ids of the spaces the layout has now
 */
export function spaceIds(doc) {
  const spaces = doc.value?.spaces;
  return new Set((Array.isArray(spaces) ? spaces : []).filter(isRecord).map((space) => String(getOr(space, "id", ""))));
}

/**
 * @param {Record<string, unknown>} pane
 * @returns {boolean} whether the pane held a terminal (as against a mod)
 */
export function hasOwnTerminal(pane) {
  return Object.hasOwn(pane, "terminal");
}
