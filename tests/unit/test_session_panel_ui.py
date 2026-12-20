"""The session panel and the seed spirit as they behave on screen: the mods' own code run under node
with stand-ins for Herdr (tests/herdr_panel/, driven by tasks/herdr_preview.py), over made-up
transcripts. Skipped where node is absent.

Where Herdr is installed, every builder method the mods call is also checked against the running
app's type file, so a method Herdr doesn't have fails here rather than in the window.
"""

# pyright: reportAny=false, reportExplicitAny=false
# pyrefly: ignore-errors[explicit-any]
# Structural: the records are JSON shaped like Claude Code's.

import itertools
import json
import re
import shutil
from typing import Any

import pytest

from tasks import herdr_preview

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")

_OUTPUT = "\n".join(f"line {n}" for n in range(30))


def _record(kind: str, second: int, *blocks: dict[str, Any]) -> dict[str, Any]:
    return {"type": kind, "timestamp": f"2026-12-19T10:00:{second:02d}.000Z", "message": {"content": list(blocks)}}


def _tool(name: str, tool_id: str, **args: Any) -> dict[str, Any]:
    return {"type": "tool_use", "id": tool_id, "name": name, "input": args}


def _prompt(text: str, second: int) -> dict[str, Any]:
    return {"type": "user", "timestamp": f"2026-12-19T10:00:{second:02d}.000Z", "message": {"content": text}}


_SESSION = [
    _prompt("first thing", 1),
    _record("assistant", 2, _tool("Bash", "old", command="ls", description="List the folder")),
    _prompt("second thing", 3),
    _record("assistant", 4, _tool("Bash", "run", command="make test", description="Run the tests")),
    _record("user", 5, {"type": "tool_result", "tool_use_id": "run", "content": _OUTPUT}),
    _record("assistant", 6, _tool("Edit", "fix", file_path="/w/src/app.py", old_string="a", new_string="b")),
    _record("user", 7, {"type": "tool_result", "tool_use_id": "fix", "content": "ok"}),
    _record("assistant", 8, _tool("Read", "look", file_path="/w/README.md"), {"type": "text", "text": "All **done**."}),
]


# One turn with more of everything than a list shows at once.
_BUSY = [
    _prompt("busy", 1),
    _record(
        "assistant", 2, *(_tool("Bash", f"c{n}", command=f"echo {n}", description=f"Step {n:02d}") for n in range(12))
    ),
    _record("assistant", 3, *(_tool("Write", f"w{n}", file_path=f"/w/f{n:02d}.py", content="x") for n in range(10))),
    _record("assistant", 4, *(_tool("Read", f"r{n}", file_path=f"/w/r{n:02d}.md") for n in range(9))),
]


@pytest.fixture
def panel(tmp_path, request):
    """Run steps on a mod showing a made-up session, with a home folder of its own."""
    records = getattr(request, "param", _SESSION)
    home = tmp_path / "home"
    transcript = home / ".claude" / "projects" / "w" / "s1.jsonl"
    transcript.parent.mkdir(parents=True)
    _ = transcript.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    env = {"HOME": str(home), "USERPROFILE": str(home), "XDG_CACHE_HOME": str(home / ".cache")}
    runs: list[int] = []

    def run(*steps: herdr_preview.Step, **options: Any) -> herdr_preview.Screen:
        runs.append(1)
        screen = herdr_preview.render(tmp_path / f"run{len(runs)}", transcript, list(steps), env=env, **options)
        assert screen["unknown"] == [], "Herdr has no such builder method"
        assert screen["missing"] == []
        return screen

    return run


_SHOW: herdr_preview.Step = {"outline": True}


def test_the_newest_turn_is_open_as_a_tree_and_the_older_one_closed(panel):
    (shown,) = panel(_SHOW)["outlines"]

    assert "Commands 1" in shown
    assert "Run the tests" in shown
    assert "app.py" in shown
    assert "Explored 1" in shown
    assert "All **done**." in shown
    assert "first thing" in shown
    assert "README.md" in shown
    assert "List the folder" not in shown  # inside the closed turn
    assert "⋯" not in shown  # nothing to shorten in lists this short


@pytest.mark.parametrize("panel", [_BUSY], indirect=True)
def test_a_long_list_is_open_but_shortened_until_its_ellipsis_is_clicked(panel):
    screen = panel(_SHOW, {"click": "more-"}, _SHOW, {"click": "less-"}, _SHOW)
    short, long, again = screen["outlines"]

    assert [n for n in range(12) if f"Step {n:02d}" in short] == [0, 1, 2, 9, 10, 11]
    assert [n for n in range(10) if f"f{n:02d}.py" in short] == [0, 1, 2, 3, 4, 5]
    assert [n for n in range(9) if f"r{n:02d}.md" in short] == [0, 1, 2, 6, 7, 8]
    assert "⋯ 6 more" in short  # the commands
    assert "⋯ 4 more" in short  # the files
    assert "⋯ 3 more" in short  # what was explored
    assert all(f"Step {n:02d}" in long for n in range(12))
    assert "fewer" in long
    assert again == short


@pytest.mark.parametrize("panel", [_BUSY], indirect=True)
def test_a_call_opened_from_the_strip_shows_in_its_shortened_list(panel):
    """Its neighbours stay behind the ellipses: opening one call doesn't unfold the whole list."""
    ids = panel(_SHOW)["ids"]
    first_command = next(i for i in ids if i.startswith("run-"))

    (shown,) = panel({"click": first_command}, _SHOW)["outlines"]

    assert "echo 0" in shown
    assert "Step 05" not in shown


def test_a_command_opens_to_its_text_and_the_start_of_its_output_and_offers_the_rest(panel):
    screen = panel({"click": "call-row-run"}, _SHOW)

    (shown,) = screen["outlines"]
    assert "make test" in shown
    assert "line 13" in shown
    assert "line 14" not in shown
    assert "16 more lines" in shown


def test_a_copy_button_copies_the_whole_output_not_the_shown_start(panel):
    screen = panel({"click": "call-row-run"}, {"click": "copy-out-run"})

    assert screen["clipboard"] == _OUTPUT


def test_the_rest_of_an_output_opens_in_a_window_that_shows_all_of_it(panel):
    opened = panel({"click": "call-row-run"}, {"click": "rest-run"})["overlays"]
    (spec,) = opened
    assert spec["mod"] == "session-panel"

    (shown,) = panel(_SHOW, props=spec["props"])["outlines"]

    assert "$ make test" in shown
    assert "line 29" in shown


def test_a_file_opens_to_its_changed_lines(panel):
    (shown,) = panel({"click": "file-row-"}, _SHOW)["outlines"]

    assert "- a" in shown
    assert "+ b" in shown


def test_a_segment_of_the_strip_opens_its_call_in_the_tree(panel):
    """The older turn is closed; its only segment opens it and the command inside."""
    screen = panel(_SHOW)
    segment = [i for i in screen["ids"] if i.startswith("run-")][-1]

    (shown,) = panel({"click": segment}, _SHOW)["outlines"]

    assert "List the folder" in shown
    assert "Still running" in shown  # that call never got a result


def test_every_turn_opens_and_closes_at_once_by_button_or_command(panel):
    opened, closed = panel({"command": "unfold"}, _SHOW, {"click": "fold-all"}, _SHOW)["outlines"]

    assert "List the folder" in opened
    assert "Commands" not in closed
    assert "first thing" in closed


def test_the_seed_spirit_gives_every_agent_new_spirits_and_shows_the_click(panel):
    seeds = [f"seed-{i}" for i in range(8)]
    screen = panel(
        _SHOW,
        {"click": "seed-spirit"},
        _SHOW,
        {"timers": True},
        {"timers": True},
        _SHOW,
        mod="tsukimori-forest",
    )
    rest, burst, after = screen["views"]

    assert screen["shared"]["tsukimori.spirit-salt"]
    assert [rest[s]["opacity"] for s in seeds] == [[0]] * 8
    assert [burst[s]["opacity"] for s in seeds] == [[1]] * 8
    assert [burst[s]["left"] for s in seeds] != [rest[s]["left"] for s in seeds]
    assert burst["seed-head"]["opacity"] == [0]
    assert after == rest


def test_an_animal_wakes_by_steps_as_it_is_clicked_and_settles_when_left(panel):
    fox = {"click": "animal-fox"}
    wait = {"timers": True}
    stirred = [fox, _SHOW]
    wild = [fox, fox, fox, fox, _SHOW]  # one more than it takes to be beside itself
    settled = [wait, _SHOW, wait, wait, wait, wait, _SHOW]
    screen = panel(_SHOW, *stirred, *wild, *settled, mod="tsukimori-forest")
    asleep, woken, wild, calmer, after = screen["views"]

    assert "animal-owl" in asleep  # all nine are there
    # Stirred, an animal is a new element, so nothing of its last animation can stay on screen.
    assert "pose-fox-0" in asleep
    assert "pose-fox-1" in woken
    assert "pose-fox-0" not in woken
    tips = [view["animal-fox"]["tooltip"][0] for view in (asleep, woken, wild, calmer, after)]
    assert tips == [f"The fox is {word}" for word in ("asleep", "awake", "beside itself", "excited", "asleep")]
    assert after["animal-owl"] == asleep["animal-owl"]  # the others slept through it


def test_the_seed_spirit_is_shaken_by_its_command_too(panel):
    screen = panel({"command": "shake"}, mod="tsukimori-forest")

    assert screen["shared"]["tsukimori.spirit-salt"]


_AGENTS = [
    _prompt("delegate", 1),
    _record("assistant", 2, _tool("PowerShell", "sh", command="python build.py | Out-Null", description="Build")),
    _record("assistant", 3, _tool("Agent", "ag", description="Find callers", prompt="Find every caller")),
]


def _with_subagent(tmp_path) -> None:
    folder = tmp_path / "home" / ".claude" / "projects" / "w" / "s1" / "subagents"
    folder.mkdir(parents=True)
    records = [
        _prompt("Find every caller", 4),
        _record("assistant", 5, _tool("Grep", "g1", pattern="callers_of")),
        _record("assistant", 6, _tool("SubagentHandback", "h1", message="There are **two** callers.")),
    ]
    _ = (folder / "agent-one.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    meta = {"toolUseId": "ag", "agentType": "Explore"}
    _ = (folder / "agent-one.meta.json").write_text(json.dumps(meta), encoding="utf-8")


@pytest.mark.parametrize("panel", [_AGENTS], indirect=True)
def test_a_command_opens_to_its_steps_and_says_it_runs_python(panel):
    closed, opened = panel(_SHOW, {"click": "call-row-sh"}, _SHOW)["outlines"]

    assert "py" in closed.split("Build", 1)[1].split("\n", 1)[0]
    assert "Out-Null" not in closed
    steps = [line for line in opened.split("\n") if "build.py" in line or "Out-Null" in line]
    assert len(steps) == 2
    assert "|" in opened


@pytest.mark.parametrize("panel", [_AGENTS], indirect=True)
@pytest.mark.parametrize(
    "step", [{"click": "call-row-ag"}, {"command": "subagent"}], ids=["its-row", "the-palette-command"]
)
def test_a_subagent_opens_to_what_it_was_asked_what_it_did_and_its_report(panel, tmp_path, step):
    _with_subagent(tmp_path)

    (shown,) = panel(step, _SHOW)["outlines"]

    assert "Explore" in shown
    assert "Find every caller" in shown
    assert "callers_of" in shown
    assert "There are **two** callers." in shown


@pytest.mark.parametrize("panel", [_AGENTS], indirect=True)
def test_a_turns_subagents_come_before_its_commands(panel):
    (shown,) = panel(_SHOW)["outlines"]

    assert shown.index("Subagents 1") < shown.index("Commands 1")


def test_a_turns_reply_comes_before_its_details(panel):
    (shown,) = panel(_SHOW)["outlines"]

    assert shown.index("All **done**.") < shown.index("Commands 1")


_SCRIPT = "@'\n" + "\n".join(f"v{n:02d} = {n}" for n in range(20)) + "\n'@ | python -"
_LONG = [_prompt("write it", 1), _record("assistant", 2, _tool("PowerShell", "long", command=_SCRIPT))]


@pytest.mark.parametrize("panel", [_LONG], indirect=True)
def test_a_long_script_inside_a_command_opens_whole_and_folds_again(panel):
    screen = panel(
        {"click": "call-row-long"}, _SHOW, {"click": "ask-long-1-more"}, _SHOW, {"click": "ask-long-1-more"}, _SHOW
    )
    short, whole, again = screen["outlines"]

    assert "v05" in short
    assert "v06" not in short.split("python", 1)[0]
    assert "⋯ 14 more lines" in short
    assert all(f"v{n:02d}" in whole for n in range(20))
    assert "⌃ fewer" in whole
    assert again == short


_BRIEF = "\n".join(f"Point {n:02d}." for n in range(20))
_DELEGATED = [_prompt("delegate", 1), _record("assistant", 2, _tool("Agent", "ag", description="Go", prompt=_BRIEF))]


@pytest.mark.parametrize("panel", [_DELEGATED], indirect=True)
def test_a_long_request_to_a_subagent_opens_whole_and_folds_again(panel):
    screen = panel({"click": "call-row-ag"}, _SHOW, {"click": "ask-ag-more"}, _SHOW, {"click": "ask-ag-more"}, _SHOW)
    short, whole, again = screen["outlines"]

    assert "Point 07." in short
    assert "Point 08." not in short
    assert "⋯ 12 more lines" in short
    assert "Point 19." in whole
    assert again == short


_TALKED = [
    _prompt("talk", 1),
    _record("assistant", 2, {"type": "text", "text": "Looking first."}),
    _record("assistant", 3, {"type": "text", "text": "Now it is done."}),
]


@pytest.mark.parametrize("panel", [_TALKED], indirect=True)
def test_earlier_replies_are_folded_under_the_last_one(panel):
    screen = panel(_SHOW, {"click": "more-"}, _SHOW)
    folded, opened = screen["outlines"]

    assert "Now it is done." in folded
    assert "Looking first." not in folded
    assert "⋯ 1 earlier reply" in folded
    assert opened.index("Now it is done.") < opened.index("Looking first.")


def _spent(out: int) -> list[dict[str, Any]]:
    record = _record("assistant", 2, {"type": "text", "text": "done"})
    record["message"] |= {"id": "m1", "model": "claude-sonnet-5-5", "usage": {"output_tokens": out}}
    return [_prompt("spend", 1), record]


@pytest.mark.parametrize("panel", [_spent(120_000)], indirect=True)
def test_a_turn_says_what_it_cost_beside_its_time(panel):
    (shown,) = panel(_SHOW)["outlines"]

    assert "$ 1.20" in shown  # the sign is drawn apart, fainter
    assert "sonnet-5-5" in shown
    assert "cached" in shown
    assert "stored" in shown


def test_each_creature_is_a_rectangle_of_pixels():
    source = (herdr_preview._MODS / "session-panel" / "views" / "sprigs.js").read_text(encoding="utf-8")
    drawn = re.findall(r'name: "([^"]+)",\s*rows: \[(.*?)\]', source, re.DOTALL)

    assert len(drawn) == 7
    for name, rows in drawn:
        assert len({len(row) for row in re.findall(r'"([.a-z]+)"', rows)}) == 1, name
    # A dearer turn's creature is taller, by a few pixels at a step, so none towers over its neighbour.
    heights = [len(re.findall(r'"([.a-z]+)"', rows)) for _, rows in drawn]
    assert all(0 < higher - lower <= 3 for lower, higher in itertools.pairwise(heights)), heights


def test_the_header_shows_what_the_status_line_does(panel, tmp_path):
    """A pie for the context that is used and a battery for the limit that is left, in place of
    their percentages, where the font can draw them."""
    saved = tmp_path / "home" / ".cache" / "claude-status"
    saved.mkdir(parents=True)
    said = {
        "cost": {"total_cost_usd": 4.2},
        "context_window": {"used_percentage": 31, "total_input_tokens": 312_000},
        "rate_limits": {"five_hour": {"used_percentage": 38, "resets_at": 4_000_000_000}},
    }
    _ = (saved / "s1.json").write_text(json.dumps(said), encoding="utf-8")

    (shown,) = panel(_SHOW)["outlines"]

    assert "312 k 31%" in shown
    assert "sonnet" not in shown  # no model call recorded yet
    assert "62%" in shown
    assert "% left" not in shown
    assert "$ 4.20" in shown
    (nerd,) = panel(_SHOW, fonts=["CaskaydiaCove Nerd Font"])["outlines"]
    assert "312 k \U000f0aa0" in nerd  # three eighths of a pie
    assert "\U000f007f" in nerd  # a battery 60% full
    assert "31%" not in nerd


def test_a_turn_from_another_day_is_headed_by_its_date_and_time(panel):
    (shown,) = panel(_SHOW)["outlines"]

    assert re.search(r"12/19 \d\d:\d\d", shown)


@pytest.mark.parametrize(
    "panel",
    [[_prompt("find", 1), _record("assistant", 2, _tool("Grep", "g", pattern="a|b", path="/w/src"))]],
    indirect=True,
)
def test_a_search_shows_its_pattern_apart_from_where_it_looked(panel):
    (shown,) = panel(_SHOW)["outlines"]

    explored = shown[shown.index("Explored") :]
    assert "a | b in /w/src" in explored


def test_a_machine_with_the_nerd_font_gets_the_status_lines_glyphs(panel):
    plain = panel(_SHOW)["outlines"][0]
    nerd = panel(_SHOW, fonts=["CaskaydiaCove Nerd Font"])["outlines"][0]

    assert "[terminal]" in plain
    assert "\uf120" in nerd


def test_the_plans_tab_is_there_only_with_the_skill_it_reads(panel, tmp_path):
    without = panel(_SHOW)["ids"]
    scripts = tmp_path / "home" / ".agents" / "skills" / "plan-conveyor" / "scripts"
    scripts.mkdir(parents=True)
    _ = (scripts / "plans.py").write_text("", encoding="utf-8")
    installed = panel(_SHOW)["ids"]

    assert "view-plans" not in without
    assert "view-plans" in installed


_REPORT = "\n".join(f"- finding {n:02d}" for n in range(30))


@pytest.mark.parametrize(
    "panel", [[_prompt("report", 1), _record("assistant", 2, {"type": "text", "text": _REPORT})]], indirect=True
)
def test_a_long_reply_shows_its_start_until_the_rest_is_asked_for(panel):
    screen = panel(_SHOW, {"click": "clip-"}, _SHOW, {"click": "clip-"}, _SHOW)
    short, whole, again = screen["outlines"]

    assert "finding 11" in short
    assert "finding 12" not in short
    assert "\u22ef 18 more lines" in short
    assert "finding 29" in whole
    assert again == short
