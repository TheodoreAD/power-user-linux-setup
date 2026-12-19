"""The rules for Herdr's project grouping, which live in JavaScript because the sidebar mod runs
them: config/herdr-app/additions/better-sidebar/views/projects.js. Each test calls one exported
function under node. Skipped where node is absent.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import TypedDict, cast

import pytest

MODULE = Path(__file__).parents[2] / "config/herdr-app/additions/better-sidebar/views/projects.js"

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="needs node")


class Project(TypedDict):
    id: str
    name: str


class Entry(TypedDict):
    space: str
    machine: str | None
    folder: str
    project: str


class State(TypedDict):
    projects: list[Project]
    assigned: list[Entry]
    folded: list[str]


EMPTY: State = {"projects": [], "assigned": [], "folded": []}
WORK: Project = {"id": "p1", "name": "Work"}
ONE: State = {"projects": [WORK], "assigned": [], "folded": []}


def _space(space_id: str, folder: str, machine: str | None = None) -> dict[str, str | None]:
    return {"id": space_id, "folder": folder, "machine": machine}


def _entry(space_id: str, folder: str, project: str = "p1", machine: str | None = None) -> Entry:
    return {"space": space_id, "machine": machine, "folder": folder, "project": project}


@pytest.fixture
def call(tmp_path):
    """Call an exported function with JSON arguments and get its JSON result."""
    # A copy named .mjs, so node reads it as a module on every version CI may have.
    module = tmp_path / "projects.mjs"
    shutil.copy(MODULE, module)

    # Most functions return the state; `projectOf` returns a string, which only gets compared.
    def run(function: str, *args: object) -> State:
        script = f"const m = await import({json.dumps(module.as_uri())});" + (
            f"console.log(JSON.stringify(m.{function}(...{json.dumps(args)})));"
        )
        out = subprocess.run(
            ["node", "--input-type=module", "-e", script], capture_output=True, text=True, encoding="utf-8", check=True
        ).stdout
        return cast("State", json.loads(out))

    return run


@pytest.mark.parametrize("stored", [None, {}, {"projects": "nonsense"}])
def test_nothing_usable_stored_reads_as_only_the_default_project(call, stored):
    assert call("read", stored) == EMPTY


def test_reading_drops_what_points_at_a_project_that_is_gone(call):
    entries = [_entry("s1", "/a"), _entry("s2", "/b", "gone")]
    stored = {"projects": [WORK], "assigned": entries, "folded": ["gone", "p1"]}

    assert call("read", stored) == {"projects": [WORK], "assigned": [_entry("s1", "/a")], "folded": ["p1"]}


@pytest.mark.parametrize("name", ["", "   ", "work", "MAIN"])
def test_a_project_needs_a_name_no_other_has(call, name):
    assert call("add", ONE, name, "p2") == ONE


def test_adding_trims_the_name(call):
    assert call("add", EMPTY, "  Games ", "p2")["projects"] == [{"id": "p2", "name": "Games"}]


@pytest.mark.parametrize("name", ["Games", "  work  "], ids=["a new name", "its own name, recased"])
def test_renaming_keeps_the_id_and_the_spaces(call, name):
    state: State = {"projects": [WORK], "assigned": [_entry("s1", "/a")], "folded": ["p1"]}

    renamed = call("rename", state, "p1", name)

    assert renamed == {**state, "projects": [{"id": "p1", "name": name.strip()}]}


@pytest.mark.parametrize(
    ("project", "name"),
    [("p1", ""), ("p1", "main"), ("p1", "games"), ("main", "Other"), ("gone", "Other")],
    ids=["empty", "the default's name", "another's name", "the default itself", "no such project"],
)
def test_a_rename_that_cannot_be_done_changes_nothing(call, project, name):
    state: State = {**ONE, "projects": [WORK, {"id": "p2", "name": "Games"}]}

    assert call("rename", state, project, name) == state


def test_the_default_project_cannot_be_removed(call):
    assert call("remove", ONE, "main") == ONE


def test_removing_a_project_sends_its_spaces_back_to_the_default(call):
    state = {"projects": [WORK], "assigned": [_entry("s1", "/a")], "folded": ["p1"]}

    removed = call("remove", state, "p1")

    assert removed == EMPTY
    assert call("projectOf", removed, "s1") == "main"


def test_assigning_records_the_folder_and_the_default_records_nothing(call):
    assigned = call("assign", ONE, _space("s1", "/a"), "p1", ["s1"])

    assert assigned["assigned"] == [_entry("s1", "/a")]
    assert call("assign", assigned, _space("s1", "/a"), "main", ["s1"])["assigned"] == []


def test_assigning_forgets_a_closed_space_in_that_folder_but_not_an_open_one(call):
    state = {**ONE, "assigned": [_entry("closed", "/a"), _entry("open", "/a")]}

    moved = call("assign", state, _space("s2", "/a"), "main", ["open", "s2"])

    assert moved["assigned"] == [_entry("open", "/a")]


def test_a_space_recreated_after_a_reboot_keeps_its_project(call):
    """Restore gives a lost space a new id; its folder is what stays."""
    state = {**ONE, "assigned": [_entry("old", "/a")]}

    after = call("reconcile", state, [_space("new", "/a")])

    assert after["assigned"] == [_entry("new", "/a")]


def test_two_spaces_of_one_folder_each_claim_one_entry(call):
    state = {**ONE, "assigned": [_entry("old1", "/a"), _entry("old2", "/a")]}

    after = call("reconcile", state, [_space("new1", "/a"), _space("new2", "/a")])

    assert [a["space"] for a in after["assigned"]] == ["new1", "new2"]


@pytest.mark.parametrize(
    "other",
    [_space("s2", "/elsewhere"), _space("s2", "/a", "box"), _space("s2", "")],
    ids=["another folder", "another machine", "no folder"],
)
def test_an_unrelated_space_takes_no_entry(call, other):
    state = {**ONE, "assigned": [_entry("old", "/a")]}

    assert call("reconcile", state, [other]) == state


def test_a_space_that_moved_updates_the_folder_it_will_be_found_by(call):
    state = {**ONE, "assigned": [_entry("s1", "/a")]}

    assert call("reconcile", state, [_space("s1", "/b")])["assigned"] == [_entry("s1", "/b")]


def test_folding_twice_opens_again(call):
    folded = call("toggle", ONE, "p1")

    assert folded["folded"] == ["p1"]
    assert call("toggle", folded, "p1")["folded"] == []
