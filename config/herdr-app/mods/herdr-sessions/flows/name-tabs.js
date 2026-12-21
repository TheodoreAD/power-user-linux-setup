// Name: rename Herdr tabs after what their agent session has been doing lately. A session is looked at
// again once two turns that counted have passed, or one and twenty minutes, so a name only changes when
// the session has moved. Only a name nobody typed is replaced: an unnamed tab, one still showing the
// terminal's title or the agent's name, or the one set here before.

import { CLAUDE, candidates, due, PER_RUN, parseNameState, replaceable, screenDue } from "../core/namer.js";
import { TranscriptGone } from "../shared/append-reader.js";
import { findTranscript, runningClaudeSessions } from "../shared/claude-files.js";
import { HostError } from "../shared/errors.js";
import { readLayoutAndTerminals, readScreen } from "./herdr-core.js";
import { askModel } from "./model.js";
import { stateFolder } from "./snapshots.js";
import { newReadState, readClaudeSession } from "./transcript-reader.js";

/** @import { Host } from "./host-type.js" */
/** @import { Settings } from "../core/settings.js" */
/** @import { Candidate, Kept, NamingSession } from "../core/namer.js" */
/** @import { ReadState } from "./transcript-reader.js" */

const STATE_FILE = "names.json";

/**
 * What naming needs from the outside, as functions, so a test hands in fakes.
 * @typedef {object} NamingDeps
 * @property {(session: string) => Promise<string | undefined>} findTranscript
 * @property {(path: string, session: string) => Promise<(NamingSession & { renamed: boolean, lines: number }) | undefined>} readSession
 *   what the transcript holds, and how many lines it has (what says it has not changed); undefined when it is gone
 * @property {(terminal: string) => Promise<string>} screenText
 * @property {(current: string, session: NamingSession) => Promise<string | undefined>} ask
 * @property {(tab: string | null, name: string) => Promise<void>} renameTab
 * @property {(state: Record<string, Kept>) => Promise<void>} saveState
 * @property {boolean} hasNamerCommand whether a model was chosen for agents other than Claude Code
 */

/**
 * A tab's session, what to remember it by, and why it is left as it is (undefined: name it).
 * @param {NamingDeps} deps
 * @param {Candidate} tab
 * @param {Kept | undefined} kept
 * @param {number} now epoch milliseconds
 * @param {boolean} force
 * @returns {Promise<{ session?: NamingSession, mark: Kept, reason?: string }>}
 */
async function look(deps, tab, kept, now, force) {
  if (tab.app !== CLAUDE) {
    if (!deps.hasNamerCommand)
      return { mark: {}, reason: `${tab.app}: set namer_command in herdr-sessions.json to name it` };
    if (!(force || screenDue(tab.turn, kept, now))) return { mark: {}, reason: "nothing new enough" };
    return { session: { turns: [], screen: await deps.screenText(tab.terminal) }, mark: { turn: tab.turn } };
  }
  const transcript = await deps.findTranscript(tab.session);
  if (transcript === undefined) return { mark: {}, reason: "no transcript" };
  // Reading is the check: a transcript that has not grown costs one call and answers with its line count.
  const session = await deps.readSession(transcript, tab.session);
  if (session === undefined) return { mark: {}, reason: "no transcript" };
  if (kept && kept.lines === session.lines && !force) return { mark: {}, reason: "unchanged" };
  if (session.renamed) return { mark: {}, reason: "renamed with /rename" };
  const last = session.turns.at(-1);
  if (!last) return { mark: {}, reason: "no requests yet" };
  if (!(force || due(session, kept, now))) return { mark: {}, reason: "nothing new enough" };
  return { session, mark: { seen: last.at, lines: session.lines } };
}

/**
 * Names the tabs that are due, and says what happened to each.
 * @param {NamingDeps} deps
 * @param {readonly Candidate[]} tabs
 * @param {Record<string, Kept>} previous what is remembered, not changed
 * @param {{ force: boolean, dryRun: boolean, now: number }} options
 * @returns {Promise<{ said: string[], state: Record<string, Kept> }>}
 * @throws {HostError} when the model fails: the tabs named before it stay named and remembered
 */
export async function nameTabs(deps, tabs, previous, { force, dryRun, now }) {
  /** @type {string[]} */
  const said = [];
  /** @type {Record<string, Kept>} */
  const state = { ...previous };
  let asked = 0;
  for (const tab of tabs) {
    const kept = state[tab.session];
    const shown = tab.name || "(unnamed)";
    if (!replaceable(tab.name, tab.title, kept)) {
      said.push(`${shown}: left, its name was typed`);
      continue;
    }
    const { session, mark, reason } = await look(deps, tab, kept, now, force);
    if (reason !== undefined || session === undefined) {
      said.push(`${shown}: left, ${reason}`);
      continue;
    }
    if (dryRun || (asked >= PER_RUN && !force)) {
      said.push(`${shown}: ${dryRun ? "would be named" : "next run"}`);
      continue;
    }
    asked += 1;
    const name = await deps.ask(tab.name, session);
    if (name && name !== tab.name) {
      await deps.renameTab(tab.tab, name);
      said.push(`${shown} -> ${name}`);
    } else {
      said.push(`${shown}: kept`);
    }
    state[tab.session] = { name: name || tab.name, checked: now, ...mark };
    await deps.saveState(state);
  }
  return { said, state };
}

/**
 * Names what is due, for real: reads the layout, the sessions and their transcripts through the host.
 * @param {Host} host
 * @param {Settings} settings
 * @param {Map<string, ReadState>} reads what is known of each transcript, kept between runs
 * @param {{ force: boolean, dryRun: boolean }} options
 * @returns {Promise<string[]>} one line per tab
 * @throws {HostError} when the model fails
 */
export async function nameSessions(host, settings, reads, { force, dryRun }) {
  const { doc, terminals } = await readLayoutAndTerminals(host);
  const { sessions, parents } = await runningClaudeSessions(host);
  const tabs = candidates(doc, terminals, sessions, parents);
  const path = `${stateFolder(host, settings)}/${STATE_FILE}`;
  let text = await host.readText(path);
  /** @type {NamingDeps} */
  const deps = {
    findTranscript: (session) => findTranscript(host, session),
    readSession: async (file, session) => {
      const state = reads.get(session) ?? newReadState();
      reads.set(session, state);
      try {
        return await readClaudeSession(host, file, { state });
      } catch (error) {
        if (error instanceof TranscriptGone) return undefined;
        throw error;
      }
    },
    screenText: (terminal) => readScreen(host, terminal),
    ask: (current, session) => askModel(host, settings, current, session),
    renameTab: async (tab, name) => {
      if (tab === null) throw new HostError("a tab to rename has no id");
      await host.appDo("tab.rename", { id: tab, name });
    },
    saveState: async (state) => {
      const next = JSON.stringify(state);
      if (!(await host.exists(stateFolder(host, settings)))) await host.makeDir(stateFolder(host, settings));
      await host.writeText(path, next, text);
      text = next;
    },
    hasNamerCommand: settings.namerCommand !== undefined,
  };
  const { said } = await nameTabs(deps, tabs, parseNameState(text), { force, dryRun, now: host.now() });
  return said;
}
