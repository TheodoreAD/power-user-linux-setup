// What the toolbar asks of Herdr, as one contract. The real one is built in host.js, the only file that
// imports Herdr's own module; the flows and the views are handed a Host, so everything but host.js runs
// under Node in a test on a fake. This file holds types and nothing else.

/** @import { WindowInfo } from "../core/window-controls.js" */

/**
 * @typedef {object} SpaceInfo what the toolbar reads of a space
 * @property {string} id
 * @property {boolean} active the shown one
 * @property {string} folder where its new terminals start
 * @property {string | null} machine null for this computer
 * @property {readonly { id: string }[]} tabs
 */

/** @typedef {{ tab: string, cwd: string | null }} PaneInfo what the toolbar reads of a pane */

/**
 * @typedef {object} OverlaySpec a popup of this mod (the ⋮ menu), or a dialog when it has no place to open at
 * @property {string} mod
 * @property {"popup" | "dialog"} kind
 * @property {number} width
 * @property {number} height
 * @property {{ x: number, y: number }} [at] window pixels; the pointer's place when absent
 * @property {Record<string, unknown>} [props]
 */

/** @typedef {Record<string, `#${string}`>} Theme every colour of the theme, by name */

/**
 * @typedef {object} Host
 * @property {() => readonly SpaceInfo[]} spaces
 * @property {() => readonly PaneInfo[]} panes
 * @property {() => unknown} layout the shown layout's tree
 * @property {() => string} layoutName the shown layout's name, "default" when Herdr says none
 * @property {(name: string, args?: Record<string, unknown>) => void} run an app command; throws when refused
 * @property {(key: string) => unknown} shared a value every mod can see
 * @property {(key: string, value: unknown) => void} setShared
 * @property {(key: string) => string | null} recall a value this mod kept on this machine (localStorage)
 * @property {(key: string, value: string) => void} keep
 * @property {() => number} now epoch milliseconds
 * @property {() => WindowInfo | null} window null when there is no window (a check)
 * @property {() => number} zoom the window's zoom, 1 at 100%
 * @property {() => Theme} theme
 * @property {() => Record<string, unknown>} props what the layout, or the overlay, gave this copy
 * @property {() => string} appHome the app's folder
 * @property {(path: string) => Promise<string | null>} readText a text file, or null when absent
 * @property {(spec: OverlaySpec) => string} openOverlay returns its id
 * @property {(id: string) => void} closeOverlay
 * @property {(note: { title: string, body: string, level: "info" | "warning" | "error" }) => void} notify
 * @property {() => Promise<string>} nextCommand waits for the next `tsukimori-toolbar.<command>`
 * @property {() => boolean} checking true while `herdr-app check` loads the mod, which runs init for real
 * @property {(message: string) => void} warn a line in the app's log, never shown to the person
 */

export {};
