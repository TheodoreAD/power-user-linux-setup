// Cases for the settings block of mod.json and the durations it takes. No Node imports: QuickJS loads
// this file.

/** @import { GoldenCase } from "../../golden-runner.js" */

const DEFAULTS = { pullRequests: true, agentName: "tab", gitRetryMs: 15000, spacesSort: "manual", agentsSort: "priority" };

/** @type {GoldenCase[]} */
export const cases = [
  { name: "a number is milliseconds", fn: "parseDuration", args: [400], expect: 400 },
  { name: "text with ms", fn: "parseDuration", args: ["400ms"], expect: 400 },
  { name: "text with seconds", fn: "parseDuration", args: ["15s"], expect: 15000 },
  { name: "a fraction of a second", fn: "parseDuration", args: ["1.5s"], expect: 1500 },
  { name: "minutes, with spaces around", fn: "parseDuration", args: [" 2m "], expect: 120000 },
  { name: "hours are a unit", fn: "parseDuration", args: ["1h"], expect: 3600000 },
  { name: "zero would never wait, so it is not a duration", fn: "parseDuration", args: [0], expect: null },
  { name: "a negative number is not one", fn: "parseDuration", args: [-5], expect: null },
  { name: "a unit is required in text", fn: "parseDuration", args: ["10"], expect: null },
  { name: "words are not a duration", fn: "parseDuration", args: ["soon"], expect: null },
  { name: "a boolean is not a duration", fn: "parseDuration", args: [true], expect: null },

  { name: "no settings are the defaults", fn: "loadSettings", args: [null], expect: DEFAULTS },
  { name: "an empty block is the defaults", fn: "loadSettings", args: [{}], expect: DEFAULTS },
  {
    name: "every setting can be given",
    fn: "loadSettings",
    args: [{ pullRequests: false, agentName: "title", git: { retryAfter: "1m" }, sort: { spaces: "recent", agents: "project" } }],
    expect: { pullRequests: false, agentName: "title", gitRetryMs: 60000, spacesSort: "recent", agentsSort: "project" },
  },
  { name: "one setting leaves the rest at their defaults", fn: "loadSettings", args: [{ sort: { agents: "main-space" } }], expect: { ...DEFAULTS, agentsSort: "main-space" } },
  { name: "pullRequests must be a boolean", fn: "loadSettings", args: [{ pullRequests: "yes" }], expect: { issues: ['"pullRequests" must be true or false'] } },
  { name: "agentName is tab or title", fn: "loadSettings", args: [{ agentName: "pane" }], expect: { issues: ['"agentName" must be "tab" or "title"'] } },
  { name: "a retry that is not a duration is refused", fn: "loadSettings", args: [{ git: { retryAfter: "soon" } }], expect: { issues: ['"git.retryAfter" must be a duration such as 15000, "15s" or "1m"'] } },
  { name: "an unknown spaces sort is refused, naming the choices", fn: "loadSettings", args: [{ sort: { spaces: "name" } }], expect: { issues: ['"sort.spaces" must be one of manual, recent'] } },
  { name: "an unknown agents sort is refused", fn: "loadSettings", args: [{ sort: { agents: "prefix" } }], expect: { issues: ['"sort.agents" must be one of priority, space, main-space, project'] } },
  { name: "a setting that does not exist is named", fn: "loadSettings", args: [{ combined: false }], expect: { issues: ['"combined" is not a setting'] } },
  { name: "a key that does not exist inside a group is named", fn: "loadSettings", args: [{ git: { retry_after: "15s" } }], expect: { issues: ['"git.retry_after" is not a setting'] } },
  { name: "a group that is not an object is refused", fn: "loadSettings", args: [{ git: 5 }], expect: { issues: ['"git" must be an object'] } },
  { name: "settings that are not an object are refused", fn: "loadSettings", args: [[1]], expect: { issues: ['"settings" must be an object'] } },
  {
    name: "every problem is reported together",
    fn: "loadSettings",
    args: [{ pullRequests: 1, agentName: "x", nope: 1 }],
    expect: { issues: ['"nope" is not a setting', '"pullRequests" must be true or false', '"agentName" must be "tab" or "title"'] },
  },
];
