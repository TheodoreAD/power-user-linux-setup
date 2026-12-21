// The command lines the mod asks the operating system to run, as strings. The Windows ones and the
// Linux ones were also run for real (a PowerShell 5.1 and a WSL Ubuntu) against synthetic files when
// they were written; the macOS ones were not run anywhere, which is why they are asserted here at all.
import assert from "node:assert/strict";
import test from "node:test";
import {
  asciiJson,
  makeDirCommand,
  parseRpcReplies,
  removeFilesCommand,
  rpcCommand,
} from "../../../config/herdr-app/mods/herdr-sessions/core/action-commands.js";
import {
  listFilesCommand,
  listJsonlCommand,
  listTreeCommand,
  osFamily,
  parseListing,
  parseStat,
  parseTree,
  processTableCommand,
  readFromCommand,
  statCommand,
} from "../../../config/herdr-app/mods/herdr-sessions/shared/os-commands.js";

const WINDOWS_PREFIX = ["-NoProfile", "-NonInteractive", "-Command"];

/** @param {{ command: string, args: string[] }} line @returns {string} the script a Windows command runs */
function script(line) {
  assert.equal(line.command, "powershell.exe");
  assert.deepEqual(line.args.slice(0, 3), WINDOWS_PREFIX);
  assert.equal(line.args.length, 4);
  return line.args[3] ?? "";
}

test("platform names map to three families", () => {
  assert.deepEqual(["win32", "windows", "darwin", "macos", "linux", "freebsd"].map(osFamily), [
    "windows",
    "windows",
    "macos",
    "macos",
    "linux",
    "linux",
  ]);
});

test("a path with a quote is doubled in every Windows script and never ends the string early", () => {
  const path = "C:/Users/me/it's here/a.jsonl";
  const quoted = "'C:\\Users\\me\\it''s here\\a.jsonl'";
  assert.ok(script(statCommand("win32", path)).includes(quoted));
  assert.ok(script(readFromCommand("win32", path, 0, 10)).includes(quoted));
  assert.ok(script(listJsonlCommand("win32", "C:/Users/me/it's here")).includes("'C:\\Users\\me\\it''s here'"));
});

// The request lines of rpcCommand are JSON, which has double quotes; they were run through a real `hc` instead.
test("every other Windows script uses single quotes only, so the one -Command argument survives a command line", () => {
  const lines = [
    statCommand("win32", "C:/a b/c"),
    listJsonlCommand("win32", "C:/a b"),
    readFromCommand("win32", "C:/a b/c", 5, 7),
    processTableCommand("win32"),
    makeDirCommand("win32", "C:/a b"),
    removeFilesCommand("win32", ["C:/a b/c"]),
  ];
  for (const line of lines) assert.ok(!script(line).includes('"'), script(line));
});

test("a Windows script that prints a name sets UTF-8 output first", () => {
  for (const line of [listJsonlCommand("win32", "C:/x"), processTableCommand("win32")]) {
    assert.ok(script(line).startsWith("[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false);"));
  }
});

test("a Windows read opens the file shared with writers, seeks, and loops until it has the bytes", () => {
  const text = script(readFromCommand("win32", "C:/x/y.jsonl", 1234, 4096));
  assert.ok(text.includes("'ReadWrite,Delete'"));
  assert.ok(text.includes("Seek(1234,'Begin')"));
  assert.ok(text.includes("byte[] 4096"));
  assert.ok(text.includes("while($n -lt 4096)"));
});

test("a Windows stat says 'missing' rather than the 1601 date of a missing file", () => {
  assert.ok(script(statCommand("win32", "C:/x")).includes("$i.Exists"));
  assert.equal(parseStat("missing"), undefined);
});

test("Linux and macOS read with tail and head, the offset one-based for tail", () => {
  const line = readFromCommand("linux", "/home/me/a b.jsonl", 100, 50);
  assert.equal(line.command, "sh");
  assert.deepEqual(line.args.slice(2), ["sh", "101", "/home/me/a b.jsonl", "50"]);
  assert.deepEqual(readFromCommand("darwin", "/p", 0, 1).args.slice(3), ["1", "/p", "1"]);
});

test("a path reaches a POSIX script as an argument and is never part of the script", () => {
  const evil = "/tmp/$(touch pwned); `x` '\"";
  for (const platform of ["linux", "darwin"]) {
    for (const line of [
      readFromCommand(platform, evil, 0, 1),
      listJsonlCommand(platform, evil),
      makeDirCommand(platform, evil),
      removeFilesCommand(platform, [evil]),
    ]) {
      assert.ok(!(line.args[1] ?? "").includes("pwned"), JSON.stringify(line));
      assert.ok(line.args.includes(evil), JSON.stringify(line));
    }
  }
});

test("stat differs by system and the answers are read the same way", () => {
  assert.deepEqual(statCommand("linux", "/p").args, ["-c", "%.3Y %s", "/p"]);
  assert.deepEqual(statCommand("darwin", "/p").args, ["-f", "%m %z", "/p"]);
  assert.deepEqual(parseStat("1796119200.250 37\n"), { mtimeMs: 1_796_119_200_250, size: 37 });
  assert.deepEqual(parseStat("1796119200 37"), { mtimeMs: 1_796_119_200_000, size: 37 });
  assert.deepEqual(parseStat("1796119200250 37"), { mtimeMs: 1_796_119_200_250, size: 37 });
  assert.equal(parseStat(""), undefined);
  assert.equal(parseStat("stat: cannot stat"), undefined);
});

test("a listing is read line by line, names with spaces kept, other lines skipped", () => {
  const text = "1797817188.136 2 b b.jsonl\r\n1796119200250 37 a.jsonl\nnot a line\n\n";
  assert.deepEqual(parseListing(text), [
    { mtimeMs: 1_797_817_188_136, size: 2, name: "b b.jsonl" },
    { mtimeMs: 1_796_119_200_250, size: 37, name: "a.jsonl" },
  ]);
  assert.deepEqual(parseListing(""), []);
});

test("the process table is asked for with the boot time first, on every system", () => {
  assert.ok(script(processTableCommand("win32")).includes("'boot '+"));
  assert.ok((processTableCommand("linux").args[1] ?? "").includes("/proc/stat"));
  assert.ok((processTableCommand("darwin").args[1] ?? "").includes("kern.boottime"));
});

test("requests are numbered from 0 and written as ASCII, an emoji as the two escapes JSON uses", () => {
  const line = rpcCommand("linux", [
    { method: "doc.get", params: { name: "é😀" } },
    { method: "terminal.list", params: {} },
  ]);
  assert.equal(line.command, "sh");
  assert.deepEqual(line.args.slice(2), [
    "sh",
    '{"jsonrpc":"2.0","id":0,"method":"doc.get","params":{"name":"\\u00e9\\ud83d\\ude00"}}',
    '{"jsonrpc":"2.0","id":1,"method":"terminal.list","params":{}}',
  ]);
  assert.equal(asciiJson("é😀"), '"\\u00e9\\ud83d\\ude00"');
});

test("on Windows a first empty line takes the byte order mark PowerShell 5.1 puts before its pipe", () => {
  const text = script(rpcCommand("win32", [{ method: "doc.get", params: {} }]));
  assert.ok(text.includes("@('','{"));
  assert.ok(text.endsWith("| hc connect --json"));
});

test("replies are matched by id, and a reply with no id (the one a stray first line gets) is skipped", () => {
  const text = [
    '{"jsonrpc":"2.0","id":null,"error":{"code":-32700}}',
    '{"jsonrpc":"2.0","id":1,"result":{"terminals":[]}}',
    "",
    '{"jsonrpc":"2.0","id":0,"result":{"value":7}}',
  ].join("\r\n");
  assert.deepEqual(parseRpcReplies(text, [{ method: "a" }, { method: "b" }]), [{ value: 7 }, { terminals: [] }]);
});

test("a missing reply or an error reply is an error naming the method", () => {
  assert.throws(() => parseRpcReplies("", [{ method: "doc.get" }]), /doc\.get/u);
  assert.throws(
    () => parseRpcReplies('{"id":0,"error":{"message":"no"}}', [{ method: "terminal.read" }]),
    /terminal\.read.*no/u,
  );
});

test("a file that is already gone is not an error when removing", () => {
  assert.deepEqual(removeFilesCommand("linux", ["/a", "/b"]), { command: "rm", args: ["-f", "--", "/a", "/b"] });
  assert.ok(script(removeFilesCommand("win32", ["C:/a"])).includes("-ErrorAction SilentlyContinue"));
});

test("a listing by extension is the listing of transcripts with another extension in it", () => {
  for (const platform of ["linux", "macos", "win32"]) {
    assert.deepEqual(listFilesCommand(platform, "/d", "jsonl"), listJsonlCommand(platform, "/d"));
  }
  assert.ok(listFilesCommand("linux", "/d", "json").args[1]?.includes("set -- *.json;"));
  assert.ok(script(listFilesCommand("win32", "C:/d", "json")).includes("-Filter *.json "));
});

test("a Windows listing keeps only files whose extension is exactly the one asked for", () => {
  // PowerShell 5.1 matches `*.jsonl` against 8.3 short names too and also returned every `.meta.json`
  // beside the transcripts, which made the session panel launch PowerShell for each one on every poll.
  const flat = script(listFilesCommand("win32", "C:/d", "jsonl"));
  assert.ok(flat.includes("-Filter *.jsonl -File | Where-Object { $_.Extension -ieq '.jsonl' } | Sort-Object"));
  const tree = script(listTreeCommand("win32", "C:/d"));
  assert.ok(tree.includes("-Include *.jsonl | Where-Object { $_.Extension -ieq '.jsonl' } | ForEach-Object"));
  assert.ok(script(listFilesCommand("win32", "C:/d", "json")).includes("$_.Extension -ieq '.json' }"));
});

test("a tree listing walks the folder, takes its path as an argument and prints paths relative to it", () => {
  const linux = listTreeCommand("linux", "/home/me/.claude/projects/p/s1/subagents");
  assert.equal(linux.command, "sh");
  assert.ok(linux.args[1]?.includes("find . -type f -name '*.jsonl'"));
  assert.equal(linux.args[3], "/home/me/.claude/projects/p/s1/subagents");
  assert.ok(listTreeCommand("macos", "/d").args[1]?.includes("stat -f"));
  const windows = script(listTreeCommand("win32", "C:/d/it's/"));
  assert.ok(windows.includes("'C:\\d\\it''s'"), "the folder is quoted and has no trailing backslash");
  assert.ok(windows.includes("-Recurse") && windows.includes("Replace('\\','/')"));
  assert.ok(windows.startsWith("[Console]::OutputEncoding"));
});

test("a tree listing is read like a listing, with the leading ./ of find taken off", () => {
  assert.deepEqual(parseTree("1766000000.500 12 ./agent-a.jsonl\n1766000001.000 7 ./deep/er/agent b.jsonl\nnoise\n"), [
    { mtimeMs: 1766000000500, size: 12, name: "agent-a.jsonl" },
    { mtimeMs: 1766000001000, size: 7, name: "deep/er/agent b.jsonl" },
  ]);
  assert.deepEqual(parseTree("1766000000123 5 sub/x.jsonl"), [{ mtimeMs: 1766000000123, size: 5, name: "sub/x.jsonl" }]);
});