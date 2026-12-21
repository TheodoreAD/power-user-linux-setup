// The parsed session as the panel draws it: the turns newest first, each with its calls, the files it
// changed, its tokens with its subagents', and a stamp that changes whenever the answer would.

import { pyRound, pyStr } from "./python.js";
import { bestTitle } from "./records.js";
import { CACHE_VERSION } from "./turns.js";
import { addTokens, counts, noTokens } from "./usage.js";

/** @import { Agent, Call, Json, SessionState, Tokens } from "./types.js" */

const AGENT_CALLS = 200; // the newest of one subagent's calls that the timeline is given

/**
 * A path as the parts a path library would compare: whether it starts at a root, and each part. A
 * path that names a drive or uses a backslash is read as Windows reads it, where case does not count
 * and both slashes separate; any other as POSIX does.
 * @param {string} path
 * @returns {{ anchor: string, parts: string[], windows: boolean }}
 */
function pathParts(path) {
  const windows = /^[A-Za-z]:|\\/u.test(path);
  if (windows) {
    const drive = /^[A-Za-z]:/u.exec(path)?.[0] ?? "";
    const rest = path.slice(drive.length);
    const rooted = /^[\\/]/u.test(rest);
    return {
      anchor: `${drive.toLowerCase()}${rooted ? "\\" : ""}`,
      parts: rest.split(/[\\/]+/u).filter((part) => part !== "" && part !== "."),
      windows,
    };
  }
  const anchor = path.startsWith("//") && !path.startsWith("///") ? "//" : path.startsWith("/") ? "/" : "";
  return { anchor, parts: path.split("/").filter((part) => part !== "" && part !== "."), windows };
}

/**
 * Python's `Path(path).relative_to(base).as_posix()`.
 * @param {string} path
 * @param {string} base
 * @returns {string | null} null where `path` is not inside `base`
 */
function relativeTo(path, base) {
  const whole = pathParts(path);
  const prefix = pathParts(base);
  const fold = (/** @type {string} */ part) => (prefix.windows ? part.toLowerCase() : part);
  if (whole.anchor !== prefix.anchor || prefix.parts.length > whole.parts.length) return null;
  if (!prefix.parts.every((part, i) => fold(part) === fold(whole.parts[i] ?? ""))) return null;
  const rest = whole.parts.slice(prefix.parts.length);
  return rest.length === 0 ? "." : rest.join("/");
}

/**
 * The path relative to the session's folder when it is inside it, else to the home folder as `~/…`,
 * with forward slashes.
 * @param {string} path
 * @param {unknown} folder
 * @param {string} home
 * @returns {string}
 */
export function shorten(path, folder, home) {
  for (const [base, prefix] of /** @type {[string, string][]} */ ([
    [pyStr(folder), ""],
    [home, "~/"],
  ])) {
    const inside = relativeTo(path, base);
    if (inside !== null) return prefix + inside;
  }
  return path.replaceAll("\\", "/");
}

/**
 * The turn a subagent belongs to: the one whose call started it, else (a subagent's own subagent) the
 * one under way when it began.
 * @param {SessionState} state
 * @param {Agent} agent
 * @returns {number | null}
 */
function turnOf(state, agent) {
  const found =
    agent.call !== null && Object.hasOwn(state.agent_calls, agent.call) ? state.agent_calls[agent.call] : undefined;
  if (found !== undefined) return found;
  const began = agent.start;
  if (began === null) return null;
  let before = -1;
  state.turns.forEach((turn, i) => {
    if (turn.start !== null && turn.start <= began) before = i;
  });
  return before >= 0 ? before : null;
}

/**
 * For each turn its tokens with its subagents' and the subagents' alone; and the session's.
 * @param {SessionState} state
 * @returns {[[Tokens, Tokens][], Tokens]}
 */
export function tokenCounts(state) {
  const fromAgents = state.turns.map((turn) => addTokens(noTokens(), turn.agent_tokens));
  const unplaced = noTokens();
  for (const agent of Object.values(state.agents)) {
    const where = turnOf(state, agent);
    addTokens((where === null ? unplaced : fromAgents[where]) ?? unplaced, agent.tokens);
  }
  /** @type {[Tokens, Tokens][]} */
  const each = state.turns.map((turn, i) => {
    const agents = fromAgents[i] ?? noTokens();
    return [addTokens({ ...turn.tokens }, agents), agents];
  });
  for (const [all] of each) addTokens(unplaced, all);
  return [each, unplaced];
}

/**
 * Each file the calls changed, once, with its lines summed and the calls that changed it.
 * @param {Call[]} calls
 * @param {unknown} folder
 * @param {string} home
 * @returns {{ path: string, added: number, removed: number, calls: string[] }[]}
 */
export function changedFiles(calls, folder, home) {
  /** @type {Map<string, { added: number, removed: number, calls: string[] }>} */
  const files = new Map();
  for (const call of calls) {
    if (call.kind !== "edit" || call.failed || call.added === undefined) continue;
    let entry = files.get(call.label);
    if (entry === undefined) {
      entry = { added: 0, removed: 0, calls: [] };
      files.set(call.label, entry);
    }
    entry.added += call.added;
    entry.removed += call.removed ?? 0;
    entry.calls.push(call.id);
  }
  return [...files].map(([path, entry]) => ({ path: shorten(path, folder, home), ...entry }));
}

/**
 * A call as the view shows it: its paths shortened, and without the line counts it keeps for itself.
 * @param {Call} call
 * @param {unknown} folder
 * @param {string} home
 * @returns {Call}
 */
export function shownCall(call, folder, home) {
  let label = call.kind === "edit" || call.kind === "read" ? shorten(call.label, folder, home) : call.label;
  const at = label.indexOf("  in ");
  if (call.kind === "search" && at >= 0) {
    label = `${label.slice(0, at)}  in ${shorten(label.slice(at + 5), folder, home)}`;
  }
  const { added: _added, removed: _removed, ...rest } = call;
  return { ...rest, label };
}

/**
 * @param {string} model
 * @returns {string} the model's name without `claude-` before it and a date after
 */
export function modelName(model) {
  return model.replace(/^claude-|-\d{8}$/gu, "");
}

/**
 * A subagent's call with what that subagent did: its own calls, how long, with which model.
 * @param {Call} call
 * @param {Map<string, Agent>} agents
 * @param {unknown} folder
 * @param {string} home
 * @returns {Json}
 */
function withAgent(call, agents, folder, home) {
  /** @type {Json} */
  const shown = { ...shownCall(call, folder, home) };
  const agent = agents.get(call.id);
  if (agent === undefined) return shown;
  const { start, end, calls } = agent;
  shown.done = call.done && !agent.running;
  shown.agent = {
    type: agent.type,
    model: modelName(agent.model),
    seconds: start !== null && end !== null ? pyRound(end - start, 1) : null,
    tokens: counts(agent.tokens),
    calls: calls.slice(-AGENT_CALLS).map((one) => shownCall(one, folder, home)),
    earlier: Math.max(0, calls.length - AGENT_CALLS),
  };
  return shown;
}

/**
 * The turns newest first.
 * @param {SessionState} state
 * @param {number} limit how many of the newest, 0 for all
 * @param {string} home
 * @returns {Json}
 */
export function present(state, limit, home) {
  const [tokens, total] = tokenCounts(state);
  /** @type {Map<string, Agent>} */
  const agents = new Map();
  for (const agent of Object.values(state.agents)) if (agent.call) agents.set(agent.call, agent);
  const shown = state.turns.map((turn, i) => /** @type {const} */ ([turn, tokens[i] ?? [noTokens(), noTokens()]]));
  const chosen = limit ? shown.slice(-limit) : shown;
  const turns = [...chosen].reverse().map(([turn, [used, byAgents]]) => ({
    id: turn.id,
    start: turn.start,
    seconds: turn.start !== null && turn.end !== null ? pyRound(turn.end - turn.start, 1) : null,
    prompt: turn.prompt,
    full: turn.full,
    calls: turn.calls.map((call) => withAgent(call, agents, state.cwd, home)),
    files: changedFiles(turn.calls, state.cwd, home),
    reply: turn.reply,
    earlier: [...turn.earlier].reverse(),
    tokens: counts(used),
    agent_tokens: counts(byAgents),
    usd: pyRound(used.usd, 4),
  }));
  const calls = state.turns.flatMap((turn) => turn.calls);
  return {
    cwd: state.cwd,
    title: bestTitle(state.titles),
    prompts: state.turns.length,
    tokens: counts(total),
    usd: pyRound(total.usd, 4),
    totals: {
      commands: calls.filter((call) => call.kind === "shell").length,
      subagents: calls.filter((call) => call.kind === "agent").length,
      files: new Set(calls.filter((call) => call.kind === "edit" && !call.failed).map((call) => call.label)).size,
      calls: calls.length,
    },
    turns,
  };
}

/**
 * Changes whenever `present` would answer differently.
 * @param {SessionState} state
 * @param {string} session
 * @param {number} limit
 * @returns {string}
 */
export function stampOf(state, session, limit) {
  const agents = Object.values(state.agents);
  const offsets = agents.reduce((sum, agent) => sum + agent.offset, 0);
  const running = agents.filter((agent) => agent.running).length;
  return `${CACHE_VERSION}:${session}:${limit}:${state.offset}:${offsets}:${running}`;
}
