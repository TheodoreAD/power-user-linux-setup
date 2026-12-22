// The command line a restored pane is started with. Its goldens (golden/resume.json) are what the Python
// answered; this is what the Python got wrong.
import assert from "node:assert/strict";
import test from "node:test";
import { resumeArgv } from "../../../config/herdr-app/mods/herdr-sessions/core/resume.js";

const ENV = { platform: "win32", shell: null };

for (const { name, script, expected } of [
  { name: "one never restored", script: "function prompt {}", expected: "function prompt {}; claude --resume new-1" },
  { name: "one restored before", script: "function prompt {}; claude --resume old-1", expected: "function prompt {}; claude --resume new-1" },
  { name: "one restored several times", script: "hook; claude --resume a-1; claude --resume b-2", expected: "hook; claude --resume new-1" },
  { name: "one that was only ever a resume", script: "claude --resume a-1; claude --resume a-1", expected: "claude --resume new-1" },
  { name: "a resume in the middle, which is the pane's own", script: "claude --resume a-1; hook", expected: "claude --resume a-1; hook; claude --resume new-1" },
]) {
  test(`a PowerShell pane resumes one session, whatever restores its command holds: ${name}`, () => {
    assert.deepEqual(resumeArgv(["pwsh", "-NoExit", "-Command", script], "new-1", ENV), ["pwsh", "-NoExit", "-Command", expected]);
  });
}
