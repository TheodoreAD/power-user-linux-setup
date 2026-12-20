// Stand-ins for Herdr's `gpui-kit`, `gpui-base` and `herdr` modules, so a mod's own code runs under
// node. An element records what was called on it; nothing is drawn. What a mod reads from Herdr
// comes from `globalThis.scenario` (harness.mjs).
import { execFileSync } from "node:child_process";

export const unknown = new Set(); // builder methods Herdr's type file doesn't declare
export const host = { clipboard: null, overlays: [], notices: [], shared: new Map(), pending: [], timers: [], commands: [] };

const known = () => globalThis.scenario.methods; // null when there's no type file to check against

export function element(tag, text) {
  const node = { tag, id: null, text: text ?? null, kids: [], style: {}, handlers: {}, tooltip: null };
  const self = new Proxy(node, {
    get(_, name) {
      if (name === "node") return node;
      if (typeof name !== "string" || name === "then") return undefined;
      return (...args) => {
        if (known() && !known().includes(name)) unknown.add(name);
        if (name === "child") node.kids.push(args[0]);
        else if (name === "children") node.kids.push(...args[0]);
        else if (name === "when") {
          if (args[0]) args[1](self);
        } else if (name === "id") node.id = args[0];
        else if (name === "tooltip") node.tooltip = args[0];
        else if (name === "hover") args[0](element("hover"));
        else if (name === "frames") node.text = `<${args[0].map((c) => c.codePointAt(0).toString(16))[0]}>`;
        else if (name.startsWith("on_")) node.handlers[name] = args[args.length - 1];
        else node.style[name] = args;
        return self;
      };
    },
  });
  return self;
}

// gpui-kit
export const div = () => element("div");
export const svg = (path) => element("svg", `[${path.split("/").pop().replace(".svg", "")}]`);
export class View {}

// gpui-base
export const h_flex = () => element("h_flex");
export const v_flex = () => element("v_flex");
export const TextView = { markdown: (_id, text) => element("markdown", text) };
export const EditorState = { new: (options) => ({ ...options, set_soft_wrap() {} }) };
export const Editor = { new: (state) => element("editor", state.value) };

// herdr
const s = () => globalThis.scenario;
const palette = new Proxy({}, { get: (_, name) => (name === "border" ? "#ffffff14" : "#808080") });
export const theme = () => palette;
export const fonts = () => s().fonts ?? [];
export const settings = () => ({ zoom: 1, dark: true, font_family: "mono" });
export const agents = () => [{ address: "t1", status: s().status, title: "agent", app: "claude" }];
export const terminals = () => [{ address: "t1", pid: 1 }];
export const focused = () => ({ terminal: "t1", cwd: s().cwd, agent: "t1" });
export const window = () => ({ visible: true });
export const checking = () => false;
export const props = () => s().props;
export const appHome = () => s().home;
export const notify = (notice) => host.notices.push(notice);
export const openOverlay = (spec) => String(host.overlays.push(spec));
export const closeOverlay = () => null;
export const shared = (key) => host.shared.get(key);
export const setShared = (key, value) => {
  host.shared.set(key, value);
};
// A mod waits here for its next command; the harness's `command` step answers.
export const nextCommand = () => new Promise((resolve) => host.commands.push(resolve));

// The mod runs its helper through `uv run … <script> <args>`. Here the script runs directly, on the
// scenario's Python, and "the session under this pid" is the scenario's transcript.
export async function exec(command, args) {
  if (command !== "uv") return { code: 0, stdout: "", stderr: "" };
  const from = args.findIndex((a) => a.endsWith(".py"));
  const given = args.slice(from);
  const pid = given.indexOf("--pid");
  if (pid >= 0) given.splice(pid, 2, "--transcript", s().transcript);
  try {
    const stdout = execFileSync(s().python, given, { encoding: "utf8", maxBuffer: 1 << 26 });
    return { code: 0, stdout, stderr: "" };
  } catch (e) {
    return { code: e.status ?? 1, stdout: String(e.stdout ?? ""), stderr: String(e.stderr ?? e) };
  }
}
