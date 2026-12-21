// The shape of the mod, checked as text: the rules that keep everything but one file testable under
// Node, and that no linter here knows to apply to this folder alone.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import test from "node:test";

const MOD = new URL("../../../config/herdr-app/mods/tsukimori-toolbar/", import.meta.url);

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

const FILES = sources(MOD);
const text = (/** @type {string} */ file) => readFileSync(new URL(file, MOD), "utf8");

test("there are sources to check", () => {
  assert.ok(FILES.includes("host.js"));
  assert.ok(FILES.some((file) => file.startsWith("core/")));
  assert.ok(FILES.some((file) => file.startsWith("flows/")));
  assert.ok(FILES.some((file) => file.startsWith("views/")));
});

test("only host.js imports herdr, and only views/ and main.js import the gpui modules", () => {
  for (const file of FILES.filter((name) => name !== "host.js")) {
    const gpui = file.startsWith("views/") || file === "main.js";
    for (const [, from] of text(file).matchAll(/^import[^;]*?from\s+"([^"]+)"/gmu)) {
      const own = from?.startsWith(".") || from?.startsWith("node:") || (gpui && (from === "gpui-kit" || from === "gpui-base"));
      assert.ok(own, `${file} imports ${from}`);
    }
  }
});

test("core/ imports nothing from flows/, views/ or the host, and flows/ imports neither views/ nor host.js", () => {
  for (const file of FILES.filter((name) => name.startsWith("core/"))) {
    assert.ok(!/from\s+"\.\.\/(flows|views|host|main)/u.test(text(file)), `${file} reaches out of core/`);
  }
  for (const file of FILES.filter((name) => name.startsWith("flows/"))) {
    assert.ok(!/from\s+"\.\.\/(views|host|main)/u.test(text(file)), `${file} imports the host or a view`);
  }
  for (const file of FILES.filter((name) => name.startsWith("views/"))) {
    assert.ok(!/from\s+"\.\.\/(host|main)\.js"/u.test(text(file)), `${file} imports the host: a view is handed one`);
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