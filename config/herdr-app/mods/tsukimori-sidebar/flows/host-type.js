// What the sidebar asks of Herdr, as one contract. The real one is built in host.js, the only file that
// imports Herdr's own module; the flows and the views are handed a Host, so everything but host.js runs
// under Node in a test on a fake. This file holds types and nothing else.

/** @import { AgentFacts } from "../core/agents.js" */
/** @import { MachineLayout } from "../core/machines.js" */
/** @import { ProgramFacts } from "../core/terminals.js" */

/** @typedef {{ code: number, stdout: string, stderr: string }} ExecResult */

/**
 * @typedef {object} HostTab what the sidebar reads of a tab
 * @property {string} id
 * @property {string} name
 * @property {boolean} named
 * @property {boolean} settled
 * @property {"working" | "blocked" | "done" | "idle" | null} status
 * @property {number | null} changed_at
 * @property {number | null} working_since
 */

/**
 * @typedef {object} HostSpace what the sidebar reads of a space
 * @property {string} id
 * @property {string} name
 * @property {string} folder
 * @property {string | null} machine null for this computer
 * @property {boolean} active the shown one
 * @property {HostTab[]} tabs
 */

/**
 * @typedef {object} HostPane what the sidebar reads of a pane
 * @property {string} pane
 * @property {string | null} terminal null for a mod's pane
 * @property {string | undefined} mod the mod that draws it, when it is one
 * @property {string} tab
 * @property {string} title
 * @property {string | null} cwd
 * @property {string | null} branch
 * @property {boolean} focused
 * @property {string | null} status the agent status in it, when its program reports one
 * @property {ProgramFacts | null} program
 */

/** @typedef {Record<string, `#${string}`>} Theme every colour of the theme, by name */

/** @typedef {Promise<string[]> & { cancel(): void }} FolderWatch */

/**
 * @typedef {object} OverlaySpec a popup or dialog of Herdr's own mods
 * @property {string} mod
 * @property {"popup" | "dialog" | "window"} kind
 * @property {number} [width]
 * @property {number} [height]
 * @property {Record<string, unknown>} [props]
 */

/**
 * @typedef {object} Host
 * @property {() => readonly HostSpace[]} spaces
 * @property {() => readonly HostPane[]} panes
 * @property {() => readonly MachineLayout[]} machines
 * @property {() => readonly AgentFacts[]} agents
 * @property {() => readonly unknown[]} terminals every core terminal; parsed by core/terminals.js
 * @property {() => { tab: string, agent: string | null } | null} focused
 * @property {() => unknown} layout the shown layout's tree
 * @property {() => Theme} theme
 * @property {() => number} zoom the window's zoom, 1 at 100%
 * @property {() => { platform: "linux" | "macos" | "windows", active: boolean } | null} window null when there is no window (a check)
 * @property {(name: string, args?: Record<string, unknown>) => void} run an app command; throws when refused
 * @property {(command: string, args: string[], options?: { cwd?: string, on?: string | null, timeout?: number }) => Promise<ExecResult>} exec
 *   a program with the user's environment; rejects when it cannot start or the machine cannot be reached
 * @property {(args: string[]) => Promise<ExecResult>} hc herdr-core's command line
 * @property {(key: string) => unknown} shared a value every mod can see
 * @property {(key: string, value: unknown) => void} setShared
 * @property {(key: string) => string | null} recall a value this mod kept on this machine (localStorage)
 * @property {(key: string, value: string) => void} keep
 * @property {() => number} now epoch milliseconds
 * @property {() => Record<string, unknown>} props what the layout gave this copy
 * @property {() => string} appHome the app's folder
 * @property {(path: string) => Promise<string | null>} readText a text file, or null when absent
 * @property {(spec: OverlaySpec) => string} openOverlay returns its id
 * @property {() => Promise<string>} nextCommand waits for the next `tsukimori-sidebar.<command>`
 * @property {() => boolean} checking true while `herdr-app check` loads the mod, which runs init for real
 * @property {(message: string) => void} warn a line in the app's log, never shown to the person
 * @property {(path: string) => FolderWatch} watchFolder resolves when anything under the folder changes
 * @property {(addresses: string[]) => void} setAgentOrder the order next-agent follows
 * @property {() => boolean} updateReady an app update is waiting for a restart
 */

/**
 * @typedef {object} Runner starts work that outlives the call, and says when something changed
 * @property {(task: () => Promise<void>) => void} spawn runs the task; the view redraws when it ends
 * @property {() => void} notify
 */

export {};
