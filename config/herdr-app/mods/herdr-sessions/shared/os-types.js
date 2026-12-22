// Copy of shared/os-types.js: edit the source, then run `inv herdr.sync-shared`

// The shapes the mods' Host contracts share: what running a program answers, and what the operating
// system can say of a file or of the machine's processes. Types and nothing else; each mod's own
// flows/host-type.js adds what only it asks of Herdr.

/** @import { HcFileAnswer } from "./hc-file.js" */

/**
 * @typedef {object} ExecResult
 * @property {number} code
 * @property {string} stdout
 * @property {string} stderr
 */

/**
 * @typedef {object} FileStat
 * @property {number} mtimeMs when the file last changed, epoch milliseconds
 * @property {number} size bytes
 */

/**
 * @typedef {object} ProcessTable
 * @property {Map<number, number>} parents each running process id and its parent's
 * @property {Map<number, string>} attached each running `claude attach` and the background session's id
 * @property {number} bootMs when the machine started, epoch milliseconds
 */

/**
 * @typedef {(command: string, args: string[], options?: { cwd?: string, timeout?: number }) => Promise<ExecResult>} Run
 *   a program with the user's environment and a deadline; rejects when it cannot start
 */

/**
 * What the operating system answers, through a program run for the purpose.
 * @typedef {object} OsHost
 * @property {(path: string) => Promise<FileStat | undefined>} statFile undefined when the file is missing
 * @property {(path: string, offset: number, count: number) => Promise<string>} readFrom
 *   at most `count` bytes from byte `offset`, as text
 * @property {(path: string, fromLine: number) => Promise<HcFileAnswer>} readLines herdr-core's own reader:
 *   the file's line count and the text from line `fromLine` (from 1), with no program of ours launched
 *   (`hc file read`, see hc-file.js). It refuses a file over 64 MB (`too-big`), which then goes through
 *   `readFrom`.
 * @property {() => Promise<ProcessTable>} processTable
 */

export {};
