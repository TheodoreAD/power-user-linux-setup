// The shapes of what the data service answers (flows/service.js), and of what the views pass between them. Types only:
// every other file here imports them as `import("./types.js").Turn`, and nothing imports this at run
// time.

/** The panel's colours: `theme()` from Herdr, a `#rrggbb` string for each name. */
/** @typedef {Record<string, import("herdr").HexColour>} Theme */

/** A coloured piece of a command or pattern: its role (`cmd`, `flag`, `str`, `rx`, ...) and its text. */
/** @typedef {[role: string, text: string]} Piece */

/** Token counts, as `tokenCounts()` in core/present.js makes them. */
/** @typedef {{ in: number, write: number, read: number, out: number }} Tokens */

/** What a tool call was about: the kind picks its icon, its colour and its section of the tree. */
/** @typedef {"shell" | "edit" | "read" | "search" | "web" | "agent" | "ask" | "other"} Kind */

/**
 * One tool call of a turn.
 * @typedef {object} Call
 * @property {string} id
 * @property {string} tool
 * @property {Kind} kind
 * @property {string} label One line that says what the call was about.
 * @property {boolean} failed
 * @property {boolean} done
 * @property {string} [desc] A shell command's description.
 * @property {string} [program] A shell command's first program.
 * @property {string[]} [runs] The languages of a shell command's scripts.
 * @property {Piece[]} [spans] A search pattern's pieces.
 * @property {AgentRun} [agent] A subagent's own run.
 */

/**
 * What a subagent did.
 * @typedef {object} AgentRun
 * @property {string} type
 * @property {string} model
 * @property {number | null} seconds
 * @property {Tokens} tokens
 * @property {Call[]} calls The newest of its calls.
 * @property {number} earlier How many calls came before those.
 */

/**
 * A file a turn changed, with its lines summed.
 * @typedef {object} FileChange
 * @property {string} path
 * @property {number} added
 * @property {number} removed
 * @property {string[]} calls The ids of the calls that changed it.
 */

/**
 * One prompt and what came of it.
 * @typedef {object} Turn
 * @property {string | number} id
 * @property {number | null} start Epoch seconds.
 * @property {number | null} seconds
 * @property {string} prompt
 * @property {string} full
 * @property {Call[]} calls
 * @property {FileChange[]} files
 * @property {string} reply
 * @property {{ at: number | null, text: string }[]} earlier Replies before the last, newest first.
 * @property {Tokens} tokens
 * @property {Tokens} agent_tokens
 * @property {number} usd
 */

/** @typedef {{ used: number, resets: number }} Limit */

/**
 * What the status line shows. Each field is there only when it is known.
 * @typedef {object} Facts
 * @property {string} [model]
 * @property {string} [effort]
 * @property {number} [context]
 * @property {number | null} [context_used]
 * @property {number | null} [cache_expires] Epoch seconds.
 * @property {number} [usd]
 * @property {boolean} [usd_estimated]
 * @property {number | null} [seconds]
 * @property {number | null} [api_seconds]
 * @property {boolean} [fast]
 * @property {{ five_hour?: Limit, seven_day?: Limit }} [limits]
 * @property {string} [branch]
 * @property {number} [ahead]
 * @property {number} [behind]
 * @property {number} [dirty]
 * @property {number} [added]
 * @property {number} [removed]
 * @property {string} [python]
 * @property {string} [node]
 * @property {string} [rust]
 * @property {string} [go]
 */

/**
 * The service's `session` answer. An unchanged session is its `stamp` alone, with the rest of what
 * the panel already holds kept.
 * @typedef {object} SessionData
 * @property {string} session
 * @property {string | null} status
 * @property {string} stamp
 * @property {Facts} facts
 * @property {boolean} [unchanged]
 * @property {string} cwd
 * @property {string | null} title
 * @property {number} prompts
 * @property {Tokens} tokens
 * @property {number} usd
 * @property {{ commands: number, subagents: number, files: number, calls: number }} totals
 * @property {Turn[]} turns Newest first.
 */

/** One step of a command: `op` joins it to the one before, each word is a list of pieces. */
/** @typedef {{ depth: number, indent: number, op: string, words: Piece[][] }} ScriptStep */

/**
 * A script or commit message inside a command, as a block of its own.
 * @typedef {object} ScriptBlock
 * @property {number} depth
 * @property {number} indent
 * @property {string} body
 * @property {number} cut Lines left out.
 * @property {Piece[][]} spans The body's rows, as pieces.
 * @property {string} style
 * @property {string} lang
 */

/** @typedef {ScriptStep | ScriptBlock} ScriptLine */

/** An edit's row: `+`, `-`, a space for context or `@` between hunks, and the line. */
/** @typedef {[sign: string, text: string]} DiffRow */

/**
 * A call in full, from the service's `call` answer.
 * @typedef {object} CallDetail
 * @property {string} id
 * @property {string} tool
 * @property {Kind} kind
 * @property {string} input
 * @property {string} output
 * @property {number} lines
 * @property {boolean} failed
 * @property {boolean} done
 * @property {ScriptLine[]} [script]
 * @property {DiffRow[]} [diff]
 */

/** What the panel holds of a call it has read, or why it has not: `{}` while reading. */
/** @typedef {{ data?: CallDetail, message?: string }} Detail */

/**
 * An open plan.
 * @typedef {object} Plan
 * @property {string} path
 * @property {string} file
 * @property {string} title
 * @property {string} status
 * @property {string | null} created
 * @property {string | null} updated
 * @property {string | null} where
 * @property {number} questions
 * @property {string[]} open_questions
 */

/** A plan that is done. */
/** @typedef {{ file: string, title: string, status: string, finished: string | null }} FinishedPlan */

/** @typedef {{ counts: Record<string, number>, plans: Plan[], finished?: FinishedPlan[] }} Plans */

/**
 * What `answer()` makes of the service's reply: its data, or the words for why there is none.
 * @template T
 * @typedef {{ data?: T, message?: string }} Answer
 */

export {};
