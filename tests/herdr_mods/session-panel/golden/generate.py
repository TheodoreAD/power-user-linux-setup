"""Writes the golden files of the session panel's shell-command helpers, from `shell_layout.py`.

    python tests/herdr_mods/session-panel/golden/generate.py          # write the files here
    python tests/herdr_mods/session-panel/golden/generate.py --check  # fail if a file would change

`shell_layout.py` is the oracle: each case is a call of one of its functions on an input from
`corpus.py` with what it returned, and `shell-layout.test.js` holds `core/*.js` to the same answers.
A file is `{"module": "core/<name>.js", "cases": [{"name", "fn", "args", "expect"}, ...]}` with one case
per line. A case of a function that changes its argument also has `after`, the arguments once it ran.

The lexer replacing `tokenize` has no function of the Python's own to call, so its cases are what
`tokenize.generate_tokens` yields on a text, read the way `python_colours` reads it: the tokens up to
the first error, and whether there was one. Everything is invented; the corpus names no real path.

Regenerate on purpose, review the diff, commit it with the change that caused it.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any]
# Structural: the helper's lines are JSON.

import copy
import importlib.util
import io
import json
import keyword
import random
import sys
import tokenize
import warnings
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[3] / "config" / "herdr-app" / "mods" / "session-panel"


def load(name: str, folder: Path) -> ModuleType:
    """A module by its file, so the helper is the one under `config/` and nothing is put on `sys.path`."""
    spec = importlib.util.spec_from_file_location(name, folder / f"{name}.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


corpus = load("corpus", HERE)
sl = load("shell_layout", MOD)

Case = dict[str, Any]
Run = tuple[str, bool]  # a command, and whether it is PowerShell

SEED = 20261221
SHELL_MARKS = "'\"\\$(){}<>|&;#\n `@-=:!*?[]~,"
PYTHON_MARKS = "'\"\\{}()[]:#\n\t !f0.e_xrb@$?`\x01\x0c\u00a0\u00e9\U0001f600"


def jsonable(value: Any) -> Any:
    return json.loads(json.dumps(value, ensure_ascii=True))


def label(*parts: Any) -> str:
    text = " ".join(str(part) for part in parts)
    text = text.replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t")
    shown = "".join(c if c.isprintable() and ord(c) < 128 else "?" for c in text)
    return shown if len(shown) <= 60 else shown[:57] + "..."


class Golden:
    """The cases of one file."""

    def __init__(self, module: str) -> None:
        self.module = module
        self.cases: list[Case] = []

    def add(self, py: Callable[..., Any], js: str, args: list[Any], *tags: Any, mutates: bool = False) -> Any:
        given = copy.deepcopy(args)
        result = py(*given)
        case: Case = {
            "name": f"{js} {label(*tags)}".rstrip(),
            "fn": js,
            "args": jsonable(args),
            "expect": jsonable(result),
        }
        if mutates:
            case["after"] = jsonable(given)
        self.cases.append(case)
        return result

    def text(self) -> str:
        lines = [json.dumps(case, ensure_ascii=True, separators=(",", ":")) for case in self.cases]
        return '{"module":' + json.dumps(self.module) + ',"cases":[\n' + ",\n".join(lines) + "\n]}\n"


# --- the inputs -----------------------------------------------------------------------------


def inline_python(source: str) -> str:
    if "'" not in source:
        return f"python3 -c '{source}'"
    return 'python3 -c "' + source.replace("\\", "\\\\").replace('"', '\\"') + '"'


def shell_runs() -> list[Run]:
    """Every command in the shell or shells it is written for, with the Python snippets as programs."""
    runs: list[Run] = [(c, powershell) for c in corpus.BOTH for powershell in (False, True)]
    runs += [(c, False) for c in corpus.BASH] + [(c, True) for c in corpus.POWERSHELL]
    runs += [(c, powershell) for c in corpus.BOUNDARY_BOTH for powershell in (False, True)]
    runs += [(c, False) for c in corpus.BOUNDARY_BASH] + [(c, True) for c in corpus.BOUNDARY_POWERSHELL]
    for source in corpus.PYTHON_REAL:
        runs += [(f"python3 - <<'PY'\n{source}\nPY", False), (f"@'\n{source}\n'@ | python -", True)]
        runs += [(inline_python(source), False), (inline_python(source), True)]
    return runs


def unit_runs() -> list[Run]:
    """One shell for each command, for the unit-level files: the layout files have both."""
    runs: list[Run] = [(c, bool(i % 2)) for i, c in enumerate(corpus.BOTH)]
    runs += [(c, False) for c in corpus.BASH] + [(c, True) for c in corpus.POWERSHELL]
    runs += [(c, False) for c in corpus.BOUNDARY_BOTH[::2]]
    for source in corpus.PYTHON_REAL[::6]:
        runs += [(f"python3 - <<'PY'\n{source}\nPY", False), (inline_python(source), False)]
    return runs


def mutate(rng: random.Random, text: str, marks: str) -> str:
    at = rng.randrange(len(text) + 1)
    kind = rng.randrange(3)
    if kind == 0 and text:
        return text[: min(at, len(text) - 1)] + text[min(at, len(text) - 1) + 1 :]
    if kind == 1:
        return text[:at] + rng.choice(marks) + text[at:]
    return text[:at]


def shell_fuzz(rng: random.Random) -> list[Run]:
    bases = [c for c in corpus.BOTH + corpus.BASH + corpus.POWERSHELL if 0 < len(c) < 400]
    runs: list[Run] = []
    for base in bases[::2]:
        runs.extend((mutate(rng, base, SHELL_MARKS), rng.random() < 0.5) for _ in range(2))
    return runs


def python_fuzz(rng: random.Random) -> list[str]:
    sources: list[str] = []
    for base in corpus.PYTHON_REAL:
        sources.append(base[: rng.randrange(1, len(base) + 1)])
        sources.append(base[: rng.randrange(1, len(base) + 1)])
        sources.append(mutate(rng, base, PYTHON_MARKS))
        sources.append(mutate(rng, base, PYTHON_MARKS))
    return [s for s in dict.fromkeys(sources) if s not in corpus.PYTHON]


def step_lines(command: str, powershell: bool) -> list[Any]:
    return [line for line in sl.split(sl.tokens(command, powershell)) if "words" in line]


# --- tokenize as the Python reads it --------------------------------------------------------


def python_tokens(source: str) -> dict[str, Any]:
    """What `python_colours` gets from `tokenize`: the tokens before an error, and whether one came."""
    found: list[list[str]] = []
    failed = False
    try:
        found.extend(
            [tokenize.tok_name[t.type], t.string] for t in tokenize.generate_tokens(io.StringIO(source).readline)
        )
    except tokenize.TokenError, SyntaxError:
        failed = True
    return {"tokens": found, "failed": failed}


# --- one file each --------------------------------------------------------------------------


def lexer_cases() -> Golden:
    golden = Golden("core/shell-lexer.js")
    for command, powershell in unit_runs():
        golden.add(sl.tokens, "tokens", [command, powershell], "ps" if powershell else "sh", command)
        text = command.replace("\r\n", "\n")
        if any(ord(c) > 0xFFFF for c in text):
            continue  # a position is a code point here and a UTF-16 unit in JavaScript: the same only below U+10000
        quotes = [i for i, c in enumerate(text) if c in "\"'"][:2]
        opens = [i for i, c in enumerate(text) if c == "{"][:1]
        starts = [0, *[i + 1 for i, c in enumerate(text) if c == " "][:1]]
        for at in quotes:
            golden.add(sl.quoted, "quoted", [text, at, powershell], at, command)
        for at in opens:
            golden.add(sl.braces_end, "bracesEnd", [text, at], at, command)
        for at in starts:
            if at < len(text):
                golden.add(sl.word_end, "wordEnd", [text, at, powershell], at, command)
    return golden


def splitter_cases() -> Golden:
    golden = Golden("core/shell-splitter.js")
    for command, powershell in unit_runs():
        found = sl.tokens(command, powershell)
        golden.add(sl.split, "split", [found], "ps" if powershell else "sh", command)
        for at, token in enumerate(found):
            if token[0] == "open" and token[1] == "{" and at < 30:
                golden.add(sl.broken, "broken", [found, at], at, command)
    return golden


def sorted_patterns(words: list[str]) -> list[int]:
    """`patterns` returns a set; the JavaScript returns its members in ascending order."""
    return sorted(sl.patterns(words))


def patterns_cases() -> Golden:
    golden = Golden("core/search-patterns.js")
    for pattern in corpus.REGEXES:
        golden.add(sl.pattern_spans, "patternSpans", [pattern], "regex", pattern)
        golden.add(sl.pattern_spans, "patternSpans", [pattern, True], "glob", pattern)
        for quote in ("'", '"'):
            golden.add(sl.quoted_pattern, "quotedPattern", [f"{quote}{pattern}{quote}"], pattern)
        golden.add(sl.quoted_pattern, "quotedPattern", [pattern], "bare", pattern)
        golden.add(sl.quoted_pattern, "quotedPattern", [f"'{pattern}\""], "mismatched", pattern)
    for pattern in corpus.GLOBS:
        golden.add(sl.pattern_spans, "patternSpans", [pattern, True], "glob", pattern)
        golden.add(sl.pattern_spans, "patternSpans", [pattern], "regex", pattern)
    for text in [
        "'",
        '"',
        "''",
        "'a",
        "a'",
        "😀",
        "'😀'",
        "a" * 219,
        "a" * 220,
        "a" * 221,
        "a" * 500,
        "'" + "é" * 300 + "'",
    ]:
        golden.add(sl.quoted_pattern, "quotedPattern", [text], "odd", text)
    for words in corpus.WORD_LISTS:
        golden.add(sorted_patterns, "patterns", [words], words)
    return golden


def painter_cases() -> Golden:
    golden = Golden("core/shell-painter.js")
    for path in corpus.PATHS:
        golden.add(sl.short_path, "shortPath", [path], path)
    for text in corpus.TEXTS_FOR_ROLES:
        for expect in (True, False):
            golden.add(sl.word_role, "wordRole", [text, expect], expect, text)
    for kind in corpus.KINDS:
        for text in ("x", "-f", "$a", "if", "(", "&&", "'s'"):
            for expect in (True, False):
                golden.add(sl.paint, "paint", [kind, text, expect], kind, expect, text)
    for command, powershell in unit_runs():
        for line in step_lines(command, powershell)[:1]:
            golden.add(sl.roles, "roles", [line["words"]], command)
            golden.add(sl.roles, "roles", [line["words"], False], "unshortened", command)
            golden.add(sl.painted_line, "paintedLine", [line], command)
    return golden


def python_lexer_cases() -> Golden:
    golden = Golden("core/python-lexer.js")
    for source in corpus.PYTHON + python_fuzz(random.Random(SEED)):
        golden.add(python_tokens, "pythonTokens", [source], source)
    for word in [
        *keyword.kwlist,
        *keyword.softkwlist,
        "print",
        "_",
        "",
        "Print",
        "NONE",
        "none",
        "é",
        "async",
        "await",
    ]:
        golden.add(keyword.iskeyword, "isKeyword", [word], word)
    return golden


def colours_cases() -> Golden:
    golden = Golden("core/script-colours.js")
    for source in corpus.PYTHON + python_fuzz(random.Random(SEED)):
        golden.add(sl.python_colours, "pythonColours", [source], source)
    for command, powershell in unit_runs()[::3]:
        golden.add(sl.shell_colours, "shellColours", [command, powershell], "ps" if powershell else "sh", command)
    return golden


def language_cases(golden: Golden) -> None:
    for word in corpus.LANGUAGE_WORDS:
        golden.add(sl.language_of, "languageOf", [word], word)
    pythonic = step_lines("python3 x.py", False)
    shell = step_lines("bash x.sh", False)
    pwsh = step_lines("pwsh x.ps1", True)
    plain = step_lines("echo hi", False)
    real = corpus.PYTHON_REAL[:30]
    for source in [*corpus.PYTHON_REAL[:60], *corpus.SNIFF_BODIES]:
        for around in [[], pythonic, shell, pwsh, plain][: 5 if source in real else 2]:
            golden.add(sl.script_language, "scriptLanguage", [source, around], len(around), source)


def block_cases(golden: Golden) -> None:
    for source, coloured in corpus.SPAN_SOURCES:
        golden.add(sl.spans, "spans", [source, coloured], source)
    for source in corpus.PYTHON:
        golden.add(sl.spans, "spans", [source, sl.python_colours(source)], "python", source)
    for source in corpus.PYTHON_REAL[:70]:
        golden.add(sl.body_block, "bodyBlock", [1, source, "script", "python"], source)
    for depth, body, style, lang in corpus.BLOCKS:
        golden.add(sl.body_block, "bodyBlock", [depth, body, style, lang], style, lang, body)


def program_cases(golden: Golden) -> None:
    programs = [c for c in (src.replace("\n", "; ") for src in corpus.PYTHON_REAL) if c]
    programs += [src for src in corpus.PYTHON_REAL if "\n" not in src]
    for program in [*programs, *corpus.PROGRAMS]:
        golden.add(sl.statements, "statements", [program], program)
    for command, powershell in unit_runs():
        for line in step_lines(command, powershell):
            if any(token[0] == "str" for word in line["words"] for token in word):
                golden.add(sl.inline_program, "inlineProgram", [line], command, mutates=True)
                golden.add(sl.long_strings, "longStrings", [line], command, mutates=True)


def blocks_cases() -> Golden:
    golden = Golden("core/script-blocks.js")
    language_cases(golden)
    block_cases(golden)
    program_cases(golden)
    return golden


def layout_cases() -> Golden:
    golden = Golden("core/shell-layout.js")
    for command, powershell in shell_runs():
        golden.add(sl.layout, "layout", [command, powershell], "ps" if powershell else "sh", command)
    return golden


def layout_extra_cases() -> Golden:
    golden = Golden("core/shell-layout.js")
    for command, powershell in unit_runs()[::2]:
        if len(command) % 3 == 0:
            golden.add(sl.layout, "layout", [command, powershell, True], "nested", command)
        bare = sl.layout(command, powershell, True)
        golden.add(sl.place, "place", [bare], command, mutates=True)
        golden.add(sl.indent_bash, "indentBash", [sl.split(sl.tokens(command, False))], command, mutates=True)
        lines = sl.layout(command, powershell)
        if sl.runs(lines) or len(command) % 8 == 0:
            golden.add(sl.runs, "runs", [lines], command)
        for line in lines[:2]:
            golden.add(sl.run_by, "runBy", [line], command)
    for command, powershell in [run for run in shell_runs() if run[0].startswith("uv run ")]:
        lines = sl.layout(command, powershell)
        golden.add(sl.runs, "runs", [lines], command)
        golden.add(sl.run_by, "runBy", [lines[0]], command)
    for language in ("python", "bash", "zsh", "sh", "dash", "pwsh", "powershell", ""):
        for source in ("echo a | b; c", "import os; print(1)", "Get-Date | Out-Null; $x = 1", "if x; then y; fi", ""):
            for depth in (0, 2):
                golden.add(sl.program_lines, "programLines", [language, source, depth], language, source)
    long_chain = " | ".join(f"cmd{i}" for i in range(260))
    golden.add(sl.layout, "layout", [long_chain, False], "capped", "260 steps")
    golden.add(sl.layout, "layout", [long_chain.replace(" | ", "\n"), True], "capped", "260 lines")
    golden.add(sl.layout, "layout", ["a " + "x" * 3000, False], "long", "one long word")
    golden.add(sl.layout, "layout", ["a | " * 5000 + "b", False], "long", "5000 steps")
    return golden


def layout_fuzz_cases() -> Golden:
    golden = Golden("core/shell-layout.js")
    for command, powershell in shell_fuzz(random.Random(SEED)):
        lines = golden.add(sl.layout, "layout", [command, powershell], "ps" if powershell else "sh", command)
        golden.add(sl.runs, "runs", [lines], command)
    return golden


FILES: dict[str, Callable[[], Golden]] = {
    "shell-lexer.json": lexer_cases,
    "shell-splitter.json": splitter_cases,
    "search-patterns.json": patterns_cases,
    "shell-painter.json": painter_cases,
    "python-lexer.json": python_lexer_cases,
    "script-colours.json": colours_cases,
    "script-blocks.json": blocks_cases,
    "shell-layout.json": layout_cases,
    "shell-layout-extra.json": layout_extra_cases,
    "shell-layout-fuzz.json": layout_fuzz_cases,
}


def main(argv: list[str]) -> int:
    # `tokenize` warns about an escape such as `\{` in some corpus snippet; the oracle's answer is what counts.
    warnings.simplefilter("ignore")
    check = "--check" in argv
    stale = 0
    for name, build in FILES.items():
        golden = build()
        text = golden.text()
        path = HERE / name
        if check:
            same = path.exists() and path.read_text(encoding="utf-8") == text
            stale += not same
            print(f"{'ok   ' if same else 'STALE'} {name}")
        else:
            _ = path.write_text(text, encoding="utf-8", newline="\n")
            print(f"{len(golden.cases):5} cases  {len(text) // 1024:6} KiB  {name}")
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
