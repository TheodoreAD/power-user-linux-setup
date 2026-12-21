// The one file of this mod that imports Herdr's own module. It turns what Herdr offers into the plain
// functions of the Host contract (flows/host-type.js); everything else is handed a Host, so everything
// else runs under Node in a test on a fake. Nothing here runs at load: `createHost` is called by the mod
// when it starts.

import {
  agents,
  appHome,
  checking,
  exec,
  focused,
  hc,
  layout,
  machines,
  nextCommand,
  openOverlay,
  panes,
  props,
  readTextFile,
  run,
  setAgentOrder,
  setShared,
  settings,
  shared,
  spaces,
  terminals,
  theme,
  updates,
  watchFolder,
  window,
} from "herdr";
import { HostError } from "./core/errors.js";
import { isRecord } from "./core/json.js";

/** @import { Host } from "./flows/host-type.js" */

/** @returns {Host} */
export function createHost() {
  return {
    spaces: () => spaces(),
    panes: () => panes(),
    machines: () => machines(),
    agents: () => agents(),
    terminals: () => terminals(),
    focused: () => focused(),
    layout: () => layout(),
    theme: () => /** @type {import("./flows/host-type.js").Theme} */ (theme()),
    zoom: () => Number(settings().zoom) || 1,
    window: () => window(),
    run: (name, args) => {
      try {
        run(name, args);
      } catch (error) {
        throw new HostError(`${name}: ${error instanceof Error ? error.message : String(error)}`, { cause: error });
      }
    },
    exec: (command, args, options) => exec(command, args, options),
    hc: (args) => hc(args),
    shared: (key) => shared(key),
    setShared: (key, value) => {
      setShared(key, value);
    },
    recall: (key) => localStorage.getItem(key),
    keep: (key, value) => {
      localStorage.setItem(key, value);
    },
    now: () => Date.now(),
    // props() is typed `any` by Herdr; it is an object, or nothing.
    props: () => {
      const given = props();
      return isRecord(given) ? given : {};
    },
    appHome: () => appHome(),
    readText: async (path) => {
      try {
        return await readTextFile(path);
      } catch (error) {
        throw new HostError(`${path}: ${error instanceof Error ? error.message : String(error)}`, { cause: error });
      }
    },
    openOverlay: (spec) => openOverlay(spec),
    nextCommand: () => nextCommand(),
    checking: () => checking(),
    warn: (message) => console.warn(`tsukimori-sidebar: ${message}`),
    watchFolder: (path) => watchFolder(path),
    setAgentOrder: (addresses) => {
      setAgentOrder(addresses);
    },
    updateReady: () => updates().app.ready !== null,
  };
}
