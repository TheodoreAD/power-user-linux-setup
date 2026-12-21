// The Python-subset lexer that replaces `tokenize` and `keyword` for the session panel's colouring:
// the pieces of Python that appear in a shell command, and where it stops for a text it cannot read.
// `shell-layout.test.js` holds it to `tokenize` itself over a corpus; these say what each rule is for.

import assert from "node:assert/strict";
import { test } from "node:test";

import { isKeyword, pythonTokens } from "../../../config/herdr-app/mods/session-panel/core/python-lexer.js";
import { pythonColours } from "../../../config/herdr-app/mods/session-panel/core/script-colours.js";

/**
 * The tokens of a text as `type:text` strings, and a trailing `!` for a text that failed to lex.
 * @param {string} source
 */
function read(source) {
  const { tokens, failed } = pythonTokens(source);
  return [...tokens.map(([type, text]) => `${type}:${JSON.stringify(text)}`), ...(failed ? ["!"] : [])];
}

/** @param {string} source */
const types = (source) => pythonTokens(source).tokens.map(([type]) => type);

test("a last line without a newline still ends with a NEWLINE that has no text", () => {
  assert.deepEqual(read("x = 1"), ['NAME:"x"', 'OP:"="', 'NUMBER:"1"', 'NEWLINE:""', 'ENDMARKER:""']);
  assert.deepEqual(read("x = 1\n"), ['NAME:"x"', 'OP:"="', 'NUMBER:"1"', 'NEWLINE:"\\n"', 'ENDMARKER:""']);
});

test("an empty text is only the end marker", () => {
  assert.deepEqual(read(""), ['ENDMARKER:""']);
});

test("a blank line or a comment line is NL, not NEWLINE, and a comment after code is a COMMENT before the NEWLINE", () => {
  assert.deepEqual(types("# c\n\nx = 1  # d\n"), [
    "COMMENT",
    "NL",
    "NL",
    "NAME",
    "OP",
    "NUMBER",
    "COMMENT",
    "NEWLINE",
    "ENDMARKER",
  ]);
});

test("an indented block opens with INDENT and every level closes with a DEDENT before the end", () => {
  assert.deepEqual(types("if x:\n    if y:\n        z\n"), [
    ...["NAME", "NAME", "OP", "NEWLINE", "INDENT"],
    ...["NAME", "NAME", "OP", "NEWLINE", "INDENT"],
    ...["NAME", "NEWLINE", "DEDENT", "DEDENT", "ENDMARKER"],
  ]);
  assert.equal(pythonTokens("if x:\n  y").tokens.find(([type]) => type === "INDENT")?.[1], "  ");
});

test("a comment or blank line between code does not change the indentation", () => {
  assert.deepEqual(types("if x:\n    y\n# c\n    z\n"), [
    ...["NAME", "NAME", "OP", "NEWLINE", "INDENT", "NAME", "NEWLINE", "COMMENT", "NL"],
    ...["NAME", "NEWLINE", "DEDENT", "ENDMARKER"],
  ]);
});

test("a newline inside brackets is NL and a backslash continues the line", () => {
  assert.deepEqual(types("x = (1,\n     2)\n"), [
    "NAME",
    "OP",
    "OP",
    "NUMBER",
    "OP",
    "NL",
    "NUMBER",
    "OP",
    "NEWLINE",
    "ENDMARKER",
  ]);
  assert.deepEqual(types("a = 1 \\\n  + 2\n"), ["NAME", "OP", "NUMBER", "OP", "NUMBER", "NEWLINE", "ENDMARKER"]);
});

test("an f-string is its start, its text and replacement fields, and its end", () => {
  assert.deepEqual(read("f'a{b!r:>{w}}c'"), [
    ...['FSTRING_START:"f\'"', 'FSTRING_MIDDLE:"a"', 'OP:"{"', 'NAME:"b"', 'OP:"!"', 'NAME:"r"', 'OP:":"'],
    ...['FSTRING_MIDDLE:">"', 'OP:"{"', 'NAME:"w"', 'OP:"}"', 'FSTRING_MIDDLE:""', 'OP:"}"'],
    ...['FSTRING_MIDDLE:"c"', 'FSTRING_END:"\'"', 'NEWLINE:""', 'ENDMARKER:""'],
  ]);
});

test("a doubled brace in an f-string is one brace and ends its piece of text", () => {
  assert.deepEqual(read("f'{{x}}'").slice(0, 4), [
    'FSTRING_START:"f\'"',
    'FSTRING_MIDDLE:"{"',
    'FSTRING_MIDDLE:"x}"',
    'FSTRING_END:"\'"',
  ]);
});

test("a quote inside a replacement field starts a string of its own, even the f-string's own quote", () => {
  assert.deepEqual(types("f\"{a['k']}\"").slice(0, 8), [
    "FSTRING_START",
    "OP",
    "NAME",
    "OP",
    "STRING",
    "OP",
    "OP",
    "FSTRING_END",
  ]);
  assert.deepEqual(types("f'{'a'}'").slice(0, 5), ["FSTRING_START", "OP", "STRING", "OP", "FSTRING_END"]);
});

test("string prefixes in any order and case, and a prefix that cannot be one is a name", () => {
  assert.deepEqual(types("Rb'x' bR'y' rf'{z}' rr'w'").slice(0, 4), ["STRING", "STRING", "FSTRING_START", "OP"]);
  assert.deepEqual(read("rr'w'"), ['NAME:"rr"', "STRING:\"'w'\"", 'NEWLINE:""', 'ENDMARKER:""']);
});

test("numbers: bases, underscores, fractions, exponents and the imaginary suffix", () => {
  const numbers = (/** @type {string} */ source) =>
    pythonTokens(source)
      .tokens.filter(([type]) => type === "NUMBER")
      .map(([, text]) => text);
  assert.deepEqual(numbers("0xDEAD_BEEF 0b101 0o17 1_000 1e-3 1E+3 3j .5 5. 09"), [
    ...["0xDEAD_BEEF", "0b101", "0o17", "1_000", "1e-3", "1E+3", "3j", ".5", "5.", "09"],
  ]);
  assert.deepEqual(numbers("1.2.3 1e5e5 1jj"), ["1.2", ".3", "1e5", "1j"]);
});

test("a number may touch a keyword, which is then a name of its own", () => {
  assert.deepEqual(read("1if x else 2").slice(0, 3), ['NUMBER:"1"', 'NAME:"if"', 'NAME:"x"']);
});

test("operators are read longest first, and a character with no meaning is an operator of its own", () => {
  assert.deepEqual(
    pythonTokens("a **= b // c -> d := e ... $ ?")
      .tokens.filter(([type]) => type === "OP")
      .map(([, text]) => text),
    ["**=", "//", "->", ":=", "...", "$", "?"],
  );
});

test("a name may hold any character above ASCII, as tokenize reads it", () => {
  assert.deepEqual(read("x\u00a0y = 'é'").slice(0, 3), ['NAME:"x\u00a0y"', 'OP:"="', "STRING:\"'é'\""]);
});

test("an unterminated string fails and keeps what came before it", () => {
  assert.deepEqual(read("print('abc"), ['NAME:"print"', 'OP:"("', "!"]);
  assert.deepEqual(read("x = '''abc"), ['NAME:"x"', 'OP:"="', "!"]);
});

test("brackets left open end in an NL for the missing newline, then a failure", () => {
  assert.deepEqual(read("x = ("), ['NAME:"x"', 'OP:"="', 'OP:"("', 'NL:""', "!"]);
  assert.deepEqual(read("x = [\n"), ['NAME:"x"', 'OP:"="', 'OP:"["', 'NL:"\\n"', "!"]);
});

test("an indentation that matches no outer level fails after the line before it", () => {
  assert.deepEqual(read("if x:\n    y\n  z"), [
    ...['NAME:"if"', 'NAME:"x"', 'OP:":"', 'NEWLINE:"\\n"', 'INDENT:"    "', 'NAME:"y"', 'NEWLINE:"\\n"', "!"],
  ]);
});

test("a tab and spaces that disagree about the level fail", () => {
  assert.equal(read("if x:\n\ty\n        z").at(-1), "!");
  assert.equal(read("if x:\n\ty\n\tz").at(-1), 'ENDMARKER:""');
});

test("a control character fails, and so does a null byte before anything is read", () => {
  assert.deepEqual(read("a\x01b"), ['NAME:"a"', "!"]);
  assert.deepEqual(read("a\0b"), ["!"]);
});

test("a number that cannot be one fails: a trailing underscore, a missing exponent, a digit out of base", () => {
  for (const source of ["x = 1_", "x = 1e+", "x = 0b2", "x = 0o8", "x = 0x", "x = 1__0"]) {
    assert.equal(read(source).at(-1), "!", source);
  }
});

test("isKeyword is Python's keyword list, hard keywords only", () => {
  for (const word of ["def", "class", "None", "True", "async", "await", "lambda", "yield", "nonlocal"])
    assert.ok(isKeyword(word), word);
  for (const word of ["print", "match", "case", "type", "_", "none", "Def"]) assert.ok(!isKeyword(word), word);
});

test("colours: a keyword, the name that a call or a def gives, a string, a number, a comment", () => {
  assert.deepEqual(pythonColours("def go(x): return len(x) + 2  # n"), [
    ...[
      ["kw", "def"],
      ["cmd", "go"],
      ["text", "("],
      ["text", "x"],
      ["text", ")"],
      ["text", ":"],
    ],
    ...[
      ["kw", "return"],
      ["cmd", "len"],
      ["text", "("],
      ["text", "x"],
      ["text", ")"],
      ["text", "+"],
      ["num", "2"],
      ["comment", "# n"],
    ],
  ]);
  assert.deepEqual(pythonColours("class A: s = 'q'"), [
    ...[
      ["kw", "class"],
      ["cmd", "A"],
      ["text", ":"],
      ["text", "s"],
      ["text", "="],
      ["str", "'q'"],
    ],
  ]);
});

test("colours: the whitespace tokens are left out and an f-string is all one role", () => {
  assert.deepEqual(pythonColours("if x:\n    f'{x}'\n"), [
    ...[
      ["kw", "if"],
      ["text", "x"],
      ["text", ":"],
      ["str", "f'"],
      ["text", "{"],
      ["text", "x"],
      ["text", "}"],
      ["str", "'"],
    ],
  ]);
});

test("the fallback: a text that fails is coloured as far as it was read", () => {
  assert.deepEqual(pythonColours("x = 1\nprint('cut short"), [
    ...[
      ["text", "x"],
      ["text", "="],
      ["num", "1"],
      ["cmd", "print"],
      ["text", "("],
    ],
  ]);
  assert.deepEqual(pythonColours("a\0b"), []);
});
