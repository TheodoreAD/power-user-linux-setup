// Copy of shared/os-commands.js: edit the source, then run `inv herdr.sync-shared`

// The command lines the mods ask the operating system to run, because a mod itself has no `stat`,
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

/** @typedef {{ command: string, args: string[] }} CommandLine */

const POWERSHELL = "powershell.exe";
const POWERSHELL_FLAGS = ["-NoProfile", "-NonInteractive", "-Command"];
export const UTF8_OUT = "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);";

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
export function powershell(script) {
  return { command: POWERSHELL, args: [...POWERSHELL_FLAGS, script] };
}

/**
 * A PowerShell single-quoted string holding `text`.
 * @param {string} text
 * @returns {string}
 */
export function psQuote(text) {
  return `'${text.replaceAll("'", "''")}'`;
}

/**
 * @param {string} path
 * @returns {string} the path with the separators Windows APIs expect
 */
export function winPath(path) {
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
 * A PowerShell pipeline stage that keeps only the files whose extension is exactly this one. Windows
 * PowerShell 5.1 matches `-Filter` and `-Include` wildcards against a file's short (8.3) name too, so
 * `*.jsonl` also returned every `.meta.json` beside the transcripts: 83 files for 41 of them, and a
 * PowerShell launched per poll for each extra one (measured 2026-12-21 in the running app, about 7 s).
 * @param {string} extension without the dot
 * @returns {string}
 */
function exactExtension(extension) {
  return `Where-Object { $_.Extension -ieq ${psQuote(`.${extension}`)} }`;
}

/**
 * The files of a folder that end in `.extension`, newest first, one `modified-ms size name` per line.
 * @param {string} platform
 * @param {string} dir
 * @param {string} extension without the dot
 * @returns {CommandLine}
 */
export function listFilesCommand(platform, dir, extension) {
  switch (osFamily(platform)) {
    case "windows":
      return powershell(
        `${UTF8_OUT}Get-ChildItem -LiteralPath ${psQuote(winPath(dir))} -Filter *.${extension} -File | ${exactExtension(extension)} | Sort-Object LastWriteTimeUtc -Descending | ForEach-Object { '{0} {1} {2}' -f ([DateTimeOffset]$_.LastWriteTimeUtc).ToUnixTimeMilliseconds(), $_.Length, $_.Name }`,
      );
    case "macos":
      return {
        command: "sh",
        args: [
          "-c",
          `cd "$1" 2>/dev/null || exit 0; set -- *.${extension}; [ -e "$1" ] || exit 0; stat -f '%m %z %N' -- "$@" | sort -rn`,
          "sh",
          dir,
        ],
      };
    default:
      return {
        command: "sh",
        args: [
          "-c",
          `cd "$1" 2>/dev/null || exit 0; set -- *.${extension}; [ -e "$1" ] || exit 0; stat -c '%.3Y %s %n' -- "$@" | sort -rn`,
          "sh",
          dir,
        ],
      };
  }
}

/**
 * The `*.jsonl` files of a folder, newest first, one `modified-ms size name` per line.
 * @param {string} platform
 * @param {string} dir
 * @returns {CommandLine}
 */
export function listJsonlCommand(platform, dir) {
  return listFilesCommand(platform, dir, "jsonl");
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
 * Every `*.jsonl` file anywhere under a folder, one `modified-ms size relative/path` per line, with `/`
 * in the path. No output when the folder is absent.
 * @param {string} platform
 * @param {string} dir
 * @returns {CommandLine}
 */
export function listTreeCommand(platform, dir) {
  switch (osFamily(platform)) {
    case "windows":
      return powershell(
        `${UTF8_OUT}$r=${psQuote(winPath(dir).replace(/\\+$/u, ""))};if(Test-Path -LiteralPath $r){Get-ChildItem -LiteralPath $r -Recurse -File -Include *.jsonl | ${exactExtension("jsonl")} | ForEach-Object { '{0} {1} {2}' -f ([DateTimeOffset]$_.LastWriteTimeUtc).ToUnixTimeMilliseconds(), $_.Length, $_.FullName.Substring($r.Length+1).Replace('\\','/') }}`,
      );
    case "macos":
      return {
        command: "sh",
        args: [
          "-c",
          `cd "$1" 2>/dev/null || exit 0; find . -type f -name '*.jsonl' -exec stat -f '%m %z %N' -- {} +`,
          "sh",
          dir,
        ],
      };
    default:
      return {
        command: "sh",
        args: [
          "-c",
          `cd "$1" 2>/dev/null || exit 0; find . -type f -name '*.jsonl' -exec stat -c '%.3Y %s %n' -- {} +`,
          "sh",
          dir,
        ],
      };
  }
}

/**
 * @param {string} text what `listTreeCommand` printed
 * @returns {{ mtimeMs: number, size: number, name: string }[]} the files, by path relative to the folder
 */
export function parseTree(text) {
  return parseListing(text).map((file) => ({ ...file, name: file.name.replace(/^\.\//u, "") }));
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
