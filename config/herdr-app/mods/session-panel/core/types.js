// The shapes the data layer passes around. They are the shapes the Python helper's dicts had, key for
// key, because the view (views/types.js) reads them and a cache written by an earlier run holds them.
// Types and nothing else.

/** @typedef {Record<string, unknown>} Json */

/**
 * What a model call used: tokens by kind, and what that costs at list prices.
 * @typedef {object} Tokens
 * @property {number} in input that was not cached
 * @property {number} write cache writes
 * @property {number} read cache reads
 * @property {number} out output
 * @property {number} usd
 */

/**
 * One tool call of a turn.
 * @typedef {object} Call
 * @property {string} id
 * @property {string} tool
 * @property {string} kind
 * @property {string} label
 * @property {boolean} failed
 * @property {boolean} done
 * @property {string} [desc]
 * @property {string} [program]
 * @property {string[]} [runs]
 * @property {unknown[]} [spans]
 * @property {number} [added]
 * @property {number} [removed]
 */

/**
 * A reply before the last one of a turn.
 * @typedef {object} EarlierReply
 * @property {number | null} at
 * @property {string} text
 */

/**
 * @typedef {object} Turn
 * @property {unknown} id what the panel keys the turn by: a record's `uuid` or `promptId`, else its place
 * @property {number | null} start seconds since 1970
 * @property {number | null} end
 * @property {string} prompt
 * @property {string} full
 * @property {Call[]} calls
 * @property {string} reply
 * @property {number | null} replied
 * @property {EarlierReply[]} earlier oldest first
 * @property {Tokens} tokens
 * @property {Tokens} agent_tokens from a transcript that keeps its subagents' records inline
 */

/**
 * The newest model call of the session itself.
 * @typedef {object} LastCall
 * @property {number | null} at
 * @property {string} model
 * @property {string} effort
 * @property {number} context
 * @property {number} cache_seconds
 */

/**
 * Where a record sits in a transcript: its line (from 1) and the byte it starts at. A call is opened from
 * here, so the panel reads from this line and not from the top of a file that may be hundreds of megabytes.
 * @typedef {[line: number, offset: number]} CallAt
 */

/**
 * Where the lines of a read sit in the file: `lines[i]` is line `line + i` and starts at byte `offsets[i]`.
 * @typedef {object} Placed
 * @property {number} line
 * @property {readonly number[]} offsets
 */

/**
 * A subagent: how far its transcript was read and what it did.
 * @typedef {object} Agent
 * @property {number} offset bytes of its transcript that are in
 * @property {number} lines complete lines of it that are in
 * @property {boolean} big herdr-core refused the file as too large, so it is read by byte range
 * @property {number} quiet reads in a row that found nothing new
 * @property {Record<string, CallAt>} call_at where each of its tool calls is in its transcript
 * @property {Tokens} tokens
 * @property {number | null} start
 * @property {number | null} end
 * @property {string | null} call the tool use that started it
 * @property {string} type
 * @property {string} model
 * @property {boolean} ended
 * @property {boolean} running
 * @property {Call[]} calls
 * @property {Record<string, [number, number]>} tool_index
 * @property {{ at: CallAt | null, handed: boolean }} [report] where the newest of its report is, and whether it
 *   was handed back; missing when its transcript was not read from the first line
 */

/**
 * Where the result of a call will land: which turn, and which of its calls.
 * @typedef {Record<string, [number, number]>} ToolIndex
 */

/**
 * What marking a tool result needs: where calls are, and the turns that hold them.
 * @typedef {object} ResultSink
 * @property {ToolIndex} tool_index
 * @property {{ calls: Call[] }[]} turns
 */

/**
 * What was parsed of one transcript, and how far.
 * @typedef {object} SessionState
 * @property {number} version
 * @property {number} offset bytes of the transcript that are in
 * @property {number} lines complete lines of it that are in
 * @property {boolean} big herdr-core refused the file as too large, so it is read by byte range
 * @property {Record<string, CallAt>} call_at where each tool call is in the transcript
 * @property {Turn[]} turns
 * @property {ToolIndex} tool_index
 * @property {Record<string, string>} titles
 * @property {string | null} cwd
 * @property {Record<string, number>} counted message ids whose tokens are in
 * @property {LastCall | null} last
 * @property {Record<string, number>} agent_calls tool use id of a subagent call to the turn that made it
 * @property {Record<string, Agent>} agents subagent transcript to what it did
 */

export {};
