# Replaced by core/shell-layout.js (plans/2026-12-21-herdr-helpers-javascript-port.md), which the golden
# files in tests/herdr_mods/session-panel/golden/ hold to this file's answers. The panel runs this one until
# session_data.py is ported; delete it in the commit that makes the panel call the JavaScript.
"""A PowerShell or bash command laid out for reading, for the session panel to draw.

`layout(command, powershell)` returns a list of lines. A line of the command is
`{"depth": n, "indent": n, "op": "|", "words": [[[role, text], ...], ...]}`: one step of a chain,
the operator that joins it to the step before, and its words, a word being the tokens written with no
space between them. `indent` is the column to draw it at: a statement starts its block's column, and
a step joined to it stands two further in, its operator in the one between.

A block of text that is not part of the chain (a here-string, a commit message, an inline program)
follows its line as `{"depth": n, "indent": n, "body": text, "cut": lines left out}` with a `style`
(`script` or `message`), a `lang` (`python`, `powershell`, `bash` or none) and `spans`, its rows
coloured. The lines of an inline shell program carry `lang` too. `runs` says which of those languages
a command runs.

Roles are `cmd`, `flag`, `var`, `str`, `num`, `kw`, `redir`, `op`, `punct`, `comment`, `echo` (a
string that is only printed) and `text`.

This is for the eye, not for running: it splits where a reader would, keeps quotes and brackets
together, and shortens long paths. Standard library only, Python 3.11 and up.
"""

# pyright: reportAny=false, reportExplicitAny=false

import contextlib
import io
import keyword
import re
import tokenize
from typing import Any, final

Line = dict[str, Any]
Token = tuple[str, str, bool]  # kind, text, whether space came before it
Painted = list[list[list[str]]]  # words of [role, text] pieces

MAX_LINES = 200
BODY_LINES = 400  # of one block; the view shows its first few until asked for all
ROW_CHARS = 1000
BLOCK_CHARS = 70  # a `{ … }` longer than this is broken over lines
PATH_CHARS = 56
STRING_CHARS = 220
INLINE_CHARS = 42  # a program or a string longer than this gets a block of its own

# Keywords after which a command follows, and those that are keywords wherever they stand.
LEADS_A_COMMAND = frozenset({"if", "elseif", "elif", "else", "then", "do", "while", "until", "try", "finally", "catch"})
ANYWHERE = frozenset({"in", "then", "do", "else"})
OTHER_KEYWORDS = frozenset({"fi", "for", "foreach", "done", "switch", "case", "esac", "function", "param", "return"})
KEYWORDS = LEADS_A_COMMAND | ANYWHERE | OTHER_KEYWORDS | {"break", "continue"}

# `>`, `2>`, `*>`, `>>`, `2>&1`, `&>`; a digit counts only where a word starts.
REDIRECT = re.compile(r"(?:[0-9*]|&)?>>?(?:&[0-9]|&-)?|<<<|<")
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)([A-Za-z_]\w*)\1")
ASSIGNMENT = re.compile(r"^[A-Za-z_]\w*\+?=")
SHELLS = re.compile(r"(?:^|[\\/])(bash|zsh|sh|dash|pwsh|powershell)(?:\.exe)?$")
PYTHONS = re.compile(r"(?:^|[\\/])(python[\d.]*|py)(?:\.exe)?$")
RUNS_A_STRING = re.compile(r"^-(?:[a-z]*c|Command)$")
SCRIPT_FILE = re.compile(r"\.(py|ps1|sh|bash|zsh)['\"]?$")
EXTENSIONS = {"py": "python", "ps1": "powershell", "sh": "bash", "bash": "bash", "zsh": "bash"}
# Commands that run another: the interpreter or script may be a later word of theirs.
LAUNCHERS = frozenset({"uv", "uvx", "wsl", "wsl.exe", "env", "sudo", "xargs", "timeout", "time", "nohup", "exec"})
# What a script with no file name to go by looks like.
SNIFF = (
    ("python", re.compile(r"^#!.*python|^(?:from [\w.]+ import |import \w|def \w+\(|class \w+)", re.MULTILINE)),
    ("powershell", re.compile(r"^\s*\$[\w:]+\s*=|\b(?:Get|Set|New|Remove|Select|Where)-[A-Z]\w+", re.MULTILINE)),
    ("bash", re.compile(r"^#!.*sh\b|^\s*(?:set -[a-z]|export \w+=|echo |if \[)", re.MULTILINE)),
)


# --- tokens ---------------------------------------------------------------------------------


def quoted(text: str, start: int, powershell: bool) -> int:
    """Where the string that opens at `start` ends, past its closing quote."""
    quote, i, inner = text[start], start + 1, 0
    escape = "`" if powershell else "\\"
    while i < len(text):
        char = text[i]
        if quote == '"' and (char == escape or text.startswith("$(", i)):
            inner += char != escape
            i += 2
            continue
        if inner and char == ")":
            inner -= 1
        elif char == quote and not inner:
            if not (powershell and text[i + 1 : i + 2] == quote):  # '' and "" are one quote
                return i + 1
            i += 1
        i += 1
    return len(text)


def braces_end(text: str, start: int) -> int:
    """Past the `}` of `${x}`, `@{u}`, `{0}` or `a{b,c}`, which belong to their word; else 0."""
    close = text.find("}", start)
    return close + 1 if close > 0 and not any(c.isspace() for c in text[start:close]) else 0


def word_end(text: str, start: int, powershell: bool) -> int:
    escape = "`" if powershell else "\\"
    i = start
    while i < len(text):
        char, after = text[i], text[i + 1 : i + 2]
        if char == escape and after not in ("", "\n"):
            i += 2
        elif char == "{" and i > start and (end := braces_end(text, i)):
            i = end
        elif char.isspace() or char in ";|&<>(){}\"'" or (char == escape and after == "\n") or text.startswith("$(", i):
            break
        else:
            i += 1
    return max(i, start + 1)


@final
class Lexer:
    """The command as tokens. Each method below takes what it knows at the position, if it can."""

    def __init__(self, text: str, powershell: bool) -> None:
        self.text = text.replace("\r\n", "\n")
        self.powershell = powershell
        self.at = 0
        self.spaced = True
        self.out: list[Token] = []
        self.heredocs: list[str] = []  # the words that end the heredocs opened on this line

    def read(self) -> list[Token]:
        takers = (self.blank, self.newline, self.comment, self.string, self.operator, self.bracket)
        while self.at < len(self.text):
            if not any(take() for take in takers):
                self.add("word", word_end(self.text, self.at, self.powershell))
        return self.out

    def add(self, kind: str, end: int) -> bool:
        self.out.append((kind, self.text[self.at : end], self.spaced))
        self.at, self.spaced = end, False
        return True

    def blank(self) -> bool:
        continuation = "`\n" if self.powershell else "\\\n"
        if self.text[self.at] in " \t":
            self.at += 1
        elif self.text.startswith(continuation, self.at):
            self.at += 2
        else:
            return False
        self.spaced = True
        return True

    def newline(self) -> bool:
        if self.text[self.at] != "\n":
            return False
        self.add("nl", self.at + 1)
        for word in self.heredocs:  # their bodies start here, ahead of this line's end
            found = re.compile(rf"^[ \t]*{re.escape(word)}$", re.MULTILINE).search(self.text, self.at)
            end = found.start() if found else len(self.text)
            self.out.insert(len(self.out) - 1, ("doc", self.text[self.at : end].rstrip("\n"), True))
            self.at = found.end() + 1 if found else len(self.text)
        self.heredocs.clear()
        self.spaced = True
        return True

    def comment(self) -> bool:
        if self.powershell and self.text.startswith("<#", self.at):
            end = self.text.find("#>", self.at)
            return self.add("comment", len(self.text) if end < 0 else end + 2)
        starts = self.spaced or (bool(self.out) and self.out[-1][0] in ("op", "nl", "open"))
        if self.text[self.at] != "#" or not starts:
            return False
        end = self.text.find("\n", self.at)
        return self.add("comment", len(self.text) if end < 0 else end)

    def string(self) -> bool:
        if self.powershell and self.text[self.at : self.at + 3] in ("@'\n", '@"\n'):
            close = self.text.find(f"\n{self.text[self.at + 1]}@", self.at + 2)
            end = len(self.text) if close < 0 else close
            self.out.append(("here", self.text[self.at + 3 : end], self.spaced))
            self.at, self.spaced = min(len(self.text), end + 3), False
            return True
        if self.text[self.at] not in "\"'":
            return False
        return self.add("str", quoted(self.text, self.at, self.powershell))

    def operator(self) -> bool:
        char, pair = self.text[self.at], self.text[self.at : self.at + 2]
        if not self.powershell and (found := HEREDOC.match(self.text, self.at)):
            self.heredocs.append(found.group(2))
            return self.add("redir", found.end())
        if pair in ("&&", "||", "|&", ";;"):
            return self.add("op", self.at + 2)
        if (found := REDIRECT.match(self.text, self.at)) and (not char.isdigit() or self.spaced):
            return self.add("redir", found.end())
        return char in ";|&" and self.add("op", self.at + 1)

    def bracket(self) -> bool:
        char, pair = self.text[self.at], self.text[self.at : self.at + 2]
        if pair in ("$(", "@(") or (self.powershell and pair == "@{"):
            return self.add("open", self.at + 2)
        if char in "({":
            return self.add("open", self.at + 1)
        return char in ")}" and self.add("close", self.at + 1)


def tokens(text: str, powershell: bool) -> list[Token]:
    return Lexer(text, powershell).read()


# --- lines ----------------------------------------------------------------------------------


def broken(found: list[Token], start: int) -> bool:
    """Whether the `{` at `start` holds enough to be broken over lines."""
    depth, length = 0, 0
    for kind, text, _ in found[start:]:
        depth += (kind == "open") - (kind == "close")
        if not depth:
            break
        if kind in ("nl", "here") or (kind == "op" and text in (";", "&&", "||")):
            return True
        length += len(text) + 1
    return length > BLOCK_CHARS


@final
class Splitter:
    """Tokens into lines: a new one at each operator and line end, inside a broken block, and at
    each arm of a `case`."""

    def __init__(self, found: list[Token]) -> None:
        self.found = found
        self.lines: list[Line] = []
        self.line: Line = {"depth": 0, "op": "", "words": []}
        self.depth = 0
        self.blocks: list[bool] = []  # for each open bracket, whether it was broken over lines
        self.cases: list[bool] = []  # for each open `case`, whether a pattern is being read
        self.waiting: list[Line] = []  # lines whose heredoc's body is yet to come

    def read(self) -> list[Line]:
        for index, token in enumerate(self.found):
            kind = token[0]
            if kind == "doc":
                if self.waiting:
                    self.waiting.pop(0).setdefault("bodies", []).append(token[1])
            elif self.of_a_case(token):
                continue
            elif kind in ("open", "close", "here"):
                self.group(index, token)
            else:
                self.plain(token)
        self.flush()
        return [
            each
            for line in self.lines
            for each in [line, *({"depth": line["depth"] + 1, "body": body} for body in line.pop("bodies", []))]
        ]

    def flush(self, op: str = "") -> None:
        if self.line["words"]:
            self.lines.append(self.line)
        else:  # nothing yet: a line that ends in `|` carries it to the next
            op = op or self.line["op"]
        self.line = {"depth": self.depth, "op": op, "words": []}

    def indent(self, by: int) -> None:
        """Start a new line `by` levels further in."""
        self.flush()
        self.depth += by
        self.line["depth"] = self.depth

    def put(self, token: Token) -> None:
        if self.line["words"] and not token[2]:
            self.line["words"][-1].append(token)
        else:
            self.line["words"].append([token])

    def of_a_case(self, token: Token) -> bool:
        """Take the token if it shapes a bash `case`, whose patterns use `|` and `)` their own way."""
        kind, text, spaced = token
        words = self.line["words"]
        if kind == "word" and text == "in" and words and words[0][0][1] == "case":
            self.put(token)
            self.cases.append(True)
            self.indent(1)
        elif not self.cases:
            return False
        elif self.cases[-1] and text == "|":
            self.put(("punct", text, spaced))
        elif self.cases[-1] and text == ")":
            if self.blocks:
                self.blocks.pop()  # the `(` a pattern may open with
            self.put(token)
            self.line["arm"] = True
            self.cases[-1] = False
            self.indent(1)
        elif text == ";;":
            self.indent(0 if self.cases[-1] else -1)
            self.cases[-1] = True
        elif kind == "word" and text == "esac":
            self.indent(-1 if self.cases.pop() else -2)
            self.put(token)
        else:
            return False
        return True

    def group(self, index: int, token: Token) -> None:
        kind, text, spaced = token
        if kind == "here":
            self.put(("str", "@'…'", spaced))
            self.line.setdefault("bodies", []).append(text)
        elif kind == "open":
            over = text == "{" and False not in self.blocks and broken(self.found, index)
            self.put(token)
            self.blocks.append(over)
            if over:
                self.indent(1)
        else:
            if self.blocks and self.blocks.pop():
                self.indent(-1)
            self.put(token)

    def plain(self, token: Token) -> None:
        kind, text, _ = token
        inline = False in self.blocks  # inside a block kept on its line, nothing splits
        if kind == "nl":
            if not inline:
                self.flush()
        elif kind == "op" and not inline and text == "&" and self.line["words"]:
            self.put(token)  # sent to the background: it ends its line
            self.flush()
        elif kind == "op" and not inline and text != "&":
            self.flush("" if text.startswith(";") else text)
        else:
            self.put(token)
            if kind == "redir" and text.startswith("<<") and text != "<<<":
                self.waiting.append(self.line)


def split(found: list[Token]) -> list[Line]:
    return Splitter(found).read()


# --- roles and shortening -------------------------------------------------------------------


def short_path(text: str) -> str:
    """A long path with its middle left out: where it starts and what it names."""
    if len(text) <= PATH_CHARS or not re.search(r"[\\/]", text) or re.search(r"\s\S+\s\S+\s\S+\s", text):
        return text if len(text) <= STRING_CHARS else text[: STRING_CHARS - 2] + "…" + text[-1]
    cut = re.search(r"^[^\\/]*[\\/]+[^\\/]*[\\/]", text)
    head = cut.group(0) if cut and len(cut.group(0)) < 24 else text[:12]
    tail = text[-30:]
    at = re.search(r"[\\/]", tail[:-4])
    return f"{head}…{tail[at.start() :] if at else tail}"


def word_role(text: str, expect: bool) -> tuple[str, bool]:
    """A bare word's role, and whether the word after it names a command."""
    role, after = "text", False
    if text in KEYWORDS and (expect or text in ANYWHERE):
        role, after = "kw", text in LEADS_A_COMMAND
    elif text.startswith("$"):
        role, after = "var", expect
    elif text in ("=", "+=", "-=") or (expect and text in ("&", ".")):
        role, after = "op", True
    elif expect and ASSIGNMENT.match(text):
        role, after = "var", True
    elif text.startswith("-") and len(text) > 1:
        role = "flag"
    elif expect:
        role = "cmd"
    return role, after


def paint(kind: str, text: str, expect: bool) -> tuple[str, bool]:
    if kind == "word":
        return word_role(text, expect)
    fixed = {"open": ("punct", True), "close": ("punct", False), "op": ("op", True), "str": ("str", False)}
    return fixed.get(kind, (kind, expect))


# --- patterns -------------------------------------------------------------------------------

# A regular expression's parts, each with its role: escapes, classes, groups and `|`, counts, anchors.
REGEX_PARTS = re.compile(
    r"(?P<rxe>\\.)"
    r"|(?P<rxc>\[\^?\]?(?:\\.|[^\]\\])*\])"
    r"|(?P<rxg>\((?:\?(?:[:=!>]|<[=!]|P?<\w+>|[a-zA-Z-]+:?))?|\)|\|)"
    r"|(?P<rxq>[*+?]\??|\{\d*,?\d*\}\??)"
    r"|(?P<rxa>[\^$.])"
    r"|(?P<rx>[^\\\[()|*+?{^$.]+|.)"
)
GLOB_PARTS = re.compile(r"(?P<rxq>\*\*?|\?)|(?P<rxc>\[[^\]]*\])|(?P<rxg>[{},])|(?P<rx>[^*?\[{},]+|.)")

# Commands whose first argument that is no option is a regular expression.
SEARCHERS = frozenset({"rg", "grep", "egrep", "ag", "ack", "sed", "select-string", "sls"})
# Their options that take a value, which is then no pattern.
VALUED = frozenset(
    {"-A", "-B", "-C", "-m", "-g", "-t", "-T", "-f", "-d", "-D"}
    | {"--glob", "--type", "--type-not", "--max-depth", "--max-count", "--context"}
)
VALUED_PS = frozenset({"-path", "-literalpath", "-context", "-encoding", "-include", "-exclude"})
# PowerShell operators that take a regular expression on their right.
MATCHES = re.compile(r"^-[ci]?(?:not)?(?:match|replace|split)$", re.IGNORECASE)


def pattern_spans(pattern: str, glob: bool = False) -> list[list[str]]:
    """A regular expression, or a glob, as `[role, text]` pieces."""
    out: list[list[str]] = []
    for found in (GLOB_PARTS if glob else REGEX_PARTS).finditer(pattern):
        role = str(found.lastgroup)
        if out and out[-1][0] == role == "rx":
            out[-1][1] += found.group()
        else:
            out.append([role, found.group()])
    return out


def quoted_pattern(text: str) -> list[list[str]]:
    """A command's pattern argument, its quotes left as a string's."""
    text = text if len(text) <= STRING_CHARS else text[: STRING_CHARS - 2] + "…" + text[-1]
    if len(text) > 1 and text[0] in "\"'" and text[-1] == text[0]:
        return [["str", text[0]], *pattern_spans(text[1:-1]), ["str", text[0]]]
    return pattern_spans(text)


def patterns(words: list[str]) -> set[int]:
    """Which of a step's words are regular expressions."""
    found = {i + 1 for i, word in enumerate(words) if MATCHES.match(word) and i + 1 < len(words)}
    for start, word in enumerate(words):
        name = re.split(r"[\\/]", word)[-1].removesuffix(".exe").lower()
        if name not in SEARCHERS:
            continue
        rest = words[start + 1 :]
        options = {each.lower() for each in rest if each.startswith("-")}
        if options & {"-f", "--fixed-strings", "-simplematch"} and name != "sed":
            break
        explicit = {i + 1 for i, each in enumerate(rest) if each in ("-e", "--regexp") or each.lower() == "-pattern"}
        skipped = False
        for i, each in enumerate(rest):
            if explicit:
                break
            if skipped:
                skipped = False
            elif each.startswith("-"):
                skipped = each in VALUED or each.lower() in VALUED_PS
            else:
                explicit = {i}
        found |= {start + 1 + i for i in explicit if i < len(rest)}
        break
    return found


def roles(words: list[list[Token]], shorten: bool = True) -> Painted:
    expect = True  # whether the next word names a command
    out: Painted = []
    regex = patterns(["".join(token[1] for token in word) for word in words])
    for index, word in enumerate(words):
        painted: list[list[str]] = []
        for kind, text, _ in word:
            role, expect = paint(kind, text, expect)
            if index in regex and kind in ("word", "str"):
                painted.extend(quoted_pattern(text))
            else:
                painted.append([role, short_path(text) if shorten and kind in ("word", "str") else text])
        out.append(painted)
    return out


def painted_line(line: Line) -> Painted:
    painted = roles(line["words"])
    if line.get("arm"):  # a `case` pattern is matched, not run
        fixed = ("punct", "close")
        painted = [[["punct" if role in fixed else "str", text] for role, text in word] for word in painted]
    alone = not line["op"] and len(painted) == 1 and [role for role, _ in painted[0]] == ["str"]
    if alone and painted[0][0][1] != "@'…'":  # a here-string's stand-in is not something printed
        painted[0][0][0] = "echo"
    return painted


# --- blocks ---------------------------------------------------------------------------------


def language_of(word: str) -> str:
    """The language a word of a command runs: an interpreter's, or a script file's."""
    if PYTHONS.search(word):
        return "python"
    if found := SHELLS.search(word):
        return "powershell" if found.group(1) in ("pwsh", "powershell") else "bash"
    found = SCRIPT_FILE.search(word)
    return EXTENSIONS[found.group(1)] if found else ""


def python_role(found: list[tokenize.TokenInfo], index: int) -> str:
    token = found[index]
    kind = tokenize.tok_name[token.type]
    if kind == "STRING" or kind.startswith("FSTRING"):
        return "str"
    if kind in ("COMMENT", "NUMBER"):
        return "comment" if kind == "COMMENT" else "num"
    if kind != "NAME":
        return "text"
    if keyword.iskeyword(token.string):
        return "kw"
    after = found[index + 1].string if index + 1 < len(found) else ""
    before = found[index - 1].string if index else ""
    return "cmd" if after == "(" or before in ("def", "class") else "text"


def python_colours(source: str) -> list[tuple[str, str]]:
    """Each token of a Python text with its role, as far as it can be read."""
    found: list[tokenize.TokenInfo] = []
    with contextlib.suppress(tokenize.TokenError, SyntaxError):  # a script cut short keeps what was read
        found.extend(tokenize.generate_tokens(io.StringIO(source).readline))
    return [(python_role(found, i), token.string) for i, token in enumerate(found) if token.string.strip()]


def shell_colours(source: str, powershell: bool) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    statement: list[Token] = []
    for token in [*tokens(source, powershell), ("nl", "\n", False)]:
        if token[0] not in ("nl", "op"):
            statement.append(token)
            continue
        out.extend((role, t) for word in roles([[each] for each in statement], shorten=False) for role, t in word)
        statement = []
        if token[0] == "op":
            out.append(("op", token[1]))
    return out


def spans(source: str, coloured: list[tuple[str, str]]) -> list[list[list[str]]]:
    """The text's rows as `[role, text]` pieces, spacing included."""
    rows: list[list[list[str]]] = [[]]
    at = 0

    def put(role: str, piece: str) -> None:
        for number, part in enumerate(piece.split("\n")):
            if number:
                rows.append([])
            if part:
                rows[-1].append([role, part])

    for role, token in coloured:
        found = source.find(token, at)
        if found < 0:
            continue
        put("text", source[at:found])
        put(role, token)
        at = found + len(token)
    put("text", source[at:])
    return rows


def body_block(depth: int, body: str, style: str, lang: str = "") -> Line:
    rows = body.strip("\n").split("\n")
    shown = [row if len(row) <= ROW_CHARS else row[:ROW_CHARS] + "…" for row in rows[:BODY_LINES]]
    source = "\n".join(shown)
    coloured: list[tuple[str, str]] = []
    if lang == "python":
        coloured = python_colours(source)
    elif lang:
        coloured = shell_colours(source, lang == "powershell")
    block: Line = {"depth": depth, "body": source, "spans": spans(source, coloured), "cut": len(rows) - len(shown)}
    return block | {"style": style, "lang": lang}


def script_language(body: str, around: list[Line]) -> str:
    """What a here-string holds: named by what takes it on the lines around, else by its look."""
    for line in around:
        for word in line.get("words", []):
            if lang := language_of("".join(token[1] for token in word)):
                return lang
    return next((lang for lang, pattern in SNIFF if pattern.search(body)), "")


# --- programs inside a string ---------------------------------------------------------------


def statements(program: str) -> str:
    """An inline Python program with each statement on its own line."""
    out: list[str] = []
    depth, quote, i = 0, "", 0
    while i < len(program):
        char = program[i]
        step = 2 if quote and char == "\\" else 1
        if quote:
            quote = "" if char == quote else quote
        elif char == ";" and not depth:
            char = "\n"
            step = len(program[i:]) - len(program[i + 1 :].lstrip(" "))
        else:
            quote = char if char in "\"'" else ""
            depth += (char in "([{") - (char in ")]}")
        out.append(program[i : i + 2] if step == 2 and char == "\\" else char)
        i += step
    return "".join(out).strip()


def inline_program(line: Line) -> tuple[str, str] | None:
    """Take the program out of `python -c '…'` or `bash -lc '…'`: its language and its text."""
    language = ""
    flagged = False
    for word in line["words"]:
        kind, text, spaced = word[0]
        worth_it = len(text) > INLINE_CHARS or any(mark in text for mark in (";", "|", "&&", "\n"))
        if flagged and kind == "str" and len(text) > 2 and worth_it:
            word[0] = ("str", f"{text[0]}…{text[0]}", spaced)
            return language, text[1:-1]
        flagged = bool(language) and kind == "word" and bool(RUNS_A_STRING.match(text))
        if kind == "word" and (found := PYTHONS.search(text) or SHELLS.search(text)):
            language = "python" if found.re is PYTHONS else found.group(1)
    return None


def long_strings(line: Line) -> list[str]:
    """Take the strings that run over several lines out of a line's words: each would stretch its
    step to the height of the whole string."""
    taken: list[str] = []
    for word in line["words"]:
        for index, (kind, text, spaced) in enumerate(word):
            if kind == "str" and "\n" in text.strip() and len(text) > INLINE_CHARS:
                word[index] = ("str", f"{text[0]}…{text[0]}", spaced)
                taken.append(text[1:-1])
    return taken


def program_lines(language: str, source: str, depth: int) -> list[Line]:
    """An inline program: Python as a block, a shell's as steps of its own."""
    if language == "python":
        return [body_block(depth, statements(source), "script", "python")]
    powershell = language in ("pwsh", "powershell")
    lang = "powershell" if powershell else "bash"
    inner = layout(source, powershell, nested=True)
    return [each | {"depth": each["depth"] + depth, "lang": each.get("lang") or lang} for each in inner]


# --- the whole command ----------------------------------------------------------------------


def indent_bash(lines: list[Line]) -> None:
    """Indent what `do` and `then` open, which bash writes without brackets."""
    opened = 0
    for line in lines:
        first = line["words"][0][0][1] if line.get("words") else ""
        if first in ("done", "fi", "esac", "else", "elif"):
            opened = max(0, opened - 1)
        line["depth"] += opened
        if first in ("do", "then", "else"):
            opened += 1


# What closes a block stands where the line that opened it does.
CLOSERS = ("}", ")", "done", "fi", "esac", "else", "elif")


def place(lines: list[Line]) -> None:
    """Set each line's `indent`, so that what starts at a block's column is always one statement."""
    at: dict[int, int] = {}  # depth -> the column of the last line there
    for line in lines:
        depth = line["depth"]
        base = at.get(depth - 1, -1) + 1 if depth else 0
        if "body" in line:
            line["indent"] = base
            continue
        first = line["words"][0][0][1]
        if depth in at and first in CLOSERS:
            line["indent"] = at[depth]
        else:  # the first line of a block opens it, whatever joins it
            line["indent"] = base + (2 if line["op"] and depth in at else 0)
        at = {d: column for d, column in at.items() if d < depth} | {depth: line["indent"]}


def layout(command: str, powershell: bool, nested: bool = False) -> list[Line]:
    out: list[Line] = []
    found = split(tokens(command, powershell))
    if not powershell:
        indent_bash(found)
    message = False  # whether the line before commits, so a body after it is its message
    for index, line in enumerate(found):
        if "body" in line:
            around = [*found[max(0, index - 1) : index], *found[index + 1 : index + 3]]
            style = "message" if message else "script"
            language = "" if message else script_language(line["body"], around)
            out.append(body_block(line["depth"], line["body"], style, language))
            continue
        program = None if nested else inline_program(line)
        strings = long_strings(line)
        texts = [word[0][1] for word in line["words"]]
        message = "commit" in texts and any(t in texts for t in ("-m", "-F", "--body", "-am"))
        out.append({"depth": line["depth"], "op": line["op"], "words": painted_line(line)})
        below = line["depth"] + 1
        out.extend(body_block(below, each, "script", script_language(each, [])) for each in strings)
        if program:
            out.extend(program_lines(*program, below))
    if not nested:
        place(out)
    return out[:MAX_LINES]


def run_by(line: Line) -> str:
    """The language one line runs: its command's, or that of what a launcher or `&` is given."""
    words = ["".join(piece[1] for piece in word) for word in line.get("words", [])]
    for index, word in enumerate(line.get("words", [])):
        role = word[0][0]
        if role == "op" and words[index] in ("&", "."):
            given = words[index + 1 : index + 2]
        elif role == "cmd":
            given = words[index:] if words[index] in LAUNCHERS else [words[index]]
        else:
            continue
        if found := next((lang for each in given if len(each) < 200 and (lang := language_of(each))), ""):
            return found
    return ""


def runs(lines: list[Line]) -> list[str]:
    """The script languages a laid out command runs, in the order it names them."""
    seen = (lang for line in lines for lang in (line.get("lang"), run_by(line)) if lang)
    return list(dict.fromkeys(seen))
