// What the flows ask of Herdr and the machine, as one contract. The real one is built in host.js, the
// only file of this mod that imports Herdr's own modules; a test builds a fake of the same shape. This
// file holds types and nothing else.

/** @import { OsHost, Run } from "../shared/os-types.js" */

/**
 * @typedef {object} OwnHost
 * @property {string} platform "windows", "win32", "macos", "darwin" or "linux"
 * @property {string} home the user's home directory, with `/` separators
 * @property {() => number} now epoch milliseconds
 * @property {(instant: number) => number} utcOffsetMinutes minutes east of UTC at that instant
 * @property {() => Promise<void>} pause starts a new slice of script time: Herdr's engine stops a script
 *   that runs for about half a second without a host call or timer in between, and a promise that is
 *   already settled does not count, so long work calls this every few tens of milliseconds
 * @property {Run} run
 * @property {(path: string) => Promise<string | null>} readText a text file of at most 1 MiB, or null if absent
 * @property {(path: string) => Promise<string[]>} listDir the names in a folder; none when it is absent
 * @property {(path: string) => Promise<boolean>} exists
 * @property {(name: string) => Promise<string | null>} readCache a file of this mod's own folder under the
 *   app's data folder, which a run keeps for the next; null when there is none
 * @property {(name: string, text: string) => Promise<void>} writeCache
 */

/** @typedef {OwnHost & OsHost} Host */

export {};
