// The command lines this mod asks the operating system to run, because the mod itself has no `stat`,
// no read from an offset, no process table and no way to feed a program its standard input. Each
// builder returns `{ command, args }` for the host's `exec`; each parser reads what it printed. They
// are pure, so the lines are tested as strings; the Windows ones were measured through a real mod
// (plans/2026-12-21-herdr-helpers-javascript-port.md, "Probe results") and the Linux ones in WSL.
//
// Windows uses the PowerShell 5.1 that every Windows 11 has (`powershell.exe`), not `pwsh` (a user's
// install, and slower to start) and not Git's `usr/bin` tools (only there when Git's folder is on
// the PATH). Rules every Windows script here follows, each one a trap the probes fell into:
//   - single quotes only, a `'` in a path doubled, because the script is one `-Command` argument;
//   - `[Console]::OutputEncoding` set to UTF-8 (no BOM) before anything that prints a name, or an
//     accented name comes back as U+FFFD (raw byte streams are unaffected);
//   - a file is tested with `Exists` before its times are read, or a missing one answers the 1601 epoch
//     with exit 0;
//   - a file is opened with share mode `ReadWrite,Delete`, or one a program is writing cannot be read.

import { isRecord } from "./json.js";

/** @typedef {{ command: string, args: string[] }} CommandLine */

const POWERSHELL = "powershell.exe";
const POWERSHELL_FLAGS = ["-NoProfile", "-NonInteractive", "-Command"];
const UTF8_OUT = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);";

/**
 * @param {string} platform
 * @returns {"windows" | "macos" | "linux"}
 */
export function osFamily(platform) {
  if (platform === "win32" || platform === "windows") return "windows";
  if (platform === "darwin" || platform === "macos") return "macos";
  return "linux";
}

/**
 * @param {string} script
 * @returns {CommandLine}
 */
function powershell(script) {
  return { command: POWERSHELL, args: [...POWERSHELL_FLAGS, script] };
}

/**
 * A PowerShell single-quoted string holding `text`.
 * @param {string} text
 * @returns {string}
 */
function psQuote(text) {
  return `'${text.replaceAll("'", "''")}'`;
}

/**
 * @param {string} path
 * @returns {string} the path with the separators Windows APIs expect
 */
function winPath(path) {
  return path.replaceAll("/", "\\");
}

/**
 * Where a file is, how big and when it changed.
 * @param {string} platform
 * @param {string} path
 * @returns {CommandLine}
 */
export function statCommand(platform, path) {
  switch (osFamily(platform)) {
    case "windows":
      return powershell(
        `$i=[IO.FileInfo]${psQuote(winPath(path))};if($i.Exists){[Console]::Out.Write(([DateTimeOffset]$i.LastWriteTimeUtc).ToUnixTimeMilliseconds().ToString()+' '+$i.Length)}else{[Console]::Out.Write('missing')}`,
      );
    case "macos":
      return { command: "stat", args: ["-f", "%m %z", path] };
    default:
      return { command: "stat", args: ["-c", "%.3Y %s", path] };
  }
}

/**
 * @param {string} text what `statCommand` printed
 * @returns {{ mtimeMs: number, size: number } | undefined} undefined when the file is missing
 */
export function parseStat(text) {
  const match = /^(\d+(?:\.\d+)?)\s+(\d+)\s*$/u.exec(text);
  if (!match) return undefined;
  const modified = Number(match[1]);
  // A Windows answer is whole milliseconds; a Unix one is seconds, with milliseconds where `stat` has them.
  return {
    mtimeMs: match[1]?.includes(".") || modified < 1e11 ? Math.round(modified * 1000) : modified,
    size: Number(match[2]),
  };
}

/**
 * The `*.jsonl` files of a folder, newest first, one `modified-ms size name` per line.
 * @param {string} platform
 * @param {string} dir
 * @returns {CommandLine}
 */
export function listJsonlCommand(platform, dir) {
  switch (osFamily(platform)) {
    case "windows":
      return powershell(
        `${UTF8_OUT}Get-ChildItem -LiteralPath ${psQuote(winPath(dir))} -Filter *.jsonl -File | Sort-Object LastWriteTimeUtc -Descending | ForEach-Object { '{0} {1} {2}' -f ([DateTimeOffset]$_.LastWriteTimeUtc).ToUnixTimeMilliseconds(), $_.Length, $_.Name }`,
      );
    case "macos":
      return {
        command: "sh",
        args: [
          "-c",
          `cd "$1" 2>/dev/null || exit 0; set -- *.jsonl; [ -e "$1" ] || exit 0; stat -f '%m %z %N' -- "$@" | sort -rn`,
          "sh",
          dir,
        ],
      };
    default:
      return {
        command: "sh",
        args: [
          "-c",
          `cd "$1" 2>/dev/null || exit 0; set -- *.jsonl; [ -e "$1" ] || exit 0; stat -c '%.3Y %s %n' -- "$@" | sort -rn`,
          "sh",
          dir,
        ],
      };
  }
}

/**
 * @param {string} text what `listJsonlCommand` printed
 * @returns {{ mtimeMs: number, size: number, name: string }[]}
 */
export function parseListing(text) {
  /** @type {{ mtimeMs: number, size: number, name: string }[]} */
  const files = [];
  for (const line of text.split(/\r?\n/u)) {
    const match = /^(\d+(?:\.\d+)?) (\d+) (.+)$/u.exec(line);
    if (!match) continue;
    const stat = parseStat(`${match[1]} ${match[2]}`);
    if (stat) files.push({ ...stat, name: match[3] ?? "" });
  }
  return files;
}

/**
 * At most `count` bytes of a file from byte `offset`, raw. The file may be open in another program.
 * @param {string} platform
 * @param {string} path
 * @param {number} offset
 * @param {number} count
 * @returns {CommandLine}
 */
export function readFromCommand(platform, path, offset, count) {
  if (osFamily(platform) === "windows") {
    return powershell(
      `$f=[IO.File]::Open(${psQuote(winPath(path))},'Open','Read','ReadWrite,Delete');try{[void]$f.Seek(${offset},'Begin');$b=New-Object byte[] ${count};$n=0;while($n -lt ${count}){$r=$f.Read($b,$n,${count}-$n);if($r -le 0){break};$n+=$r};$o=[Console]::OpenStandardOutput();$o.Write($b,0,$n);$o.Flush()}finally{$f.Dispose()}`,
    );
  }
  return {
    command: "sh",
    args: [
      "-c",
      `[ -r "$2" ] || exit 2; tail -c +"$1" "$2" | head -c "$3"`,
      "sh",
      String(offset + 1),
      path,
      String(count),
    ],
  };
}

/**
 * Every running process and its parent, `pid ppid` per line, and the machine's boot time as a line
 * `boot <epoch milliseconds>` before them.
 * @param {string} platform
 * @returns {CommandLine}
 */
export function processTableCommand(platform) {
  if (osFamily(platform) === "windows") {
    return powershell(
      `${UTF8_OUT}'boot '+([DateTimeOffset](Get-CimInstance Win32_OperatingSystem).LastBootUpTime).ToUnixTimeMilliseconds();Get-CimInstance -ClassName Win32_Process -Property ProcessId,ParentProcessId | ForEach-Object { '{0} {1}' -f $_.ProcessId, $_.ParentProcessId }`,
    );
  }
  return {
    command: "sh",
    args: [
      "-c",
      `b=$(awk '/^btime/{print $2}' /proc/stat 2>/dev/null); [ -n "$b" ] || b=$(sysctl -n kern.boottime 2>/dev/null | sed -n 's/.*sec = \\([0-9]*\\).*/\\1/p'); [ -z "$b" ] || echo "boot $((b*1000))"; ps -axo pid=,ppid=`,
    ],
  };
}

/**
 * `hc connect --json` fed one JSON-RPC request per line. `exec` has no standard input, so a shell
 * pipes the requests in. Non-ASCII is escaped, because Windows PowerShell 5.1 pipes text to a program
 * in the OEM code page.
 * @param {string} platform
 * @param {readonly { method: string, params: Record<string, unknown> }[]} requests
 * @returns {CommandLine}
 */
export function rpcCommand(platform, requests) {
  const lines = requests.map((request, id) =>
    asciiJson({ jsonrpc: "2.0", id, method: request.method, params: request.params }),
  );
  if (osFamily(platform) === "windows") {
    // Windows PowerShell 5.1 starts what it pipes with a UTF-8 byte order mark whatever `$OutputEncoding`
    // says (measured on this machine), and `hc` answers a first line that begins with one with a parse
    // error. A first, empty line takes that mark; its reply has no id, and parseRpcReplies skips it.
    return powershell(`${UTF8_OUT}@(${["", ...lines].map(psQuote).join(",")}) | hc connect --json`);
  }
  return { command: "sh", args: ["-c", `printf '%s\\n' "$@" | hc connect --json`, "sh", ...lines] };
}

/**
 * JSON with every character above U+007E written as an escape.
 * @param {unknown} value
 * @returns {string}
 */
export function asciiJson(value) {
  // Without the `u` flag, so an emoji is matched as the two UTF-16 units JSON escapes it as.
  return JSON.stringify(value).replace(
    /[^\u0020-\u007e]/g,
    (ch) => `\\u${ch.charCodeAt(0).toString(16).padStart(4, "0")}`,
  );
}

/**
 * The replies `hc connect` printed, matched to the requests by id.
 * @param {string} text
 * @param {readonly { method: string }[]} requests
 * @returns {unknown[]} each request's result, in order
 * @throws {Error} when a reply is missing or carries an error
 */
export function parseRpcReplies(text, requests) {
  /** @type {Map<number, { error?: unknown, result?: unknown }>} */
  const replies = new Map();
  for (const line of text.split(/\r?\n/u)) {
    if (line.trim() === "") continue;
    /** @type {unknown} */
    let reply;
    try {
      reply = JSON.parse(line);
    } catch (error) {
      if (error instanceof SyntaxError) continue; // a line that is not a reply
      throw error;
    }
    if (isRecord(reply) && typeof reply.id === "number") {
      replies.set(reply.id, { error: reply.error, result: reply.result });
    }
  }
  return requests.map((request, id) => {
    const reply = replies.get(id);
    if (reply === undefined || reply.error !== undefined) {
      throw new Error(`hc ${request.method} failed: ${JSON.stringify(reply?.error ?? null)}`);
    }
    return reply.result;
  });
}

/**
 * Creates a folder and its parents.
 * @param {string} platform
 * @param {string} dir
 * @returns {CommandLine}
 */
export function makeDirCommand(platform, dir) {
  if (osFamily(platform) === "windows") {
    return powershell(`New-Item -ItemType Directory -Force -Path ${psQuote(winPath(dir))} | Out-Null`);
  }
  return { command: "mkdir", args: ["-p", "--", dir] };
}

/**
 * Deletes files, and says nothing about one that is already gone.
 * @param {string} platform
 * @param {readonly string[]} paths
 * @returns {CommandLine}
 */
export function removeFilesCommand(platform, paths) {
  if (osFamily(platform) === "windows") {
    return powershell(
      `Remove-Item -LiteralPath ${paths.map((p) => psQuote(winPath(p))).join(",")} -Force -ErrorAction SilentlyContinue`,
    );
  }
  return { command: "rm", args: ["-f", "--", ...paths] };
}
