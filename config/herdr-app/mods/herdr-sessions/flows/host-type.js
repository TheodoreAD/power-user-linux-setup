// What the flows (the commands this mod runs) ask of Herdr and the machine, as one contract. The real
// one is built in host.js, the only file that imports Herdr's own modules; a test builds a fake of the
// same shape. This file holds types and nothing else.

/** @import { OsHost, Run } from "../shared/os-types.js" */

/**
 * @typedef {object} OwnHost
 * @property {string} platform "windows", "win32", "macos", "darwin" or "linux"
 * @property {string} home the user's home directory, with `/` separators
 * @property {() => number} now epoch milliseconds
 * @property {(instant: number) => number} utcOffsetMinutes minutes east of UTC at that instant
 * @property {(ms: number) => Promise<void>} sleep
 * @property {Run} run
 * @property {(requests: readonly { method: string, params: Record<string, unknown> }[]) => Promise<unknown[]>} hcCall
 *   JSON-RPC to herdr-core: each request's result, in order; throws HostError on an error reply
 * @property {(terminal: string, text: string) => Promise<void>} hcSend
 *   pastes a line into a terminal and presses Enter; throws HostError
 * @property {(command: string, params: Record<string, unknown>) => Promise<Record<string, unknown>>} appDo
 *   a `herdr-app do` command and its JSON reply; throws HostError carrying herdr-app's own error
 * @property {(path: string) => Promise<string | null>} readText a text file of at most 1 MiB, or null if absent
 * @property {(path: string, text: string, expected: string | null) => Promise<void>} writeText
 *   writes only if the file still holds `expected` (null: it must not exist yet), atomically
 * @property {(path: string) => Promise<string[]>} listDir the names in a folder; none when it is absent
 * @property {(path: string) => Promise<boolean>} exists
 * @property {(dir: string) => Promise<void>} makeDir
 * @property {(paths: readonly string[]) => Promise<void>} removeFiles
 */

/** @typedef {OwnHost & OsHost} Host */

export {};
