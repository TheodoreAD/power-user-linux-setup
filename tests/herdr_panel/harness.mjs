// Run a Herdr mod headless: render it, click things by id, and print what is on screen as text.
//
//   node harness.mjs <scenario.json>
//
// The scenario names the mod's main.js (beside stubs for Herdr's modules in node_modules) and the
// steps to take; tasks/herdr_preview.py writes both. The answer is one JSON object on stdout.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";

const scenario = JSON.parse(readFileSync(process.argv[2], "utf8"));
globalThis.scenario = scenario;
const store = new Map();
globalThis.localStorage = { getItem: (k) => store.get(k) ?? null, setItem: (k, v) => store.set(k, String(v)) };

const { host, unknown } = await import(pathToFileURL(`${scenario.root}/node_modules/herdr/index.js`));
const { default: Mod } = await import(pathToFileURL(scenario.main));

const cx = {
  notify: () => {},
  // A loop that waits for commands never ends, so it is not waited for.
  spawn: (work) => {
    const waiting = host.commands.length;
    const done = work(cx);
    if (host.commands.length === waiting) host.pending.push(done);
  },
  stop_propagation: () => {},
  write_to_clipboard: (text) => (host.clipboard = text),
  timer: { every: () => {}, after: (_ms, work) => host.timers.push(work) },
  // A nested view: made and started now, and drawn where its parent puts it, so a scenario sees it inline.
  new: (Class, props) => {
    const nested = new Class(props);
    nested.init?.(props, cx);
    return {
      get node() {
        return nested.render(cx).node;
      },
      set_props: (next) => nested.update?.(next),
      release: () => true,
    };
  },
};

const view = new Mod();
view.init?.(scenario.props, cx);
const settle = async () => {
  while (host.pending.length) await Promise.all(host.pending.splice(0));
};
await settle();

const render = () => view.render(cx).node;
const walk = function* (node) {
  if (typeof node !== "object") return;
  yield node;
  for (const kid of node.kids) yield* walk(kid.node ?? kid);
};

// Text as a person would read it: a column puts its children on lines of their own, anything else
// keeps them on one. `#id` marks what can be clicked.
function lines(node) {
  if (typeof node !== "object") return [String(node)];
  const own = node.text === null ? [] : [node.text];
  const kids = node.kids.map((k) => lines(k.node ?? k)).filter((l) => l.length);
  let out;
  if (node.tag === "v_flex") out = [...own, ...kids.flat()];
  else {
    out = own.length ? [own.join("")] : [];
    for (const kid of kids) {
      if (!out.length) out = [...kid];
      else if (kid.length === 1) out[out.length - 1] += ` ${kid[0]}`;
      else out.push(...kid);
    }
  }
  if (node.style.border_l) out = out.map((l) => `| ${l}`);
  if (node.handlers.on_click && node.id) {
    // Something clickable with no words, a strip's segment say, is a mark and not a line.
    if (!out.length) return ["▪"];
    if (!scenario.hideIds) out[0] += `  #${node.id}`;
  }
  return out;
}

// Each element with an id and how it is styled, for a test to read a pose from.
function styles(node) {
  return Object.fromEntries([...walk(node)].filter((n) => n.id).map((n) => [n.id, n.tooltip ? { ...n.style, tooltip: [n.tooltip] } : n.style]));
}

const result = { outlines: [], missing: [], elements: 0, views: [] };
for (const step of scenario.steps) {
  const tree = render();
  if (step.click) {
    // An id may be given by its start: transcripts make long ones.
    const hit = [...walk(tree)].find((n) => n.handlers.on_click && String(n.id).startsWith(step.click));
    if (!hit) result.missing.push(step.click);
    else hit.handlers.on_click({}, cx);
    await settle();
  } else if (step.command) {
    host.commands.shift()?.(step.command);
    await new Promise((r) => setImmediate(r));
    await settle();
  } else if (step.timers) {
    for (const work of host.timers.splice(0)) work(cx);
  } else if (step.outline) {
    result.outlines.push(lines(tree).join("\n"));
    result.views.push(styles(tree));
  }
}
const last = render();
result.elements = [...walk(last)].length;
result.ids = [...walk(last)].filter((n) => n.handlers.on_click && n.id).map((n) => n.id);
result.unknown = [...unknown].sort();
result.clipboard = host.clipboard;
result.overlays = host.overlays;
result.shared = Object.fromEntries(host.shared);
process.stdout.write(JSON.stringify(result));
