// The settings file and the command a model is run with. Both are pure: the parsed file is a parameter.
import assert from "node:assert/strict";
import test from "node:test";
import { ConfigurationError } from "../../../config/herdr-app/mods/herdr-sessions/core/errors.js";
import {
  MAX_QUESTION_CHARS,
  fitQuestion,
  modelCommand,
} from "../../../config/herdr-app/mods/herdr-sessions/core/model-command.js";
import { INSTRUCTION } from "../../../config/herdr-app/mods/herdr-sessions/core/namer.js";
import { DEFAULT_MODEL, loadSettings, splitCommand } from "../../../config/herdr-app/mods/herdr-sessions/core/settings.js";

test("no file means the defaults", () => {
  assert.deepEqual(loadSettings(undefined, "linux"), { model: DEFAULT_MODEL, namerCommand: undefined, stateDir: undefined });
  assert.deepEqual(loadSettings({}, "win32"), { model: "haiku", namerCommand: undefined, stateDir: undefined });
});

test("a model, a command and a state folder are taken from the file", () => {
  const settings = loadSettings(
    { model: " sonnet ", namer_command: "ollama run 'small model'", state_dir: "C:\\Users\\me\\state\\" },
    "linux",
  );
  assert.deepEqual(settings, {
    model: "sonnet",
    namerCommand: ["ollama", "run", "small model"],
    stateDir: "C:/Users/me/state",
  });
});

test("an empty command or folder is the same as none", () => {
  assert.deepEqual(loadSettings({ namer_command: "", state_dir: "" }, "linux").namerCommand, undefined);
  assert.equal(loadSettings({ state_dir: "" }, "linux").stateDir, undefined);
});

test("every setting that cannot be used is named at once", () => {
  assert.throws(
    () => loadSettings({ model: 3, namer_command: "a 'b", state_dir: 5 }, "linux"),
    (error) =>
      error instanceof ConfigurationError &&
      error.issues.length === 3 &&
      error.issues.some((issue) => issue.includes('"model"')) &&
      error.issues.some((issue) => issue.includes('"namer_command"')) &&
      error.issues.some((issue) => issue.includes('"state_dir"')),
  );
  assert.throws(() => loadSettings([], "linux"), ConfigurationError);
  assert.throws(() => loadSettings({ namer_command: "   " }, "linux"), ConfigurationError);
});

test("a command line is split into words, quotes taken off, and a backslash escapes only on Unix", () => {
  assert.deepEqual(splitCommand('run  "a b"  c\\ d \'e "f"\' ""', true), ["run", "a b", "c d", 'e "f"', ""]);
  assert.deepEqual(splitCommand('C:\\tools\\llm.exe --name "x y"', false), ["C:\\tools\\llm.exe", "--name", "x y"]);
  assert.deepEqual(splitCommand("", true), []);
  assert.throws(() => splitCommand("a 'b", true), /never closed/u);
});

test("Claude Code is asked with no tools, no settings, no saved session, and the question last", () => {
  const { command, args } = modelCommand({ model: "haiku", namerCommand: undefined }, "Current name: x");
  assert.equal(command, "claude");
  assert.deepEqual(args, [
    "-p",
    "--model",
    "haiku",
    "--safe-mode",
    "--tools",
    "",
    "--no-session-persistence",
    "--system-prompt",
    INSTRUCTION,
    "Current name: x",
  ]);
});

test("a namer command is given the instruction and the question as its last argument", () => {
  const { command, args } = modelCommand({ model: "haiku", namerCommand: ["ollama", "run", "small"] }, "the question");
  assert.equal(command, "ollama");
  assert.deepEqual(args, ["run", "small", `${INSTRUCTION}\n\nthe question`]);
});

test("a question that fits is passed whole, and one that does not keeps its first line and its end", () => {
  assert.equal(fitQuestion("short"), "short");
  const long = `Current name: x\n${"a".repeat(MAX_QUESTION_CHARS)}END`;
  const fitted = fitQuestion(long);
  assert.equal(fitted.length, MAX_QUESTION_CHARS);
  assert.ok(fitted.startsWith("Current name: x\n(earlier turns left out)\n"));
  assert.ok(fitted.endsWith("aaaEND"));
  assert.equal(fitQuestion("x".repeat(50), 20).length, 20);
});
