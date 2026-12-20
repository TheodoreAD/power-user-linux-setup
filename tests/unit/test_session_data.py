"""Unit tests for the session-panel mod's helper, config/herdr-app/mods/session-panel/session_data.py.

The helper ships inside the mod folder and runs on whatever Python it meets, so it is loaded by
path rather than imported from `tasks`. The transcripts are built here, record by record, in the
shape Claude Code writes them; nothing reads ~/.claude and the cache goes under tmp_path.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any, no-any-return-implicit]
# Structural: a module loaded by path is a bare ModuleType, so every name read from it is Any,
# and the records are JSON shaped like Claude Code's, which the helper types as Any.

import importlib.util
import json
import os
import subprocess
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_MODS = Path(__file__).parents[2] / "config" / "herdr-app" / "mods"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("session_data", _MODS / "session-panel" / "session_data.py")
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


sd = _load()

CWD = "/work/repo"


def _stamp(second: int) -> str:
    return f"2026-12-19T10:00:{second:02d}.000Z"


def _prompt(text: str, second: int, **extra: Any) -> dict[str, Any]:
    return {"type": "user", "timestamp": _stamp(second), "cwd": CWD, "message": {"content": text}, **extra}


def _assistant(second: int, *blocks: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"type": "assistant", "timestamp": _stamp(second), "message": {"content": list(blocks)}, **extra}


def _tool(name: str, tool_id: str, **args: Any) -> dict[str, Any]:
    return {"type": "tool_use", "id": tool_id, "name": name, "input": args}


def _result(second: int, tool_id: str, *, error: bool = False) -> dict[str, Any]:
    block = {"type": "tool_result", "tool_use_id": tool_id, "is_error": error, "content": "x"}
    return {"type": "user", "timestamp": _stamp(second), "message": {"content": [block]}}


def _text(text: str) -> dict[str, Any]:
    return {"type": "text", "text": text}


def _write(path: Path, records: list[dict[str, Any]]) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return path


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch) -> Path:
    folder = tmp_path / "cache"
    monkeypatch.setattr(sd, "CACHE", folder)
    return folder


def _timeline(tmp_path: Path, records: list[dict[str, Any]], limit: int = 0) -> dict[str, Any]:
    return sd.present(sd.load(_write(tmp_path / "s1.jsonl", records)), limit)


def test_each_real_prompt_starts_a_turn_and_the_rest_of_the_conversation_does_not():
    not_prompts = [
        _prompt("meta", 1, isMeta=True),
        _prompt("summary", 1, isCompactSummary=True),
        _prompt("subagent", 1, isSidechain=True),
        _prompt("<local-command-stdout>ok</local-command-stdout>", 1),
        _prompt("<system-reminder>note</system-reminder>", 1),
        _result(1, "t0"),
        {"type": "user", "timestamp": _stamp(1), "message": {"content": [{"type": "image"}]}},
    ]
    state = sd.empty_state()
    sd.feed(state, [json.dumps(r) for r in [*not_prompts, _prompt("first\nsecond line", 2), _prompt("again", 9)]])
    assert [t["prompt"] for t in state["turns"]] == ["first", "again"]


def test_a_slash_command_is_a_prompt_named_by_the_command_and_its_arguments():
    record = _prompt("<command-name>/loop</command-name><command-args>5m /foo</command-args>", 1)
    state = sd.empty_state()
    sd.feed(state, [json.dumps(record)])
    assert state["turns"][0]["prompt"] == "/loop 5m /foo"
    assert sd.prompt_text(_prompt("<command-name>/clear</command-name>", 2)) is None


def test_a_prompt_sent_while_the_agent_works_counts_only_when_a_person_sent_it():
    def queued(origin: dict[str, Any]) -> dict[str, Any]:
        attachment = {"type": "queued_command", "prompt": "also this", "commandMode": "prompt", "origin": origin}
        return {"type": "attachment", "timestamp": _stamp(5), "attachment": attachment}

    state = sd.empty_state()
    records = [_prompt("go", 1), queued({"kind": "task-notification"}), queued({"kind": "human"})]
    sd.feed(state, [json.dumps(r) for r in records])
    assert [t["prompt"] for t in state["turns"]] == ["go", "also this"]


def _call(second: int, message: str, usage: tuple[int, int, int, int], *blocks: dict[str, Any], **extra: Any):
    """An assistant record of the model call `message`, with the tokens the API reported for it."""
    names = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens")
    record = _assistant(second, *blocks, **extra)
    record["message"] |= {"id": message, "usage": dict(zip(names, usage, strict=True))}
    return record


def _subagent(tmp_path: Path, name: str, records: list[dict[str, Any]], call: str | None = None) -> Path:
    """A subagent's transcript where Claude Code keeps it, beside the session `s1`."""
    folder = tmp_path / "s1" / "subagents"
    folder.mkdir(parents=True, exist_ok=True)
    if call:
        (folder / f"agent-{name}.meta.json").write_text(json.dumps({"toolUseId": call}), encoding="utf-8")
    return _write(folder / f"agent-{name}.jsonl", records)


def _tokens(uncached: int, write: int, read: int, out: int) -> dict[str, int]:
    return {"in": uncached, "write": write, "read": read, "out": out}


def test_tokens_are_counted_once_per_model_call_and_split_by_prompt(tmp_path):
    records = [
        _prompt("go", 1),
        # One call written as two records, each repeating its usage.
        _call(2, "m1", (10, 200, 3000, 40), _text("looking")),
        _call(3, "m1", (10, 200, 3000, 40), _tool("PowerShell", "c1", command="ls")),
        _call(4, "m2", (1, 2, 3, 4), _text("done")),
        _prompt("more", 5),
        _call(6, "m3", (5, 6, 7, 8), _text("done")),
    ]
    timeline = _timeline(tmp_path, records)

    assert [t["tokens"] for t in timeline["turns"]] == [_tokens(5, 6, 7, 8), _tokens(11, 202, 3003, 44)]
    assert timeline["tokens"] == _tokens(16, 208, 3010, 52)


def test_a_subagents_tokens_go_to_the_prompt_that_started_it(tmp_path):
    records = [
        _prompt("go", 10),
        _call(11, "m1", (1, 1, 1, 1), _tool("Agent", "a1", description="Find callers")),
        _prompt("more", 30),
        _call(31, "m2", (2, 2, 2, 2), _text("done")),
    ]
    # It ran on past the next prompt, and started one of its own, which no call here names.
    _subagent(tmp_path, "one", [_call(12, "s1", (100, 0, 0, 5)), _call(40, "s2", (100, 0, 0, 5))], call="a1")
    _subagent(tmp_path, "nested", [_call(20, "n1", (7, 0, 0, 0))], call="elsewhere")
    later, first = _timeline(tmp_path, records)["turns"]

    assert first["agent_tokens"] == _tokens(207, 0, 0, 10)
    assert first["tokens"] == _tokens(208, 1, 1, 11)
    assert later["agent_tokens"] == _tokens(0, 0, 0, 0)


def test_what_a_subagent_uses_between_two_runs_is_added_once(tmp_path):
    transcript = _write(tmp_path / "s1.jsonl", [_prompt("go", 1), _call(2, "m1", (1, 0, 0, 0), _tool("Agent", "a1"))])
    agent = _subagent(tmp_path, "one", [_call(3, "s1", (10, 0, 0, 0))], call="a1")
    assert sd.present(sd.load(transcript), 0)["tokens"] == _tokens(11, 0, 0, 0)

    with agent.open("a", encoding="utf-8") as f:
        f.write(json.dumps(_call(4, "s1", (10, 0, 0, 0))) + "\n" + json.dumps(_call(5, "s2", (20, 0, 0, 0))) + "\n")

    assert sd.present(sd.load(transcript), 0)["tokens"] == _tokens(31, 0, 0, 0)


def test_a_transcript_that_holds_its_subagents_records_counts_them_as_the_subagents(tmp_path):
    records = [_prompt("go", 1), _call(2, "s1", (4, 0, 0, 2), _text("inside"), isSidechain=True)]
    (turn,) = _timeline(tmp_path, records)["turns"]

    assert turn["agent_tokens"] == turn["tokens"] == _tokens(4, 0, 0, 2)
    assert turn["reply"] == ""


def test_pasted_text_shows_its_words_not_the_tags_around_them():
    record = _prompt('<pasted_content id="1a">\nContinue the work.\n</pasted_content id="1a">', 1)
    assert sd.prompt_text(record) == "Continue the work."


def test_a_turn_collects_files_commands_subagents_the_last_reply_and_how_long_it_took(tmp_path):
    records = [
        _prompt("fix it", 10),
        _assistant(11, _text("looking"), _tool("PowerShell", "c1", command="git status\nmore")),
        _assistant(
            12,
            _tool("Agent", "a1", description="Find callers"),
            _tool("Edit", "e1", file_path=f"{CWD}/src/a.py", old_string="x\n", new_string="y\nz\n"),
        ),
        _assistant(25, _text("done, all fixed")),
    ]
    (turn,) = _timeline(tmp_path, records)["turns"]
    assert turn["seconds"] == 15
    assert [(c["kind"], c["label"]) for c in turn["calls"]] == [
        ("shell", "git status"),
        ("agent", "Find callers"),
        ("edit", "src/a.py"),
    ]
    assert turn["reply"] == "done, all fixed"
    assert turn["files"] == [{"path": "src/a.py", "added": 2, "removed": 1, "calls": ["e1"]}]


def test_lines_are_counted_per_tool_and_a_file_changed_twice_is_listed_once(tmp_path):
    records = [
        _prompt("go", 1),
        _assistant(2, _tool("Edit", "e1", file_path=f"{CWD}/a.py", old_string="a\nb\nc", new_string="a\nB\nc")),
        _assistant(
            3,
            _tool(
                "MultiEdit",
                "e2",
                file_path=f"{CWD}/a.py",
                edits=[{"old_string": "a", "new_string": "a\na"}, {"old_string": "c", "new_string": ""}],
            ),
        ),
        _assistant(4, _tool("Write", "w1", file_path="/elsewhere/new.txt", content="1\n2\n3\n")),
        _assistant(5, _tool("NotebookEdit", "n1", notebook_path=f"{CWD}/n.ipynb", new_source="print(1)")),
    ]
    files = {f["path"]: (f["added"], f["removed"]) for f in _timeline(tmp_path, records)["turns"][0]["files"]}
    assert files == {"a.py": (1 + 1, 1 + 1), "/elsewhere/new.txt": (3, 0), "n.ipynb": (1, 0)}


def test_an_edit_whose_tool_result_is_an_error_is_not_listed(tmp_path):
    records = [
        _prompt("go", 1),
        _assistant(2, _tool("Edit", "bad", file_path=f"{CWD}/a.py", old_string="a", new_string="b")),
        _result(3, "bad", error=True),
        _assistant(4, _tool("Edit", "ok", file_path=f"{CWD}/b.py", old_string="a", new_string="b")),
        _result(5, "ok"),
    ]
    assert [f["path"] for f in _timeline(tmp_path, records)["turns"][0]["files"]] == ["b.py"]


def test_a_call_carries_its_kind_a_telling_label_and_whether_it_finished_or_failed(tmp_path):
    records = [
        _prompt("go", 1),
        _assistant(2, _tool("PowerShell", "c1", command="# why\n\ncd /tmp; git log -n 3", description="Read history")),
        _result(3, "c1", error=True),
        _assistant(4, _tool("Grep", "g1", pattern="def main", path=f"{CWD}/src")),
        _assistant(5, _tool("mcp__docs__search", "m1", query="hooks")),
    ]
    command, search, other = _timeline(tmp_path, records)["turns"][0]["calls"]

    assert command["label"] == "cd /tmp; git log -n 3"
    assert (command["desc"], command["program"]) == ("Read history", "git")
    assert command["done"]
    assert command["failed"]
    assert (search["kind"], search["done"]) == ("search", False)
    assert search["label"] == "def main  in src"
    assert (other["kind"], other["label"]) == ("other", "docs · search  hooks")


def test_the_session_totals_count_calls_across_every_turn_not_only_the_shown_ones(tmp_path):
    records = [
        _prompt("one", 1),
        _assistant(2, _tool("Bash", "c1", command="ls"), _tool("Edit", "e1", file_path=f"{CWD}/a", new_string="x")),
        _prompt("two", 3),
        _assistant(4, _tool("Edit", "e2", file_path=f"{CWD}/a", new_string="y"), _tool("Task", "t1")),
    ]
    timeline = _timeline(tmp_path, records, limit=1)

    assert len(timeline["turns"]) == 1
    assert timeline["totals"] == {"commands": 1, "subagents": 1, "files": 1, "calls": 4}


def test_a_call_in_full_has_its_command_and_output_without_terminal_codes(tmp_path):
    output = {"type": "tool_result", "tool_use_id": "c1", "content": "\x1b[32mok\x1b[0m\r\nloading\rdone\r\n"}
    records = [
        _prompt("go", 1),
        _assistant(2, _tool("Bash", "c1", command="make\nmake test")),
        {"type": "user", "timestamp": _stamp(3), "message": {"content": [output]}},
    ]
    path = _write(tmp_path / "s1.jsonl", records)

    (call,) = sd.call_details(path, ["c1", "absent"], full=False)

    assert call["input"] == "make\nmake test"
    assert (call["output"], call["lines"], call["done"], call["failed"]) == ("ok\ndone", 2, True, False)


def test_a_long_output_keeps_its_start_and_its_end_and_says_what_was_cut():
    text = "\n".join(str(n) for n in range(1000))

    cut = sd.capped(text, 8, 10_000)

    assert cut["lines"] == 1000
    assert cut["text"].split("\n") == ["0", "1", "2", "3", "4", "5", "… 992 lines cut …", "998", "999"]
    assert sd.capped("", 8, 100) == {"text": "", "lines": 0}


def test_an_edit_in_full_is_its_changed_lines(tmp_path):
    records = [
        _prompt("go", 1),
        _assistant(2, _tool("Edit", "e1", file_path=f"{CWD}/a", old_string="a\nb\nc", new_string="a\nB\nc")),
    ]
    (call,) = sd.call_details(_write(tmp_path / "s1.jsonl", records), ["e1"], full=False)

    assert call["diff"] == [["@", ""], [" ", "a"], ["-", "b"], ["+", "B"], [" ", "c"]]
    assert sd.diff_lines("Write", {"content": "x\ny"}) == [["+", "x"], ["+", "y"]]


def test_a_session_that_has_not_grown_is_only_said_to_be_unchanged(tmp_path, capsys):
    path = _write(tmp_path / "s1.jsonl", [_prompt("go", 1)])
    sd.main(["session", "--transcript", str(path)])
    first = json.loads(capsys.readouterr().out)

    sd.main(["session", "--transcript", str(path), "--known", first["stamp"]])
    again = json.loads(capsys.readouterr().out)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(_prompt("more", 2)) + "\n")
    sd.main(["session", "--transcript", str(path), "--known", first["stamp"]])
    grown = json.loads(capsys.readouterr().out)

    assert again["unchanged"]
    assert "turns" not in again
    assert [t["prompt"] for t in grown["turns"]] == ["more", "go"]


def test_a_very_large_edit_is_counted_by_size_instead_of_compared_line_by_line():
    big = "line\n" * (sd.DIFF_LINES + 1)
    assert sd.line_counts(big, big + "more\n") == (sd.DIFF_LINES + 2, sd.DIFF_LINES + 1)


def test_turns_come_newest_first_and_the_limit_keeps_the_newest(tmp_path):
    records = [_prompt(f"p{n}", n) for n in range(1, 6)]
    shown = _timeline(tmp_path, records, limit=2)
    assert [t["prompt"] for t in shown["turns"]] == ["p5", "p4"]
    assert shown["prompts"] == 5


def test_an_unknown_record_or_a_broken_line_is_skipped(tmp_path):
    path = tmp_path / "s1.jsonl"
    lines = ["not json", json.dumps({"type": "something-new", "x": 1}), "[1, 2]", json.dumps(_prompt("hi", 1))]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert [t["prompt"] for t in sd.present(sd.load(path), 0)["turns"]] == ["hi"]


def test_a_rename_wins_over_the_automatic_title(tmp_path):
    records = [
        _prompt("go", 1),
        {"type": "ai-title", "aiTitle": "auto"},
        {"type": "custom-title", "customTitle": "mine"},
        {"type": "ai-title", "aiTitle": "auto again"},
    ]
    assert _timeline(tmp_path, records)["title"] == "mine"


def test_the_second_run_reads_only_what_was_appended_and_never_a_half_written_line(tmp_path):
    path = _write(tmp_path / "s1.jsonl", [_prompt("one", 1)])
    assert [t["prompt"] for t in sd.present(sd.load(path), 0)["turns"]] == ["one"]
    offset = (sd.CACHE / "s1.json").read_text(encoding="utf-8")
    assert json.loads(offset)["offset"] == path.stat().st_size
    half = json.dumps(_prompt("two", 2))
    with path.open("a", encoding="utf-8") as f:
        f.write(half[:20])
    assert len(sd.load(path)["turns"]) == 1
    with path.open("a", encoding="utf-8") as f:
        f.write(half[20:] + "\n")
    assert [t["prompt"] for t in sd.present(sd.load(path), 0)["turns"]] == ["two", "one"]


def test_a_transcript_rewritten_shorter_is_read_again_from_the_start(tmp_path):
    path = _write(tmp_path / "s1.jsonl", [_prompt("a long first prompt " * 5, 1), _prompt("second", 2)])
    sd.load(path)
    _write(path, [_prompt("new", 1)])
    assert [t["prompt"] for t in sd.present(sd.load(path), 0)["turns"]] == ["new"]


def test_a_line_separator_inside_a_json_string_does_not_split_the_record(tmp_path):
    path = tmp_path / "s1.jsonl"
    path.write_text(json.dumps(_prompt("a\u2028b", 1), ensure_ascii=False) + "\n", encoding="utf-8")
    assert len(sd.load(path)["turns"]) == 1


def test_paths_outside_the_sessions_folder_keep_their_own_form_with_forward_slashes():
    assert sd.shorten("/work/repo/src/a.py", "/work/repo") == "src/a.py"
    assert sd.shorten("C:\\other\\b.py", "/work/repo") == "C:/other/b.py"


def test_the_session_under_a_terminal_is_the_newest_running_one_that_descends_from_its_shell():
    hs = sd.herdr_sessions()
    parents = {22: 21, 21: 20, 23: 20, 30: 1}  # 20 is the terminal's shell; 30 is another pane's
    records = [
        {"pid": 22, "sessionId": "old", "updatedAt": 1},
        {"pid": 23, "sessionId": "new", "updatedAt": 2},
        {"pid": 30, "sessionId": "other", "updatedAt": 9},
    ]
    assert sd.session_for_pid(20, records, parents, hs.descends_from)["sessionId"] == "new"
    assert sd.session_for_pid(99, records, parents, hs.descends_from) is None


def _plan(
    tmp_path: Path, name: str, status: str, updated: str, *, heading: str | None = None, **extra: Any
) -> dict[str, Any]:
    path = tmp_path / name
    text = f"---\nstatus: {status}\n---\n\n# {heading}\n" if heading else "no heading here\n"
    path.write_text(text, encoding="utf-8")
    return {"path": str(path), "status": status, "updated": updated, "where": "repo", "title": "", **extra}


def test_plans_that_are_moving_come_first_then_the_newest_ideas_up_to_the_limit(tmp_path):
    rows = [
        _plan(tmp_path, "2026-01-01-old-idea.md", "idea", "2026-01-02", heading="Old idea"),
        _plan(tmp_path, "2026-02-01-new-idea.md", "idea", "2026-12-01", heading="New idea"),
        _plan(tmp_path, "2026-03-01-middle-idea.md", "idea", "2026-06-01", heading="Middle idea"),
        _plan(tmp_path, "2026-04-01-stuck.md", "blocked on the user: answers", "2026-07-01", heading="Stuck"),
        _plan(tmp_path, "2026-05-01-going.md", "in-progress", "2026-05-02", heading="Going"),
        _plan(tmp_path, "2026-05-05-next.md", "planned", "2026-05-06", heading="Next"),
        _plan(tmp_path, "2026-05-09-elsewhere.md", "idea", "2026-12-30", heading="No repo", **{"where": "unscoped"}),
    ]
    shown = sd.plan_rows(rows, limit=2)
    assert [p["title"] for p in shown["plans"]] == ["Going", "Next", "Stuck", "New idea", "Middle idea"]
    assert shown["counts"] == {"idea": 3, "blocked": 1, "in-progress": 1, "planned": 1}


def test_a_plan_shows_when_it_was_created_updated_and_what_questions_are_open(tmp_path):
    row = _plan(tmp_path, "2026-11-25-herdr-session-panel.md", "idea", "2026-12-19", heading="Panel")
    Path(row["path"]).write_text(
        "# Panel\n\n[NEEDS CLARIFICATION: one?]\n\n[PITFALL: not a question]\n\n"
        "[NEEDS CLARIFICATION: two,\nover lines?]\n",
        encoding="utf-8",
    )
    (plan,) = sd.plan_rows([row], limit=0)["plans"]
    assert (plan["created"], plan["updated"], plan["questions"], plan["file"]) == (
        "2026-11-25",
        "2026-12-19",
        2,
        "2026-11-25-herdr-session-panel.md",
    )
    assert plan["open_questions"] == ["one?", "two, over lines?"]


def test_a_question_with_brackets_inside_runs_to_its_own_closing_bracket():
    text = "[NEEDS CLARIFICATION: see [the guide](x) and `a[0]`, then decide?] after\n[NEEDS CLARIFICATION: second]"
    assert sd.open_questions(text) == ["see [the guide](x) and `a[0]`, then decide?", "second"]


def test_only_a_tag_that_opens_its_line_outside_a_code_fence_is_a_question():
    """The panel colours a plan by this count, so prose that mentions the tag must not count."""
    text = (
        "Mark each one `[NEEDS CLARIFICATION: like this]` in the body.\n"
        "```md\n[NEEDS CLARIFICATION: an example in a fence]\n```\n"
        "- [NEEDS CLARIFICATION: in a list?]\n"
        "> [NEEDS CLARIFICATION: in a quote?]\n"
        "1. [NEEDS CLARIFICATION: numbered,\nover lines?]\n"
        "- [ ] [NEEDS CLARIFICATION: in a task box?]\n"
    )
    assert sd.open_questions(text) == ["in a list?", "in a quote?", "numbered, over lines?", "in a task box?"]


def test_a_question_that_never_closes_is_ignored_and_a_plan_without_any_has_none():
    assert sd.open_questions("[NEEDS CLARIFICATION: never ends, [nested] still open") == []
    assert sd.open_questions("# Title\n\nNothing open.\n") == []
    assert sd.plan_questions("/no/such/plan.md") == []


def test_a_plan_without_a_heading_is_titled_by_its_file_name_and_the_title_plans_py_gave_wins(tmp_path):
    bare = _plan(tmp_path, "2026-11-25-no-heading-plan.md", "idea", "2026-12-19")
    named = _plan(tmp_path, "2026-11-26-other.md", "idea", "2026-12-18", heading="Ignored", title="From plans.py")
    assert [p["title"] for p in sd.plan_rows([bare, named], limit=0)["plans"]] == ["no heading plan", "From plans.py"]


def test_plans_py_missing_or_answering_in_words_is_reported_not_raised(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sd, "PLAN_CONVEYOR", tmp_path / "absent.py")
    assert sd.main(["plans", "--cwd", str(tmp_path)]) == 1
    assert "not installed" in json.loads(capsys.readouterr().out)["error"]
    script = tmp_path / "plans.py"
    script.write_text("print('verdict: needs-decision')\n", encoding="utf-8")
    monkeypatch.setattr(sd, "PLAN_CONVEYOR", script)
    assert sd.main(["plans", "--cwd", str(tmp_path)]) == 1
    assert "no plans" in json.loads(capsys.readouterr().out)["error"]


def test_plans_are_read_from_plans_py_output(tmp_path, monkeypatch, capsys):
    row = _plan(tmp_path, "2026-12-01-thing.md", "in-progress", "2026-12-02", heading="Thing")
    script = tmp_path / "plans.py"
    script.write_text(f"import json\nprint(json.dumps({[row]!r}))\n", encoding="utf-8")
    monkeypatch.setattr(sd, "PLAN_CONVEYOR", script)
    assert sd.main(["plans", "--cwd", str(tmp_path)]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert [p["title"] for p in shown["plans"]] == ["Thing"]


def _commit(repo: Path, when: str, message: str) -> None:
    """Commit everything in `repo` as if at `when`, local time."""
    env = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    identity = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), *identity, "commit", "-qm", message], check=True, env=env)


@pytest.fixture
def plans_repo(tmp_path, monkeypatch) -> Path:
    """A repo with a plans/ folder, under git settings of its own."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    (repo / "plans").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    return repo


def test_a_plan_takes_its_times_from_git_where_they_fall_on_its_own_dates(plans_repo):
    plans = plans_repo / "plans"
    same_day = _plan(plans, "2026-12-01-same-day.md", "idea", "2026-12-03", heading="Same day")
    _commit(plans_repo, "2026-12-01T09:15:00", "one")
    Path(same_day["path"]).write_text("# Same day\n\nmore\n", encoding="utf-8")
    later = _plan(plans, "2026-11-20-written-earlier.md", "idea", "2026-12-09", heading="Earlier")
    _commit(plans_repo, "2026-12-03T17:40:00", "two")
    unsaved = _plan(plans, "2026-12-05-not-committed.md", "idea", "2026-12-05", heading="New")

    shown = {p["title"]: (p["created"], p["updated"]) for p in sd.plan_rows([same_day, later, unsaved], 0)["plans"]}

    assert shown["Same day"] == ("2026-12-01 09:15", "2026-12-03 17:40")
    # Committed days after its name's date, and edited since its last commit.
    assert shown["Earlier"] == ("2026-11-20", "2026-12-09")
    assert shown["New"] == ("2026-12-05", "2026-12-05")


def test_a_renamed_plan_keeps_the_time_it_was_first_committed():
    log = "\x01300\n\nM\tnew.md\n\x01200\n\nR100\told.md\tnew.md\n\x01100\n\nA\told.md\n"
    assert sd.commit_times(log) == {"new.md": (100.0, 300.0)}


def test_the_plans_finished_last_are_listed_whether_retired_or_still_there(plans_repo, monkeypatch, capsys):
    plans = plans_repo / "plans"
    retired = _plan(plans, "2026-12-01-gone.md", "in-progress", "2026-12-01", heading="Gone")
    still = _plan(plans, "2026-12-02-done.md", "landed", "2026-12-02", heading="Done")
    _commit(plans_repo, "2026-12-02T10:00:00", "add")
    Path(retired["path"]).unlink()
    _commit(plans_repo, "2026-12-04T11:30:00", "retire")
    sha = subprocess.run(
        ["git", "-C", str(plans_repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    entry = {"root": str(plans_repo), "path": "plans/2026-12-01-gone.md", "sha": sha, "status": "in-progress"}
    moved = entry | {"path": "plans/moved.md", "live": "elsewhere"}
    script = plans_repo.parent / "plans.py"
    script.write_text(
        f"import json, sys\nprint(json.dumps({[entry, moved]!r} if 'archive' in sys.argv else {[still]!r}))\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sd, "PLAN_CONVEYOR", script)

    assert sd.main(["plans", "--cwd", str(plans_repo)]) == 0
    shown = json.loads(capsys.readouterr().out)

    assert shown["plans"] == []
    assert shown["counts"] == {}
    assert [(p["title"], p["status"], p["finished"]) for p in shown["finished"]] == [
        ("Gone", "retired", "2026-12-04 11:30"),
        ("Done", "landed", "2026-12-02 10:00"),
    ]


def test_history_lists_a_folders_sessions_newest_first_with_titles_prompts_and_what_runs(tmp_path, monkeypatch):
    monkeypatch.setattr(sd, "CLAUDE_PROJECTS", tmp_path / "projects")
    folder = sd.project_folder("C:\\Users\\me\\repo")
    assert folder.name == "C--Users-me-repo"
    folder.mkdir(parents=True)
    old = _write(folder / "old.jsonl", [_prompt("first ask", 1), {"type": "ai-title", "aiTitle": "Old work"}])
    last = {"type": "last-prompt", "lastPrompt": "the last thing"}
    _write(folder / "new.jsonl", [_prompt("later ask", 1), last])
    os.utime(old, (1, 1))
    listed = sd.history("C:\\Users\\me\\repo", 0, {"new"})
    assert [(s["id"], s["running"]) for s in listed] == [("new", True), ("old", False)]
    assert listed[1]["title"] == "Old work"
    assert (listed[0]["first"], listed[0]["last"]) == ("later ask", "the last thing")
    assert sd.history("/no/such/folder", 0, set()) == []


def _said(second: int, model: str, *blocks: dict[str, Any]) -> dict[str, Any]:
    record = _assistant(second, *blocks)
    record["message"]["model"] = model
    return record


def test_a_subagents_call_carries_what_the_subagent_did(tmp_path):
    records = [_prompt("go", 10), _assistant(11, _tool("Agent", "a1", description="Find callers"))]
    records.append(_result(12, "a1"))  # a background subagent's result comes at its launch
    agent = _subagent(
        tmp_path,
        "one",
        [
            # Copied from the session when the subagent started, with the time it had there.
            {"type": "attachment", "timestamp": _stamp(1)},
            _prompt("Find the callers", 20),
            _said(21, "claude-haiku-5-5", _tool("Grep", "g1", pattern="f(", path=f"{CWD}/src")),
            _result(22, "g1"),
            _said(26, "claude-haiku-5-5", _tool("SubagentHandback", "h1", message="Two callers.")),
        ],
    )
    meta = {"toolUseId": "a1", "agentType": "Explore", "requestShape": "background", "finished": True}
    agent.with_suffix(".meta.json").write_text(json.dumps(meta), encoding="utf-8")

    (call,) = _timeline(tmp_path, records)["turns"][0]["calls"]

    assert call["done"]
    assert (call["agent"]["type"], call["agent"]["model"], call["agent"]["seconds"]) == ("Explore", "haiku-5-5", 6.0)
    assert [(c["tool"], c["label"], c["done"]) for c in call["agent"]["calls"]] == [("Grep", "f(  in src", True)]

    report, search = sd.call_details(tmp_path / "s1.jsonl", ["a1", "g1"], full=False)
    assert (report["output"], report["report"], report["done"]) == ("Two callers.", True, True)
    assert search["tool"] == "Grep"


def test_a_background_subagent_is_running_until_its_own_transcript_says_otherwise(tmp_path):
    records = [_prompt("go", 1), _assistant(2, _tool("Agent", "a1")), _result(3, "a1")]
    agent = _subagent(tmp_path, "one", [_said(4, "m", _tool("Bash", "b1", command="ls"))])
    meta = {"toolUseId": "a1", "requestShape": "background"}
    agent.with_suffix(".meta.json").write_text(json.dumps(meta), encoding="utf-8")
    transcript = _write(tmp_path / "s1.jsonl", records)

    before = sd.load(transcript)
    (call,) = sd.present(before, 0)["turns"][0]["calls"]
    stamp = sd.stamp_of(before, "s1", 0)
    (detail,) = sd.call_details(transcript, ["a1"], full=False)

    assert (call["done"], detail["done"], detail["output"]) == (False, False, "")

    agent.with_suffix(".meta.json").write_text(json.dumps(meta | {"finished": True}), encoding="utf-8")
    after = sd.load(transcript)
    assert sd.present(after, 0)["turns"][0]["calls"][0]["done"]
    assert sd.stamp_of(after, "s1", 0) != stamp


def test_a_shell_command_comes_laid_out_and_says_what_it_runs(tmp_path):
    records = [_prompt("go", 1), _assistant(2, _tool("PowerShell", "c1", command="cd x; python run.py | head"))]
    (call,) = _timeline(tmp_path, records)["turns"][0]["calls"]
    (detail,) = sd.call_details(tmp_path / "s1.jsonl", ["c1"], full=False)

    assert call["runs"] == ["python"]
    assert [line["op"] for line in detail["script"]] == ["", "", "|"]


def test_a_turn_keeps_what_it_said_before_its_last_reply(tmp_path):
    records = [_prompt("go", 1), _assistant(2, _text("Looking.")), _assistant(3, _text("Found it."))]
    records += [_assistant(4, _text("Fixed.")), _prompt("more", 5)]
    later, first = _timeline(tmp_path, records)["turns"]

    assert first["reply"] == "Fixed."
    assert [said["text"] for said in first["earlier"]] == ["Found it.", "Looking."]
    assert later["earlier"] == []


def test_a_turns_cost_weighs_each_kind_of_token_and_the_model(tmp_path):
    usage = {"input_tokens": 1_000_000, "cache_read_input_tokens": 1_000_000, "output_tokens": 1_000_000}
    usage |= {"cache_creation_input_tokens": 2_000_000, "cache_creation": {"ephemeral_1h_input_tokens": 1_000_000}}
    record = _assistant(2, _text("done"))
    record["message"] |= {"id": "m1", "model": "claude-sonnet-5-5", "usage": usage}
    timeline = _timeline(tmp_path, [_prompt("go", 1), record])

    # $2 fresh, $2.50 written for 5 minutes, $4 for an hour, $0.10 read, $10 out.
    assert timeline["turns"][0]["usd"] == timeline["usd"] == 18.6
    assert "usd" not in timeline["turns"][0]["tokens"]


@pytest.mark.parametrize(
    ("model", "same_as"),
    [("claude-opus-5-5-20261101", "claude-opus-5-5"), ("claude-opus-9", "claude-opus-5-5"), ("", "claude-sonnet-5-5")],
    ids=["a-dated-id", "a-newer-opus", "no-model"],
)
def test_an_unlisted_model_is_priced_as_its_family(model, same_as):
    usage = {"input_tokens": 1000, "output_tokens": 1000}

    assert sd.list_price(model, usage) == sd.list_price(same_as, usage)


def test_the_status_facts_come_from_the_newest_call_and_the_saved_status_line_input(tmp_path):
    record = _assistant(2, _text("done"), effort="high")
    usage = {"input_tokens": 10, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 5}
    usage |= {"cache_creation": {"ephemeral_1h_input_tokens": 5}}
    record["message"] |= {"id": "m1", "model": "claude-sonnet-5-5-20261101", "usage": usage}
    transcript = _write(tmp_path / "s1.jsonl", [_prompt("go", 1), record])

    state = sd.load(transcript)
    plain = sd.facts(state, transcript)
    assert (plain["model"], plain["effort"], plain["context"]) == ("sonnet-5-5", "high", 1015)
    assert plain["cache_seconds"] == 3600
    assert (plain["usd_estimated"], plain["limits"], plain["context_used"]) == (True, {}, None)

    far = 4_000_000_000
    said = {
        "cost": {"total_cost_usd": 12.5, "total_duration_ms": 60_000},
        "context_window": {"used_percentage": 31, "total_input_tokens": 2000},
        "rate_limits": {
            "five_hour": {"used_percentage": 38, "resets_at": far},
            "seven_day": {"used_percentage": 1, "resets_at": 1},
        },
    }
    # Saved by another session: the limits are the account's, the cost is not.
    sd.snapshots().mkdir(parents=True)
    (sd.snapshots() / "other.json").write_text(json.dumps(said), encoding="utf-8")
    shared = sd.facts(state, transcript)
    assert shared["limits"] == {"five_hour": {"used": 38, "resets": far}}
    assert shared["usd_estimated"]

    (sd.snapshots() / "s1.json").write_text(json.dumps(said), encoding="utf-8")
    own = sd.facts(state, transcript)
    assert (own["usd"], own["usd_estimated"], own["seconds"]) == (12.5, False, 60)
    assert (own["context"], own["context_used"]) == (2000, 31)
