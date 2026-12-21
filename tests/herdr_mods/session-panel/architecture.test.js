// The shape of the mod, checked as text: the rules that keep everything but one file testable under
// Node, and that no linter here knows to apply to this folder alone.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import test from "node:test";

const MOD = new URL("../../../config/herdr-app/mods/session-panel/", import.meta.url);
/** The folders that the rules below hold for; views/ and main.js are the UI, which imports Herdr's kit. */
const TESTABLE = /^(core|flows|shared)\//u;

/**
 * @param {URL} dir
 * @returns {string[]} every .js file under it, as a path relative to the mod
 */
function sources(dir) {
  /** @type {string[]} */
  const found = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = new URL(entry.isDirectory() ? `${entry.name}/` : entry.name, dir);
    if (entry.isDirectory()) found.push(...sources(path));
    else if (entry.name.endsWith(".js")) found.push(relative(MOD.pathname, path.pathname).replaceAll("\\", "/"));
  }
  return found;
}

const ALL = sources(MOD);
const FILES = ALL.filter((file) => TESTABLE.test(file) || file === "host.js");
const text = (/** @type {string} */ file) => readFileSync(new URL(file, MOD), "utf8");

test("there are sources to check", () => {
  assert.ok(FILES.includes("host.js"));
  assert.ok(ALL.includes("main.js"));
  assert.ok(FILES.some((file) => file.startsWith("core/")));
  assert.ok(FILES.some((file) => file.startsWith("flows/")));
});

test("only host.js imports a module that Node does not have", () => {
  for (const file of FILES.filter((name) => name !== "host.js" && name !== "main.js")) {
    for (const [, from] of text(file).matchAll(/^import[^;]*?from\s+"([^"]+)"/gmu)) {
      assert.ok(from?.startsWith(".") || from?.startsWith("node:"), `${file} imports ${from}`);
    }
  }
});

test("core/ imports nothing from flows/ or the host, and flows/ never imports host.js", () => {
  for (const file of FILES.filter((name) => name.startsWith("core/"))) {
    assert.ok(!/from\s+"\.\.\/(flows|host|main)/u.test(text(file)), `${file} reaches out of core/`);
  }
  for (const file of FILES.filter((name) => name.startsWith("flows/"))) {
    assert.ok(!/from\s+"\.\.\/(host|main)\.js"/u.test(text(file)), `${file} imports the host`);
  }
});

test("the session panel's own views never reach into the data layer except through the service", () => {
  for (const file of ALL.filter((name) => name.startsWith("views/") || name === "main.js")) {
    for (const [, from] of text(file).matchAll(/^import[^;]*?from\s+"(\.[^"]*(?:core|flows|shared)\/[^"]+)"/gmu)) {
      assert.ok(/flows\/service\.js$|core\/(shell-layout|polling)\.js$/u.test(from ?? ""), `${file} imports ${from}`);
    }
  }
});

test("nothing that runs under QuickJS uses what only Node and browsers have", () => {
  for (const file of FILES.filter((name) => name !== "host.js")) {
    const code = text(file)
      .split("\n")
      .filter((line) => !/^\s*(\/\/|\*|\/\*)/u.test(line))
      .join("\n");
    assert.ok(!/\b(Buffer|TextDecoder|TextEncoder|Intl|setTimeout|setInterval|structuredClone|process)\b\s*[.(]/u.test(code), `${file} uses a Node or browser global`);
  }
});

test("shared/ holds copies of single sources, so it imports only its own siblings", () => {
  const copies = FILES.filter((name) => name.startsWith("shared/"));
  assert.ok(copies.length > 0);
  for (const file of copies) {
    assert.ok(text(file).startsWith("// Copy of shared/"), `${file} is not marked as a copy`);
    for (const [, from] of text(file).matchAll(/^(?:import|export)[^;]*?from\s+"([^"]+)"/gmu)) {
      assert.ok(/^\.\/[^/]+\.js$/u.test(from ?? ""), `${file} imports ${from}`);
    }
  }
});

test("no import cycles between the modules", () => {
  /** @type {Map<string, string[]>} */
  const graph = new Map();
  for (const file of FILES) {
    const here = join("/", file, "..");
    const targets = [...text(file).matchAll(/^(?:import|export)[^;]*?from\s+"(\.[^"]+)"/gmu)].map(([, from]) =>
      join(here, from ?? "").replaceAll("\\", "/").slice(1),
    );
    graph.set(file, targets);
  }
  /** @type {Set<string>} */
  const done = new Set();
  /** @param {string} file @param {string[]} path */
  const visit = (file, path) => {
    assert.ok(!path.includes(file), `import cycle: ${[...path, file].join(" -> ")}`);
    if (done.has(file)) return;
    for (const next of graph.get(file) ?? []) visit(next, [...path, file]);
    done.add(file);
  };
  for (const file of FILES) visit(file, []);
});

test("no default exports and no barrel files outside what Herdr requires", () => {
  for (const file of FILES.filter((name) => name !== "main.js")) {
    assert.ok(!/^export\s+default\b/mu.test(text(file)), `${file} has a default export`);
    assert.ok(!/^export\s+(\*|\{[^}]*\})\s+from\b/mu.test(text(file)), `${file} re-exports`);
    assert.ok(!/^export\s+let\b/mu.test(text(file)), `${file} exports a mutable binding`);
  }
});

test("no JSDoc type says any, Object, Function or object", () => {
  const banned = /@(?:param|type|returns?|typedef|property)\s*\{[^}]*\b(?:any|Object|Function|object)\b[^}]*\}|\{\*\}/u;
  for (const file of FILES) {
    for (const line of text(file).split("\n")) {
      // `@typedef {object}` opens a record whose properties follow; it is the one use of that word.
      if (/@typedef\s*\{object\}/u.test(line)) continue;
      assert.ok(!banned.test(line), `${file}: ${line.trim()}`);
    }
  }
});

test("nothing exits the process, hides a type error or parses a date by engine", () => {
  for (const file of FILES) {
    // Comments may name what they forbid.
    const code = text(file)
      .split("\n")
      .filter((line) => !/^\s*(\/\/|\*|\/\*)/u.test(line))
      .join("\n");
    assert.ok(!/\bprocess\.exit\b/u.test(code), `${file} exits the process`);
    assert.ok(!/@ts-ignore/u.test(code), `${file} has @ts-ignore`);
    assert.ok(!/\bDate\.parse\b/u.test(code), `${file} parses a date with Date.parse`);
  }
});