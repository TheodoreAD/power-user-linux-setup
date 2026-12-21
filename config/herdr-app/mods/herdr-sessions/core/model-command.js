// The command that asks a model for a tab's name. `exec` has no standard input, so the question goes
// as the last argument (the Python helper piped it in). That makes two limits real: a Windows command
// line holds at most 32,767 UTF-16 units, and every `"` or `\` in an argument is written as two there.

import { INSTRUCTION } from "./namer.js";

/**
 * The most characters of question an argument carries. A question is at most about 10,000 characters
 * by construction (fourteen turns of 300 and 160, a recap of 600, a screen of 3,000), so this cuts
 * nothing on the way to a model; it is the guard for the day those limits grow. Even if every one of
 * these characters were a quote written as two, and the 450 fixed ones with them, the line stays under
 * the Windows limit.
 */
export const MAX_QUESTION_CHARS = 12_000;

/**
 * The question, shortened to what an argument can carry: its first line (the current name) and the
 * end of the rest, because the latest work counts most.
 * @param {string} question
 * @param {number} [max]
 * @returns {string}
 */
export function fitQuestion(question, max = MAX_QUESTION_CHARS) {
  if (question.length <= max) return question;
  const firstBreak = question.indexOf("\n");
  const head = firstBreak < 0 ? "" : `${question.slice(0, firstBreak)}\n(earlier turns left out)\n`;
  return head + question.slice(question.length - (max - head.length));
}

/**
 * @param {{ model: string, namerCommand: readonly string[] | undefined }} settings
 * @param {string} question
 * @returns {{ command: string, args: string[] }}
 */
export function modelCommand(settings, question) {
  const asked = fitQuestion(question);
  const [program, ...rest] = settings.namerCommand ?? [];
  if (program !== undefined) return { command: program, args: [...rest, `${INSTRUCTION}\n\n${asked}`] };
  return {
    command: "claude",
    args: [
      "-p",
      "--model",
      settings.model,
      "--safe-mode",
      "--tools",
      "",
      "--no-session-persistence",
      "--system-prompt",
      INSTRUCTION,
      asked,
    ],
  };
}
