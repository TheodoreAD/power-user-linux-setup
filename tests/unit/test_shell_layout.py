"""The session panel's layout of a shell command: the steps of a chain, the blocks inside it and the
script languages it runs."""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any]
# Structural: lines are JSON for the mod.

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_HELPER = Path(__file__).parents[2] / "config" / "herdr-app" / "mods" / "session-panel" / "shell_layout.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("shell_layout", _HELPER)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sl = _load()


def _read(command: str, powershell: bool = True) -> list[tuple[str, int, str]]:
    """Each line as its operator, depth and text; a block as `body`, its depth and its text."""
    shown = []
    for line in sl.layout(command, powershell):
        if "body" in line:
            shown.append(("body", line["depth"], line["body"]))
        else:
            shown.append((line["op"], line["depth"], " ".join("".join(t for _, t in w) for w in line["words"])))
    return shown


def _blocks(command: str, powershell: bool = True) -> list[dict[str, Any]]:
    return [line for line in sl.layout(command, powershell) if "body" in line]


def test_each_step_of_a_chain_is_a_line_that_names_how_it_is_joined():
    assert _read("git add a && git commit; ls | head || echo no", powershell=False) == [
        ("", 0, "git add a"),
        ("&&", 0, "git commit"),
        ("", 0, "ls"),
        ("|", 0, "head"),
        ("||", 0, "echo no"),
    ]


def test_an_operator_inside_quotes_or_a_short_block_does_not_split():
    assert _read("Get-Process | Where-Object { $_.Name -match 'a|b;c' }") == [
        ("", 0, "Get-Process"),
        ("|", 0, "Where-Object { $_.Name -match 'a|b;c' }"),
    ]


def test_a_block_with_steps_of_its_own_is_indented():
    assert _read("if ($code -eq 0) { git push; git log } else { $out }") == [
        ("", 0, "if ($code -eq 0) {"),
        ("", 1, "git push"),
        ("", 1, "git log"),
        ("", 0, "} else { $out }"),
    ]


def test_bash_loops_are_indented_without_brackets():
    lines = _read("for f in a b; do echo $f; done", powershell=False)

    assert [(depth, text) for _, depth, text in lines] == [(0, "for f in a b"), (0, "do echo $f"), (0, "done")]


def test_a_case_keeps_its_patterns_whole_and_indents_each_arm():
    lines = _read("case $1 in\nstart|run) echo go ;;\n*) echo no; exit 1 ;;\nesac\necho after", powershell=False)

    assert [(depth, text) for _, depth, text in lines] == [
        (0, "case $1 in"),
        (1, "start|run)"),
        (2, "echo go"),
        (1, "*)"),
        (2, "echo no"),
        (2, "exit 1"),
        (0, "esac"),
        (0, "echo after"),
    ]


def test_a_heredoc_goes_under_the_command_that_opened_it():
    command = "cat <<'EOF' | python3 - > out.txt && echo ok\nimport os\nprint(os.sep)\nEOF"

    assert _read(command, powershell=False) == [
        ("", 0, "cat <<'EOF'"),
        ("body", 1, "import os\nprint(os.sep)"),
        ("|", 0, "python3 - > out.txt"),
        ("&&", 0, "echo ok"),
    ]
    assert _blocks(command, powershell=False)[0]["lang"] == "python"


def test_a_here_string_is_a_block_in_the_language_of_what_takes_it():
    (block,) = _blocks("@'\nx = 1  # one\n'@ | Set-Content edit.py; python edit.py")

    assert (block["lang"], block["style"]) == ("python", "script")
    assert [role for role, text in block["spans"][0] if text.strip()] == ["text", "text", "num", "comment"]


def test_a_commit_message_is_prose_not_a_script():
    (block,) = _blocks("git commit -m @'\nsubject\n\nimport nothing\n'@ -- a")

    assert (block["style"], block["lang"], block["body"]) == ("message", "", "subject\n\nimport nothing")


def test_an_inline_python_program_is_one_statement_a_line():
    assert _read('python -c "import os; print(os.sep)"') == [
        ("", 0, 'python -c "…"'),
        ("body", 1, "import os\nprint(os.sep)"),
    ]


def test_a_short_inline_shell_program_is_still_broken_into_its_steps():
    assert _read("wsl -e zsh -lic 'cd x && ls | tail'") == [
        ("", 0, "wsl -e zsh -lic '…'"),
        ("", 1, "cd x"),
        ("&&", 1, "ls"),
        ("|", 1, "tail"),
    ]


def test_a_string_over_several_lines_becomes_a_block():
    lines = _read("$t.Replace('first line of the old text\nsecond line of the old text', 'x')")

    assert lines[0][2] == "$t.Replace('…', 'x')"
    assert lines[1] == ("body", 1, "first line of the old text\nsecond line of the old text")


def test_a_long_path_keeps_where_it_starts_and_what_it_names():
    ((_, _, text),) = _read(r'Get-Item "C:\Users\someone\AppData\Local\Temp\claude\a-very-long-session-id\notes.txt"')

    assert text.startswith(r'Get-Item "C:\Users\…')
    assert text.endswith(r'notes.txt"')


@pytest.mark.parametrize(
    ("command", "languages"),
    [
        ("uv run pytest x.py", ["python"]),
        ("./install.sh --dev", ["bash"]),
        (r"& $py .\a.ps1", ["powershell"]),
        ("wsl -e bash -lc 'ls; python3 -V'", ["bash", "python"]),
        ("git add tasks/ai.py", []),
        ("rg python docs", []),
        ("cat run.sh | head", []),
    ],
    ids=["launcher", "script", "call-operator", "nested", "a-file-named", "a-word-named", "a-file-read"],
)
def test_only_what_a_command_runs_names_a_language(command, languages):
    assert sorted(sl.runs(sl.layout(command, True))) == sorted(languages)


def test_only_a_string_that_is_printed_reads_as_a_label():
    (label,) = sl.layout('"--- pipes"', True)
    holder = sl.layout("@'\nx\n'@ | Set-Content a.txt", True)[0]

    assert label["words"][0][0][0] == "echo"
    assert holder["words"][0][0][0] == "str"


def test_a_long_block_is_sent_whole_for_the_view_to_shorten():
    command = "@'\n" + "\n".join(f"x{n} = {n}" for n in range(50)) + "\n'@ | python -"
    (block,) = _blocks(command)

    assert (len(block["spans"]), block["cut"]) == (50, 0)


def _columns(command: str, powershell: bool = True) -> list[tuple[str, int, str]]:
    lines = [line for line in sl.layout(command, powershell) if "words" in line]
    return [(line["op"], line["indent"], " ".join("".join(t for _, t in w) for w in line["words"])) for line in lines]


def test_only_a_statement_starts_at_the_edge_and_its_steps_stand_under_it():
    assert _columns("git add a && git commit | head; ls", powershell=False) == [
        ("", 0, "git add a"),
        ("&&", 2, "git commit"),
        ("|", 2, "head"),
        ("", 0, "ls"),
    ]


def test_a_block_opened_by_a_joined_step_indents_from_that_step():
    command = "Get-ChildItem | ForEach-Object { git add $_; git log | head } | Out-Null"

    assert _columns(command) == [
        ("", 0, "Get-ChildItem"),
        ("|", 2, "ForEach-Object {"),
        ("", 3, "git add $_"),
        ("", 3, "git log"),
        ("|", 5, "head"),
        ("", 2, "}"),
        ("|", 2, "Out-Null"),
    ]


def test_a_bash_loop_closes_where_it_opened():
    lines = _columns("for f in a; do cat $f && echo ok; done", powershell=False)

    shown = [(column, text) for _, column, text in lines]
    assert shown == [(0, "for f in a"), (0, "do cat $f"), (1, "echo ok"), (0, "done")]


def _patterns(command: str, powershell: bool = True) -> list[str]:
    """The words of a command that are drawn as regular expressions."""
    return [
        "".join(text for _, text in word)
        for line in sl.layout(command, powershell)
        for word in line.get("words", [])
        if any(role.startswith("rx") for role, _ in word)
    ]


@pytest.mark.parametrize(
    ("command", "powershell", "found"),
    [
        (r"rg -n -A 3 'def \w+\(' src", True, [r"'def \w+\('"]),
        ("git log | grep -i -e fix$ -e x", False, ["fix$", "x"]),
        ("sed -n 's/a+/b/p' notes.txt", False, ["'s/a+/b/p'"]),
        ("$name -match '^v\\d+'", True, ["'^v\\d+'"]),
        ("Select-String -Path a.log -Pattern 'err(or)?'", True, ["'err(or)?'"]),
        ("rg -F 'a.b(' src", True, []),
        ("git commit -m 'fix (a|b)'", True, []),
    ],
    ids=["rg", "grep -e", "sed", "-match", "Select-String", "fixed strings", "not a search"],
)
def test_what_a_command_searches_for_is_known_to_be_a_pattern(command, powershell, found):
    assert _patterns(command, powershell) == found


def test_a_long_pattern_is_not_shortened_like_a_path():
    pattern = r"'^(?P<root>[\w.-]+)/(?P<area>[\w.-]+)/(?P<name>[\w.-]+)\.(py|js)$'"

    assert _patterns(f"rg {pattern}") == [pattern]


def test_a_pattern_is_read_as_its_parts():
    assert sl.pattern_spans(r"^a(?:b|c)[^x]+\d{2}.$") == [
        ["rxa", "^"],
        ["rx", "a"],
        ["rxg", "(?:"],
        ["rx", "b"],
        ["rxg", "|"],
        ["rx", "c"],
        ["rxg", ")"],
        ["rxc", "[^x]"],
        ["rxq", "+"],
        ["rxe", "\\d"],
        ["rxq", "{2}"],
        ["rxa", "."],
        ["rxa", "$"],
    ]
    assert sl.pattern_spans("**/*.{js,ts}", glob=True) == [
        ["rxq", "**"],
        ["rx", "/"],
        ["rxq", "*"],
        ["rx", "."],
        ["rxg", "{"],
        ["rx", "js"],
        ["rxg", ","],
        ["rx", "ts"],
        ["rxg", "}"],
    ]
