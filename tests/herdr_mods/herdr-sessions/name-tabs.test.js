// Naming tabs, against a fake of everything outside: the transcripts, the model and Herdr. The golden
// file pins this flow to what the Python did; these say in words what must hold.
import assert from "node:assert/strict";
import test from "node:test";
import { HostError } from "../../../config/herdr-app/mods/herdr-sessions/shared/errors.js";
import { CLAUDE, PER_RUN } from "../../../config/herdr-app/mods/herdr-sessions/core/namer.js";
import { nameTabs } from "../../../config/herdr-app/mods/herdr-sessions/flows/name-tabs.js";

/** @import { Candidate, Kept, NamingSession } from "../../../config/herdr-app/mods/herdr-sessions/core/namer.js" */

const NOW = 1_797_818_706_000;
const HOUR = 3_600_000;
const LONG_PROMPT = "please refactor the settings loader so that every key is validated up front";

/**
 * @param {number} at
 * @returns {{ at: number, prompt: string, reply: string, calls: number }}
 */
function turn(at) {
  return { at, prompt: LONG_PROMPT, reply: "done", calls: 1 };
}

/**
 * @param {string} id
 * @param {Partial<Candidate>} [over]
 * @returns {Candidate}
 */
function tab(id, over = {}) {
  return { tab: `tab-${id}`, name: "", title: "", app: CLAUDE, terminal: `term-${id}`, turn: 0, session: `s-${id}`, ...over };
}

/**
 * One world for a test: a transcript per session, what the model answers, and a record of what was
 * done to Herdr.
 * @param {{
 *   turns?: Record<string, { at: number }[]>,
 *   answers?: Record<string, string | undefined | Error>,
 *   renamed?: string[],
 *   lines?: number,
 *   namerCommand?: boolean,
 * }} [scenario]
 */
function setup(scenario = {}) {
  /** @type {string[]} */
  const asked = [];
  /** @type {[string | null, string][]} */
  const renames = [];
  /** @type {Record<string, Kept>[]} */
  const saved = [];
  const sessions = Object.keys(scenario.turns ?? {});
  const deps = {
    findTranscript: async (/** @type {string} */ session) => (sessions.includes(session) ? `/p/${session}.jsonl` : undefined),
    readSession: async (/** @type {string} */ _path, /** @type {string} */ session) =>
      sessions.includes(session)
        ? {
            turns: (scenario.turns?.[session] ?? []).map((t) => turn(t.at)),
            renamed: scenario.renamed?.includes(session) ?? false,
            lines: scenario.lines ?? 10,
          }
        : undefined,
    screenText: async () => "$ npm test\n3 passed",
    ask: async (/** @type {string} */ current, /** @type {NamingSession} */ _session) => {
      asked.push(current);
      const answer = scenario.answers?.[current === "" ? "*" : current] ?? scenario.answers?.["*"];
      if (answer instanceof Error) throw answer;
      return answer;
    },
    renameTab: async (/** @type {string | null} */ id, /** @type {string} */ name) => {
      renames.push([id, name]);
    },
    saveState: async (/** @type {Record<string, Kept>} */ state) => {
      saved.push(structuredClone(state));
    },
    hasNamerCommand: scenario.namerCommand ?? false,
  };
  return { deps, asked, renames, saved };
}

const TWO_TURNS = [{ at: NOW - 2 * HOUR }, { at: NOW - HOUR }];

test("a session with enough to say is named, and what was done is remembered", async () => {
  const { deps, renames, saved } = setup({ turns: { "s-a": TWO_TURNS }, answers: { "*": "Settings loader" } });

  const { said, state } = await nameTabs(deps, [tab("a")], {}, { force: false, dryRun: false, now: NOW });

  assert.deepEqual(renames, [["tab-a", "Settings loader"]]);
  assert.deepEqual(said, ["(unnamed) -> Settings loader"]);
  assert.deepEqual(state["s-a"], { name: "Settings loader", checked: NOW, seen: NOW - HOUR, lines: 10 });
  assert.equal(saved.length, 1);
});

test("a name somebody typed is never replaced, and the model is not even asked", async () => {
  const { deps, asked, renames } = setup({ turns: { "s-a": TWO_TURNS }, answers: { "*": "Something else" } });

  const { said } = await nameTabs(deps, [tab("a", { name: "my own name", title: "Claude Code" })], {}, {
    force: true,
    dryRun: false,
    now: NOW,
  });

  assert.deepEqual(asked, []);
  assert.deepEqual(renames, []);
  assert.deepEqual(said, ["my own name: left, its name was typed"]);
});

test("a name this mod gave, a bare agent name and the terminal's own title may all be replaced", async () => {
  const { deps, renames } = setup({
    turns: { "s-a": TWO_TURNS, "s-b": TWO_TURNS, "s-c": TWO_TURNS },
    answers: { "*": "Fresh" },
  });

  await nameTabs(
    deps,
    [tab("a", { name: "Old one" }), tab("b", { name: "Codex" }), tab("c", { name: "build output", title: "* build output" })],
    { "s-a": { name: "Old one" } },
    { force: true, dryRun: false, now: NOW },
  );

  assert.deepEqual(renames.map(([id]) => id), ["tab-a", "tab-b", "tab-c"]);
});

test("nothing is renamed twice unless the session has moved", async () => {
  const world = setup({ turns: { "s-a": TWO_TURNS }, answers: { "*": "Settings loader" } });
  const first = await nameTabs(world.deps, [tab("a")], {}, { force: false, dryRun: false, now: NOW });

  const again = setup({ turns: { "s-a": TWO_TURNS }, answers: { "*": "Different" } });
  const second = await nameTabs(again.deps, [tab("a", { name: "Settings loader" })], first.state, {
    force: false,
    dryRun: false,
    now: NOW + 5 * HOUR,
  });

  assert.deepEqual(again.asked, []);
  assert.deepEqual(again.renames, []);
  assert.deepEqual(second.said, ["Settings loader: left, unchanged"]);
});

test("a session that has moved by two turns is named again at once, by one turn only after twenty minutes", async () => {
  const kept = { "s-a": { name: "Old", seen: NOW - 3 * HOUR, checked: NOW - 3 * HOUR, lines: 1 } };
  const one = [{ at: NOW - 3 * HOUR }, { at: NOW - HOUR }];
  const two = [{ at: NOW - 3 * HOUR }, { at: NOW - 2 * HOUR }, { at: NOW - HOUR }];

  const quick = setup({ turns: { "s-a": two }, answers: { "*": "New" } });
  await nameTabs(quick.deps, [tab("a", { name: "Old" })], { "s-a": { ...kept["s-a"], checked: NOW - 60_000 } }, {
    force: false,
    dryRun: false,
    now: NOW,
  });
  assert.deepEqual(quick.renames, [["tab-a", "New"]]);

  const soon = setup({ turns: { "s-a": one }, answers: { "*": "New" } });
  await nameTabs(soon.deps, [tab("a", { name: "Old" })], { "s-a": { ...kept["s-a"], checked: NOW - 60_000 } }, {
    force: false,
    dryRun: false,
    now: NOW,
  });
  assert.deepEqual(soon.renames, []);

  const later = setup({ turns: { "s-a": one }, answers: { "*": "New" } });
  await nameTabs(later.deps, [tab("a", { name: "Old" })], { "s-a": { ...kept["s-a"], checked: NOW - 30 * 60_000 } }, {
    force: false,
    dryRun: false,
    now: NOW,
  });
  assert.deepEqual(later.renames, [["tab-a", "New"]]);
});

test("a session the person renamed with /rename is left alone", async () => {
  const { deps, asked } = setup({ turns: { "s-a": TWO_TURNS }, renamed: ["s-a"], answers: { "*": "X" } });

  const { said } = await nameTabs(deps, [tab("a")], {}, { force: true, dryRun: false, now: NOW });

  assert.deepEqual(asked, []);
  assert.deepEqual(said, ["(unnamed): left, renamed with /rename"]);
});

test("a model that fails leaves the tabs as they are and keeps what was done before it", async () => {
  const world = setup({
    turns: { "s-a": TWO_TURNS, "s-b": TWO_TURNS },
    answers: { "*": "First name" },
  });
  let calls = 0;
  const ask = world.deps.ask;
  world.deps.ask = async (/** @type {string} */ current, /** @type {NamingSession} */ session) => {
    calls += 1;
    if (calls === 2) throw new HostError("the naming model failed: offline");
    return ask(current, session);
  };

  await assert.rejects(
    nameTabs(world.deps, [tab("a"), tab("b")], {}, { force: false, dryRun: false, now: NOW }),
    /offline/u,
  );

  assert.deepEqual(world.renames, [["tab-a", "First name"]]); // the second tab was not touched
  assert.equal(world.saved.length, 1);
  assert.deepEqual(Object.keys(world.saved[0] ?? {}), ["s-a"]); // and the second is not remembered as done
});

test("an answer that is not a name changes nothing, and the session is remembered as looked at", async () => {
  const { deps, renames, saved } = setup({ turns: { "s-a": TWO_TURNS }, answers: { "*": undefined } });

  const { said } = await nameTabs(deps, [tab("a", { name: "Kept name" })], { "s-a": { name: "Kept name" } }, {
    force: true,
    dryRun: false,
    now: NOW,
  });

  assert.deepEqual(renames, []);
  assert.deepEqual(said, ["Kept name: kept"]);
  assert.equal(saved[0]?.["s-a"]?.checked, NOW);
});

test(`at most ${PER_RUN} models are run in one go unless it is forced`, async () => {
  const ids = ["a", "b", "c", "d", "e"];
  const turns = Object.fromEntries(ids.map((id) => [`s-${id}`, TWO_TURNS]));

  const gentle = setup({ turns, answers: { "*": "Name" } });
  const { said } = await nameTabs(gentle.deps, ids.map((id) => tab(id)), {}, { force: false, dryRun: false, now: NOW });
  assert.equal(gentle.renames.length, PER_RUN);
  assert.deepEqual(said.slice(PER_RUN), ["(unnamed): next run", "(unnamed): next run"]);

  const forced = setup({ turns, answers: { "*": "Name" } });
  await nameTabs(forced.deps, ids.map((id) => tab(id)), {}, { force: true, dryRun: false, now: NOW });
  assert.equal(forced.renames.length, ids.length);
});

test("a dry run says who would be named and runs no model", async () => {
  const { deps, asked, renames, saved } = setup({ turns: { "s-a": TWO_TURNS }, answers: { "*": "Name" } });

  const { said } = await nameTabs(deps, [tab("a")], {}, { force: false, dryRun: true, now: NOW });

  assert.deepEqual(said, ["(unnamed): would be named"]);
  assert.deepEqual([asked, renames, saved], [[], [], []]);
});

test("another agent is named from its screen, and only when a command to ask was set", async () => {
  const codex = tab("x", { app: "codex", turn: 3 });

  const without = setup({ answers: { "*": "Tests" } });
  const left = await nameTabs(without.deps, [codex], {}, { force: false, dryRun: false, now: NOW });
  assert.deepEqual(left.said, ["(unnamed): left, codex: set namer_command in herdr-sessions.json to name it"]);

  const withCommand = setup({ answers: { "*": "Tests" }, namerCommand: true });
  const named = await nameTabs(withCommand.deps, [codex], {}, { force: false, dryRun: false, now: NOW });
  assert.deepEqual(withCommand.renames, [["tab-x", "Tests"]]);
  assert.equal(named.state["terminal:term-x"], undefined);
  assert.deepEqual(named.state["s-x"], { name: "Tests", checked: NOW, turn: 3 });
});
