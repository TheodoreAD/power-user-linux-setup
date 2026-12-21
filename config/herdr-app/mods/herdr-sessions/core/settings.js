// The mod's settings: read once, at the entry point, into one frozen object that is passed down. A deep
// module that read them itself could not be tested without editing the machine. Herdr gives a mod no
// environment variables, so the two knobs the Python helper read from the environment live in an
// optional file beside the app's own settings, `herdr-sessions.json` in the app's folder:
//
//   { "model": "haiku", "namer_command": "ollama run small", "state_dir": "/home/me/.local/state/herdr-sessions" }
//
// `state_dir` is where snapshots and the namer's memory are kept, by default `~/.local/state/herdr-sessions`
// (the Python helper took `$XDG_STATE_HOME` for it, which a mod cannot read).

import { isRecord } from "../shared/json.js";
import { ConfigurationError } from "./errors.js";
import { isWindows } from "./resume.js";

export const SETTINGS_FILE = "herdr-sessions.json";

/**
 * @typedef {Readonly<{
 *   model: string,
 *   namerCommand: readonly string[] | undefined,
 *   stateDir: string | undefined,
 * }>} Settings
 * `model` is what `claude -p` is asked for, and `namerCommand` replaces `claude -p` for every session:
 * a program and its arguments, to which the question is added as the last argument.
 */

export const DEFAULT_MODEL = "haiku";

/**
 * Splits a command line into words the way a person means it, without a shell: white space separates,
 * quotes group, and on Unix a backslash escapes the next character. Quotes are removed in both modes
 * (Python's `shlex.split` kept them on Windows), because the words go to `exec`, which has no shell
 * to take them off.
 * @param {string} text
 * @param {boolean} posix whether a backslash escapes
 * @returns {string[]}
 * @throws {Error} when a quote is not closed
 */
export function splitCommand(text, posix) {
  /** @type {string[]} */
  const words = [];
  let current = "";
  let inWord = false;
  /** @type {string | null} */
  let quote = null;
  for (let i = 0; i < text.length; i += 1) {
    const ch = text.charAt(i);
    if (quote !== null) {
      if (ch === quote) quote = null;
      else if (posix && quote === '"' && ch === "\\" && '"\\'.includes(text.charAt(i + 1)) && i + 1 < text.length) {
        i += 1;
        current += text.charAt(i);
      } else current += ch;
    } else if (ch === '"' || ch === "'") {
      quote = ch;
      inWord = true;
    } else if (posix && ch === "\\") {
      i += 1;
      current += text.charAt(i);
      inWord = true;
    } else if (/\s/u.test(ch)) {
      if (inWord) words.push(current);
      current = "";
      inWord = false;
    } else {
      current += ch;
      inWord = true;
    }
  }
  if (quote !== null) throw new Error(`a ${quote} is never closed`);
  if (inWord) words.push(current);
  return words;
}

/**
 * Parses the settings file's contents into settings. Pure: the parsed file is a parameter.
 * @param {unknown} raw the parsed settings file, or undefined when there is none
 * @param {string} platform where the namer command will run, which decides how it is split
 * @returns {Settings}
 * @throws {ConfigurationError} listing every setting that cannot be used
 */
export function loadSettings(raw, platform) {
  /** @type {string[]} */
  const issues = [];
  const file = raw === undefined ? {} : raw;
  if (!isRecord(file)) throw new ConfigurationError([`${SETTINGS_FILE} must hold a JSON object`]);

  let model = DEFAULT_MODEL;
  if (file.model !== undefined) {
    if (typeof file.model === "string" && file.model.trim() !== "") model = file.model.trim();
    else issues.push('"model" must be a model name');
  }

  /** @type {string[] | undefined} */
  let namerCommand;
  if (file.namer_command !== undefined && file.namer_command !== "") {
    if (typeof file.namer_command !== "string") {
      issues.push('"namer_command" must be a command line');
    } else {
      try {
        const words = splitCommand(file.namer_command, !isWindows(platform));
        if (words.length === 0) issues.push('"namer_command" is empty');
        else namerCommand = words;
      } catch (error) {
        issues.push(`"namer_command": ${error instanceof Error ? error.message : String(error)}`);
      }
    }
  }

  /** @type {string | undefined} */
  let stateDir;
  if (file.state_dir !== undefined && file.state_dir !== "") {
    if (typeof file.state_dir === "string") stateDir = file.state_dir.replaceAll("\\", "/").replace(/\/+$/u, "");
    else issues.push('"state_dir" must be a folder');
  }

  if (issues.length > 0) throw new ConfigurationError(issues);
  return Object.freeze({ model, namerCommand, stateDir });
}
