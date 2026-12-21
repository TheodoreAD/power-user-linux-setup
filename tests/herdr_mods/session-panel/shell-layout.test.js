// The shell-command helpers of the session panel (`core/shell-layout.js` and what it is built from).
// First the golden files written from `shell_layout.py` (since deleted, with its generator: the commit
// before the panel's switch has both), which the JavaScript must match case for case; then the behaviour the Python's own tests described, and the lexer's edge cases.
//
// Run under Node (V8); the mods run in QuickJS, so a pass here proves the logic and not the engine.

import assert from "node:assert/strict";
import { readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { fileURLToPath, pathToFileURL } from "node:url";

import { patternSpans } from "../../../config/herdr-app/mods/session-panel/core/search-patterns.js";
import { layout, runs } from "../../../config/herdr-app/mods/session-panel/core/shell-layout.js";
import { tokens } from "../../../config/herdr-app/mods/session-panel/core/shell-lexer.js";
import { split } from "../../../config/herdr-app/mods/session-panel/core/shell-splitter.js";

const here = fileURLToPath(new URL(".", import.meta.url));
const modRoot = fileURLToPath(new URL("../../../config/herdr-app/mods/session-panel/", import.meta.url));
const goldenDir = `${here}golden/`;

/**
 * One case of a golden file: a call of the exported function `fn` and what the Python answered.
 * `after` is the arguments once a function that changes them has run.
 * @typedef {{ name: string, fn: string, args: unknown[], expect: unknown, after?: unknown[] }} GoldenCase
 */

/**
 * What a call returns or leaves behind as JSON would carry it: `undefined` is `null` and a key that is
 * `undefined` is absent, as in the files the Python wrote.
 * @param {unknown} value
 */
const asJson = (value) => JSON.parse(JSON.stringify(value ?? null));

/**
 * Runs each case of a file and says which differ, the first few with their answers.
 * @param {Record<string, (...args: unknown[]) => unknown>} module
 * @param {GoldenCase[]} cases
 */
function runCases(module, cases) {
  /** @type {string[]} */
  const failures = [];
  for (const { name, fn, args, expect, after } of cases) {
    const call = module[fn];
    if (typeof call !== "function") {
      failures.push(`${name}: no export ${fn}`);
      continue;
    }
    try {
      const given = structuredClone(args);
      assert.deepStrictEqual(asJson(call(...given)), expect);
      if (after !== undefined) assert.deepStrictEqual(asJson(given), after);
    } catch (error) {
      failures.push(`${name}\n${error instanceof Error ? error.message.slice(0, 1500) : String(error)}`);
    }
  }
  return failures;
}

// One test per file: thirteen thousand registered tests would drown the report, and a failing case is
// named in the message.
// The files written from `shell_layout.py`; the others in the folder are `session_data.py`'s (session-data.test.js).
const shellFiles = new Set([
  "python-lexer.json",
  "script-blocks.json",
  "script-colours.json",
  "search-patterns.json",
  "shell-layout-extra.json",
  "shell-layout-fuzz.json",
  "shell-layout.json",
  "shell-lexer.json",
  "shell-painter.json",
  "shell-splitter.json",
]);
for (const file of readdirSync(goldenDir).filter((name) => shellFiles.has(name))) {
  const golden = JSON.parse(readFileSync(`${goldenDir}${file}`, "utf8"));
  test(`${file}: ${golden.cases.length} cases match shell_layout.py`, async () => {
    const module = await import(pathToFileURL(`${modRoot}${golden.module}`).href);
    const failures = runCases(module, golden.cases);
    assert.equal(failures.length, 0, `${failures.length} differ; the first:\n${failures.slice(0, 3).join("\n---\n")}`);
  });
}

// --- what the Python's own tests said, ported -------------------------------------------------

/**
 * Each line as its operator, depth and text; a block as `body`, its depth and its text.
 * @param {string} command
 * @param {boolean} [powershell]
 */
function read(command, powershell = true) {
  return layout(command, powershell).map((line) =>
    "body" in line
      ? ["body", line.depth, line.body]
      : [line.op, line.depth, line.words.map((word) => word.map(([, text]) => text).join("")).join(" ")],
  );
}

/**
 * Each step as its operator, column and text.
 * @param {string} command
 * @param {boolean} [powershell]
 */
function columns(command, powershell = true) {
  return layout(command, powershell)
    .filter((line) => "words" in line)
    .map((line) => [line.op, line.indent, line.words.map((word) => word.map(([, text]) => text).join("")).join(" ")]);
}

/**
 * The blocks of a laid out command.
 * @param {string} command
 * @param {boolean} [powershell]
 */
const blocks = (command, powershell = true) => layout(command, powershell).filter((line) => "body" in line);

/**
 * The words of a command that are drawn as regular expressions.
 * @param {string} command
 * @param {boolean} [powershell]
 */
function patternWords(command, powershell = true) {
  return layout(command, powershell)
    .flatMap((line) => ("words" in line ? line.words : []))
    .filter((word) => word.some(([role]) => role.startsWith("rx")))
    .map((word) => word.map(([, text]) => text).join(""));
}

test("each step of a chain is a line that names how it is joined", () => {
  assert.deepEqual(read("git add a && git commit; ls | head || echo no", false), [
    ["", 0, "git add a"],
    ["&&", 0, "git commit"],
    ["", 0, "ls"],
    ["|", 0, "head"],
    ["||", 0, "echo no"],
  ]);
});

test("an operator inside quotes or a short block does not split", () => {
  assert.deepEqual(read("Get-Process | Where-Object { $_.Name -match 'a|b;c' }"), [
    ["", 0, "Get-Process"],
    ["|", 0, "Where-Object { $_.Name -match 'a|b;c' }"],
  ]);
});

test("a block with steps of its own is indented", () => {
  assert.deepEqual(read("if ($code -eq 0) { git push; git log } else { $out }"), [
    ["", 0, "if ($code -eq 0) {"],
    ["", 1, "git push"],
    ["", 1, "git log"],
    ["", 0, "} else { $out }"],
  ]);
});

test("bash loops are indented without brackets", () => {
  const lines = read("for f in a b; do echo $f; done", false);
  assert.deepEqual(
    lines.map(([, depth, text]) => [depth, text]),
    [
      [0, "for f in a b"],
      [0, "do echo $f"],
      [0, "done"],
    ],
  );
});

test("a case keeps its patterns whole and indents each arm", () => {
  const lines = read("case $1 in\nstart|run) echo go ;;\n*) echo no; exit 1 ;;\nesac\necho after", false);
  assert.deepEqual(
    lines.map(([, depth, text]) => [depth, text]),
    [
      [0, "case $1 in"],
      [1, "start|run)"],
      [2, "echo go"],
      [1, "*)"],
      [2, "echo no"],
      [2, "exit 1"],
      [0, "esac"],
      [0, "echo after"],
    ],
  );
});

test("a heredoc goes under the command that opened it", () => {
  const command = "cat <<'EOF' | python3 - > out.txt && echo ok\nimport os\nprint(os.sep)\nEOF";
  assert.deepEqual(read(command, false), [
    ["", 0, "cat <<'EOF'"],
    ["body", 1, "import os\nprint(os.sep)"],
    ["|", 0, "python3 - > out.txt"],
    ["&&", 0, "echo ok"],
  ]);
  assert.equal(blocks(command, false)[0].lang, "python");
});

test("a here-string is a block in the language of what takes it", () => {
  const [block] = blocks("@'\nx = 1  # one\n'@ | Set-Content edit.py; python edit.py");
  assert.deepEqual([block.lang, block.style], ["python", "script"]);
  assert.deepEqual(
    block.spans[0].filter(([, text]) => text.trim()).map(([role]) => role),
    ["text", "text", "num", "comment"],
  );
});

test("a commit message is prose, not a script", () => {
  const [block] = blocks("git commit -m @'\nsubject\n\nimport nothing\n'@ -- a");
  assert.deepEqual([block.style, block.lang, block.body], ["message", "", "subject\n\nimport nothing"]);
});

test("an inline python program is one statement a line", () => {
  assert.deepEqual(read('python -c "import os; print(os.sep)"'), [
    ["", 0, 'python -c "…"'],
    ["body", 1, "import os\nprint(os.sep)"],
  ]);
});

test("a short inline shell program is still broken into its steps", () => {
  assert.deepEqual(read("wsl -e zsh -lic 'cd x && ls | tail'"), [
    ["", 0, "wsl -e zsh -lic '…'"],
    ["", 1, "cd x"],
    ["&&", 1, "ls"],
    ["|", 1, "tail"],
  ]);
});

test("a string over several lines becomes a block", () => {
  const lines = read("$t.Replace('first line of the old text\nsecond line of the old text', 'x')");
  assert.equal(lines[0][2], "$t.Replace('…', 'x')");
  assert.deepEqual(lines[1], ["body", 1, "first line of the old text\nsecond line of the old text"]);
});

test("a long path keeps where it starts and what it names", () => {
  const [[, , text]] = read(
    String.raw`Get-Item "C:\Users\someone\AppData\Local\Temp\claude\a-very-long-session-id\notes.txt"`,
  );
  assert.ok(String(text).startsWith(String.raw`Get-Item "C:\Users\…`));
  assert.ok(String(text).endsWith('notes.txt"'));
});

for (const [name, command, languages] of [
  ["a launcher", "uv run pytest x.py", ["python"]],
  ["a script", "./install.sh --dev", ["bash"]],
  ["the call operator", String.raw`& $py .\a.ps1`, ["powershell"]],
  ["a nested shell", "wsl -e bash -lc 'ls; python3 -V'", ["bash", "python"]],
  ["a file named", "git add tasks/ai.py", []],
  ["a word named", "rg python docs", []],
  ["a file read", "cat run.sh | head", []],
]) {
  test(`only what a command runs names a language: ${name}`, () => {
    assert.deepEqual(runs(layout(String(command), true)).sort(), [...languages].sort());
  });
}

test("only a string that is printed reads as a label", () => {
  const [label] = layout('"--- pipes"', true);
  const [holder] = layout("@'\nx\n'@ | Set-Content a.txt", true);
  assert.equal("words" in label && label.words[0][0][0], "echo");
  assert.equal("words" in holder && holder.words[0][0][0], "str");
});

test("a long block is sent whole for the view to shorten", () => {
  const body = Array.from({ length: 50 }, (_, n) => `x${n} = ${n}`).join("\n");
  const [block] = blocks(`@'\n${body}\n'@ | python -`);
  assert.deepEqual([block.spans.length, block.cut], [50, 0]);
});

test("only a statement starts at the edge and its steps stand under it", () => {
  assert.deepEqual(columns("git add a && git commit | head; ls", false), [
    ["", 0, "git add a"],
    ["&&", 2, "git commit"],
    ["|", 2, "head"],
    ["", 0, "ls"],
  ]);
});

test("a block opened by a joined step indents from that step", () => {
  assert.deepEqual(columns("Get-ChildItem | ForEach-Object { git add $_; git log | head } | Out-Null"), [
    ["", 0, "Get-ChildItem"],
    ["|", 2, "ForEach-Object {"],
    ["", 3, "git add $_"],
    ["", 3, "git log"],
    ["|", 5, "head"],
    ["", 2, "}"],
    ["|", 2, "Out-Null"],
  ]);
});

test("a bash loop closes where it opened", () => {
  const lines = columns("for f in a; do cat $f && echo ok; done", false);
  assert.deepEqual(
    lines.map(([, column, text]) => [column, text]),
    [
      [0, "for f in a"],
      [0, "do cat $f"],
      [1, "echo ok"],
      [0, "done"],
    ],
  );
});

for (const [name, command, powershell, found] of /** @type {[string, string, boolean, string[]][]} */ ([
  ["rg", String.raw`rg -n -A 3 'def \w+\(' src`, true, [String.raw`'def \w+\('`]],
  ["grep -e", "git log | grep -i -e fix$ -e x", false, ["fix$", "x"]],
  ["sed", "sed -n 's/a+/b/p' notes.txt", false, ["'s/a+/b/p'"]],
  ["-match", String.raw`$name -match '^v\d+'`, true, [String.raw`'^v\d+'`]],
  ["Select-String", "Select-String -Path a.log -Pattern 'err(or)?'", true, ["'err(or)?'"]],
  ["fixed strings", "rg -F 'a.b(' src", true, []],
  ["not a search", "git commit -m 'fix (a|b)'", true, []],
])) {
  test(`what a command searches for is known to be a pattern: ${name}`, () => {
    assert.deepEqual(patternWords(command, powershell), found);
  });
}

test("a long pattern is not shortened like a path", () => {
  const pattern = String.raw`'^(?P<root>[\w.-]+)/(?P<area>[\w.-]+)/(?P<name>[\w.-]+)\.(py|js)$'`;
  assert.deepEqual(patternWords(`rg ${pattern}`), [pattern]);
});

test("a pattern is read as its parts", () => {
  assert.deepEqual(patternSpans(String.raw`^a(?:b|c)[^x]+\d{2}.$`), [
    ["rxa", "^"],
    ["rx", "a"],
    ["rxg", "(?:"],
    ["rx", "b"],
    ["rxg", "|"],
    ["rx", "c"],
    ["rxg", ")"],
    ["rxc", "[^x]"],
    ["rxq", "+"],
    ["rxe", String.raw`\d`],
    ["rxq", "{2}"],
    ["rxa", "."],
    ["rxa", "$"],
  ]);
  assert.deepEqual(patternSpans("**/*.{js,ts}", true), [
    ["rxq", "**"],
    ["rx", "/"],
    ["rxq", "*"],
    ["rx", "."],
    ["rxg", "{"],
    ["rx", "js"],
    ["rxg", ","],
    ["rx", "ts"],
    ["rxg", "}"],
  ]);
});

// --- the lexer's edge cases, and what the JavaScript cannot take for granted ------------------

test("a quote that never closes ends the last word at the end of the text", () => {
  assert.deepEqual(tokens("echo 'open", false), [
    ["word", "echo", true],
    ["str", "'open", true],
  ]);
});

test("in PowerShell a doubled quote is one quote and the backtick escapes, in bash the backslash does", () => {
  assert.deepEqual(tokens("Write-Host 'it''s'", true)[1], ["str", "'it''s'", true]);
  assert.deepEqual(tokens('echo "a`"b"', true)[1], ["str", '"a`"b"', true]);
  assert.deepEqual(tokens('echo "a\\"b"', false)[1], ["str", '"a\\"b"', true]);
  assert.deepEqual(
    tokens("echo 'a''b'", false).map(([, text]) => text),
    ["echo", "'a'", "'b'"],
  );
});

test("a command substitution inside double quotes keeps its own quotes", () => {
  assert.deepEqual(tokens('echo "x $(echo "y") z"', false)[1], ["str", '"x $(echo "y") z"', true]);
});

test("a heredoc body is read after the line that opens it and ahead of that line's newline", () => {
  assert.deepEqual(tokens("cat <<EOF\nbody\nEOF\nafter", false), [
    ["word", "cat", true],
    ["redir", "<<EOF", true],
    ["doc", "body", true],
    ["nl", "\n", false],
    ["word", "after", true],
  ]);
});

test("a heredoc with no end takes the rest of the text, and a second heredoc finds nothing left", () => {
  assert.deepEqual(
    tokens("cat <<A <<B\n1\nA", false).map(([kind, text]) => `${kind}:${text}`),
    ["word:cat", "redir:<<A", "redir:<<B", "doc:1", "doc:", "nl:\n"],
  );
});

test("a carriage return and newline is one newline", () => {
  assert.deepEqual(
    tokens("a\r\nb", false).map(([kind]) => kind),
    ["word", "nl", "word"],
  );
});

test("a PowerShell here-string is one token of the text between its markers", () => {
  assert.deepEqual(tokens("@'\nx\n'@ | y", true).slice(0, 2), [
    ["here", "x", true],
    ["op", "|", true],
  ]);
});

test("a hash starts a comment only at the start of a word or after an operator", () => {
  assert.deepEqual(
    tokens("echo a#b #c", false).map(([kind]) => kind),
    ["word", "word", "comment"],
  );
  assert.deepEqual(
    tokens("a;#c", false).map(([kind]) => kind),
    ["word", "op", "comment"],
  );
});

test("a digit before a redirect belongs to it only where a word starts", () => {
  assert.deepEqual(
    tokens("echo a2>b", false).map(([kind]) => kind),
    ["word", "word", "redir", "word"],
  );
  assert.deepEqual(
    tokens("echo 2>b", false).map(([kind]) => kind),
    ["word", "redir", "word"],
  );
});

test("a splitter puts a block's body under the line that opened it, one level in", () => {
  const lines = split(tokens("cat <<EOF\nx\nEOF", false));
  assert.deepEqual(
    lines.map((line) => ("body" in line ? { depth: line.depth, body: line.body } : { depth: line.depth, op: line.op })),
    [
      { depth: 0, op: "" },
      { depth: 1, body: "x" },
    ],
  );
});

// What the Python counts as one character, and as whitespace, is not what JavaScript does.

/**
 * The text of the second word of a one-line command, as the panel would draw it.
 * @param {string} command
 */
function secondWord(command) {
  const first = layout(command, false)[0];
  assert.ok(first && "words" in first, "the first line of a command is a step, not a block");
  return first.words[1][0][1];
}

test("a character outside the BMP counts as one when a path is shortened", () => {
  const whole = "/".concat("😀".repeat(55)); // 56 characters, 111 UTF-16 units
  const cut = "/".concat("😀".repeat(56)); // 57 characters
  assert.equal(secondWord(`echo ${whole}`), whole);
  assert.notEqual(secondWord(`echo ${cut}`), cut);
});

test("Python's whitespace splits a word and the byte order mark does not", () => {
  assert.deepEqual(
    tokens("a\x85b", false).map(([, text]) => text),
    ["a", "\x85", "b"],
  );
  assert.deepEqual(
    tokens("a\ufeffb", false).map(([, text]) => text),
    ["a\ufeffb"],
  );
});
