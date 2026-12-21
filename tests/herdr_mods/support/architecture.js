// The shape of a mod, checked as text: the rules that keep everything but one file testable under
// Node, and that no linter here knows to apply to one mod's folder alone. Each mod's
// `architecture.test.js` calls `checkArchitecture` with its folder name and its kind, so a rule written
// here holds for all four and a mod-specific rule stays in that mod's own file.
//
// Two kinds, because the mods have two shapes:
//   "ui"      core/ flows/ views/ host.js main.js: the views import Herdr's `gpui-kit` and `gpui-base`,
//             and nothing else may import anything Node does not have.
//   "service" core/ flows/ shared/ host.js, plus a main.js that is the only UI (the session panel's
//             views and main.js are the UI): the rules hold for the testable folders and the host.
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join, relative } from "node:path";
import test from "node:test";

/** A word that runs under Node and a browser and is not in Herdr's engine (QuickJS), followed by a call or a member. */
const NODE_ONLY = /\b(Buffer|TextDecoder|TextEncoder|Intl|setTimeout|setInterval|structuredClone|process)\b\s*[.(]/u;

/**
 * @param {URL} dir
 * @param {URL} mod
 * @returns {string[]} every .js file under `dir`, as a path relative to the mod
 */
function sources(dir, mod) {
  /** @type {string[]} */
  const found = [];
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const path = new URL(entry.isDirectory() ? `${entry.name}/` : entry.name, dir);
    if (entry.isDirectory()) found.push(...sources(path, mod));
    else if (entry.name.endsWith(".js")) found.push(relative(mod.pathname, path.pathname).replaceAll("\\", "/"));
  }
  return found;
}

/**
 * Register the architecture tests of one mod.
 *
 * @param {string} modName the folder under `config/herdr-app/mods/`
 * @param {"ui" | "service"} kind
 * @returns {{ all: string[], files: string[], text: (file: string) => string }} what a mod's own extra rules read:
 *   every source, the ones the rules hold for, and a source's text
 */
export function checkArchitecture(modName, kind) {
  const mod = new URL(`../../../config/herdr-app/mods/${modName}/`, import.meta.url);
  const all = sources(mod, mod);
  const files = kind === "ui" ? all : all.filter((file) => /^(core|flows|shared)\//u.test(file) || file === "host.js");
  const text = (/** @type {string} */ file) => readFileSync(new URL(file, mod), "utf8");
  /** The code of a file with its comment lines removed: a comment may name what it forbids. */
  const code = (/** @type {string} */ file) =>
    text(file)
      .split("\n")
      .filter((line) => !/^\s*(\/\/|\*|\/\*)/u.test(line))
      .join("\n");

  test("there are sources to check", () => {
    assert.ok(files.includes("host.js"));
    assert.ok(all.includes("main.js"));
    assert.ok(files.some((file) => file.startsWith("core/")));
    assert.ok(files.some((file) => file.startsWith("flows/")));
    if (kind === "ui") assert.ok(files.some((file) => file.startsWith("views/")));
  });

  if (kind === "ui") {
    test("only host.js imports herdr, and only views/ and main.js import the gpui modules", () => {
      for (const file of files.filter((name) => name !== "host.js")) {
        const gpui = file.startsWith("views/") || file === "main.js";
        for (const [, from] of text(file).matchAll(/^import[^;]*?from\s+"([^"]+)"/gmu)) {
          const own =
            from?.startsWith(".") || from?.startsWith("node:") || (gpui && (from === "gpui-kit" || from === "gpui-base"));
          assert.ok(own, `${file} imports ${from}`);
        }
      }
    });

    test("core/ imports nothing from flows/, views/ or the host, and flows/ imports neither views/ nor host.js", () => {
      for (const file of files.filter((name) => name.startsWith("core/"))) {
        assert.ok(!/from\s+"\.\.\/(flows|views|host|main)/u.test(text(file)), `${file} reaches out of core/`);
      }
      for (const file of files.filter((name) => name.startsWith("flows/"))) {
        assert.ok(!/from\s+"\.\.\/(views|host|main)/u.test(text(file)), `${file} imports the host or a view`);
      }
      for (const file of files.filter((name) => name.startsWith("views/"))) {
        assert.ok(!/from\s+"\.\.\/(host|main)\.js"/u.test(text(file)), `${file} imports the host: a view is handed one`);
      }
    });
  } else {
    test("only host.js imports a module that Node does not have", () => {
      for (const file of files.filter((name) => name !== "host.js" && name !== "main.js")) {
        for (const [, from] of text(file).matchAll(/^import[^;]*?from\s+"([^"]+)"/gmu)) {
          assert.ok(from?.startsWith(".") || from?.startsWith("node:"), `${file} imports ${from}`);
        }
      }
    });

    test("core/ imports nothing from flows/ or the host, and flows/ never imports host.js", () => {
      for (const file of files.filter((name) => name.startsWith("core/"))) {
        assert.ok(!/from\s+"\.\.\/(flows|host|main)/u.test(text(file)), `${file} reaches out of core/`);
      }
      for (const file of files.filter((name) => name.startsWith("flows/"))) {
        assert.ok(!/from\s+"\.\.\/(host|main)\.js"/u.test(text(file)), `${file} imports the host`);
      }
    });

    test("nothing that runs under QuickJS uses what only Node and browsers have", () => {
      for (const file of files.filter((name) => name !== "host.js")) {
        assert.ok(!NODE_ONLY.test(code(file)), `${file} uses a Node or browser global`);
      }
    });

    test("shared/ holds copies of single sources, so it imports only its own siblings", () => {
      const copies = files.filter((name) => name.startsWith("shared/"));
      assert.ok(copies.length > 0);
      for (const file of copies) {
        assert.ok(text(file).startsWith("// Copy of shared/"), `${file} is not marked as a copy`);
        for (const [, from] of text(file).matchAll(/^(?:import|export)[^;]*?from\s+"([^"]+)"/gmu)) {
          assert.ok(/^\.\/[^/]+\.js$/u.test(from ?? ""), `${file} imports ${from}`);
        }
      }
    });
  }

  test("no import cycles between the modules", () => {
    /** @type {Map<string, string[]>} */
    const graph = new Map();
    for (const file of files) {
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
    for (const file of files) visit(file, []);
  });

  test("no default exports and no barrel files outside what Herdr requires", () => {
    for (const file of files.filter((name) => name !== "main.js")) {
      assert.ok(!/^export\s+default\b/mu.test(text(file)), `${file} has a default export`);
      assert.ok(!/^export\s+(\*|\{[^}]*\})\s+from\b/mu.test(text(file)), `${file} re-exports`);
      assert.ok(!/^export\s+let\b/mu.test(text(file)), `${file} exports a mutable binding`);
    }
  });

  test("no JSDoc type says any, Object, Function or object", () => {
    const banned = /@(?:param|type|returns?|typedef|property)\s*\{[^}]*\b(?:any|Object|Function|object)\b[^}]*\}|\{\*\}/u;
    for (const file of files) {
      for (const line of text(file).split("\n")) {
        // `@typedef {object}` opens a record whose properties follow; it is the one use of that word.
        if (/@typedef\s*\{object\}/u.test(line)) continue;
        assert.ok(!banned.test(line), `${file}: ${line.trim()}`);
      }
    }
  });

  test("nothing exits the process, hides a type error or parses a date by engine", () => {
    for (const file of files) {
      assert.ok(!/\bprocess\.exit\b/u.test(code(file)), `${file} exits the process`);
      assert.ok(!/@ts-ignore/u.test(code(file)), `${file} has @ts-ignore`);
      assert.ok(!/\bDate\.parse\b/u.test(code(file)), `${file} parses a date with Date.parse`);
    }
  });

  return { all, files, text };
}
