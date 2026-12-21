// The shape of the mod, checked as text. The rules every mod shares are in support/architecture.js.
import { checkArchitecture } from "../support/architecture.js";
import assert from "node:assert/strict";
import test from "node:test";

const { all, text } = checkArchitecture("session-panel", "service");

test("the session panel's own views never reach into the data layer except through the service", () => {
  for (const file of all.filter((name) => name.startsWith("views/") || name === "main.js")) {
    for (const [, from] of text(file).matchAll(/^import[^;]*?from\s+"(\.[^"]*(?:core|flows|shared)\/[^"]+)"/gmu)) {
      assert.ok(/flows\/service\.js$|core\/(shell-layout|polling)\.js$/u.test(from ?? ""), `${file} imports ${from}`);
    }
  }
});