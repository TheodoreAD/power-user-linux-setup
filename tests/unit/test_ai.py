"""Unit tests for tasks/ai.py's skill-installation logic: the pure helpers
(_parse_frontmatter_description, _skill_source, _remote_skill_label, _remote_skill_prompt), plus
the confirm/-y behavior of _install_skill/_install_declared_skills and the skills task itself —
exercised with tmp_path fixtures and monkeypatched ui.ask/c.run/util.load_config rather than any
real system call, same shape as tests/unit/test_phases.py. See tests/README.md.

The copier that used to install `source = "local"` skills was removed 2026-09-07 along with its
eleven tests: the `skills` CLI takes a local path directly, so both sources now go through
_install_skill and the only thing that differs is the argument.
"""

import json
import shutil
import subprocess
from pathlib import Path
from typing import override

import pytest
from invoke import Context, MockContext, Result

from tasks import ai, apm_skills, deploy, ui, util
from tests.platforms import EVERYWHERE


@pytest.fixture(autouse=True)
def _reset_dry_run():
    saved = util.DRY_RUN
    util.DRY_RUN = False
    yield
    util.DRY_RUN = saved


@pytest.fixture(autouse=True)
def _skills_cli_installer(monkeypatch):
    """These tests are about the `skills` CLI's half, which runs where [packages.apm] is off.
    tests/unit/test_apm_skills.py has the other half."""
    monkeypatch.setattr(apm_skills, "active", lambda: False)
    monkeypatch.setattr(apm_skills, "installed_names", lambda _where: set())


@pytest.fixture(autouse=True)
def _isolated_deploy_manifest(tmp_path, monkeypatch):
    """Nothing here writes through tasks/deploy.py any more, but the statusline and permissions
    helpers below still do — never the real manifest under ~/.local/state, and never with
    PULSE_ASSUME_YES leaking in from the environment the suite runs under."""
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "state" / "deployed.json")
    monkeypatch.setattr(util, "ASSUME_YES", False)


def _fail_if_asked(message):
    def fail_if_asked(*a, **k):
        raise AssertionError(message)

    return fail_if_asked


class _FakeContext(Context):
    """A Context that records the shell commands _install_skill would have run, never
    executing anything. A real subclass (not a duck-typed stand-in) so it satisfies the
    `c: Context` annotation the helpers declare; invoke's own MockContext would raise on any
    command it wasn't pre-loaded with, and the commands are what these tests assert on."""

    def __init__(self) -> None:
        super().__init__()
        self.commands: list[str] = []
        self.envs: list[object] = []

    @override
    def run(self, command: str, **kwargs: object) -> Result:
        self.commands.append(command)
        self.envs.append(kwargs.get("env"))
        return Result()


# ---------------------------------------------------------------------------
# _parse_frontmatter_description — pure string parsing, no filesystem
# ---------------------------------------------------------------------------


def test_parse_frontmatter_description_extracts_value():
    text = '---\nname: foo\ndescription: "Use when doing X."\n---\nbody\n'
    assert ai._parse_frontmatter_description(text) == "Use when doing X."


def test_parse_frontmatter_description_unquoted_value():
    text = "---\ndescription: no quotes here\n---\n"
    assert ai._parse_frontmatter_description(text) == "no quotes here"


def test_parse_frontmatter_description_no_frontmatter():
    assert ai._parse_frontmatter_description("# just a heading\n") is None


def test_parse_frontmatter_description_no_description_key():
    assert ai._parse_frontmatter_description("---\nname: foo\n---\n") is None


def test_parse_frontmatter_description_empty_text():
    assert ai._parse_frontmatter_description("") is None


def test_parse_frontmatter_description_stops_at_closing_marker():
    # A `description:`-looking line in the body (after the closing ---) must not match.
    text = "---\nname: foo\n---\ndescription: not frontmatter\n"
    assert ai._parse_frontmatter_description(text) is None


def test_skill_frontmatter_description_reads_real_file(tmp_path):
    skill_md = tmp_path / "SKILL.md"
    skill_md.write_text('---\ndescription: "hello"\n---\n', encoding="utf-8", newline="\n")
    assert ai._skill_frontmatter_description(skill_md) == "hello"


def test_skill_frontmatter_description_missing_file(tmp_path):
    assert ai._skill_frontmatter_description(tmp_path / "nope.md") is None


# ---------------------------------------------------------------------------
# _remote_skill_label / _remote_skill_prompt — pure string building
# ---------------------------------------------------------------------------


def test_remote_skill_label_with_names():
    assert ai._remote_skill_label(["a", "b"], "owner/repo") == "a, b from owner/repo"


def test_remote_skill_label_without_names():
    assert ai._remote_skill_label(None, "owner/repo") == "all skills from owner/repo"


def test_remote_skill_prompt_includes_description():
    assert ai._remote_skill_prompt("x from y", "does things") == "Install x from y?\ndoes things"


def test_remote_skill_prompt_no_description():
    assert ai._remote_skill_prompt("x from y", None) == "Install x from y?"


def _make_src_skill(repo_root: Path, rel_path: str, *, description: str = "desc") -> Path:
    src = repo_root / rel_path
    src.mkdir(parents=True)
    (src / "SKILL.md").write_text(
        f'---\nname: {src.name}\ndescription: "{description}"\n---\nbody\n', encoding="utf-8", newline="\n"
    )
    return src


# ---------------------------------------------------------------------------
# _skill_source — what actually gets handed to `skills add`
# ---------------------------------------------------------------------------


def test_skill_source_returns_a_remote_entrys_repo_untouched():
    assert ai._skill_source({"source": "npx", "repo": "owner/repo"}, label="t") == "owner/repo"


def test_skill_source_makes_a_local_path_absolute(tmp_path, monkeypatch):
    """The `skills` CLI decides local-versus-remote by shape: only an absolute path, `./`, `../`,
    `.` or `..` counts as local, and everything else is parsed as GitHub shorthand. A declared
    `skills/foo` handed over as-is would be fetched from the *GitHub repo* `skills/foo` — someone
    else's code, over the network, under a name that reads as local in setup.toml."""
    monkeypatch.setattr(ai, "_REPO_ROOT", tmp_path)

    resolved = ai._skill_source({"source": "local", "path": "skills/foo"}, label="t")

    assert resolved == str(tmp_path / "skills" / "foo")
    assert Path(resolved).is_absolute()


def test_skill_source_raises_when_a_local_entry_declares_no_path():
    with pytest.raises(Exception, match="path"):
        ai._skill_source({"source": "local"}, label="t")


# ---------------------------------------------------------------------------
# _install_skill — confirm/-y behavior with a fake invoke Context
# ---------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def _skills_cli_on_path(monkeypatch):
    """`skills` is a global npm package under nvm, so whether a bare call works depends on the
    machine running the tests — it does on the developer's, and doesn't in CI or a container.
    Pin it, so these tests assert on this module's behaviour rather than on the environment.
    The unpinned branches get their own tests below. Windows goes through npx, tested apart."""
    monkeypatch.setattr(ai.util, "current_platform", lambda: util.Platform.LINUX)
    monkeypatch.setattr(ai.util, "command_exists", lambda name: name == "skills")


def test_install_skill_reaches_the_cli_through_nvm_when_it_is_not_on_path(monkeypatch):
    """The ordinary first-run case: nvm has just installed `skills` globally, and nothing in this
    non-interactive process has sourced nvm.sh, so a bare call would exit 127."""
    c = _FakeContext()
    monkeypatch.setattr(ai.util, "command_exists", lambda name: False)
    monkeypatch.setattr(ai.node, "nvm_command", lambda command: f"bash -c 'nvm && {command}'")
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)

    ai._install_skill(c, {"repo": "owner/repo"}, label="test", yes=True)

    assert c.commands == [
        "bash -c 'nvm && skills add owner/repo --global --yes --agent universal --agent claude-code --skill '*''"
    ]


def test_install_skill_on_windows_installs_no_global_package_and_quotes_for_cmd(monkeypatch):
    c = _FakeContext()
    monkeypatch.setattr(ai.util, "current_platform", lambda: util.Platform.WINDOWS)
    monkeypatch.setattr(ai.util, "command_exists", lambda name: name == "npx")

    ai._install_skill(c, {"repo": "owner/repo"}, label="test", yes=True)

    assert c.commands == [
        "npx --yes skills add owner/repo --global --yes --agent universal --agent claude-code --skill *"
    ]


def test_install_skill_skips_when_the_cli_exists_nowhere(monkeypatch, capsys):
    """Not a crash: a bare `skills` call exited 127 and took a whole unattended container build
    down with it."""
    c = _FakeContext()
    monkeypatch.setattr(ai.util, "command_exists", lambda name: False)
    monkeypatch.setattr(ai.node, "nvm_command", lambda command: None)

    ai._install_skill(c, {"repo": "owner/repo"}, label="test", yes=True)

    assert c.commands == []
    # ui.warn word-wraps, so match on words that survive a line break rather than a phrase.
    printed = capsys.readouterr().out
    assert "skipped" in printed
    assert "inv node.install" in printed


def test_install_skill_asks_before_running_skills_add(monkeypatch):
    c = _FakeContext()
    entry: util.SkillEntry = {"repo": "owner/repo", "names": ["foo"], "description": "Does foo things."}
    asked = {}

    def fake_ask(question, default=True):
        asked["question"] = question
        return True

    monkeypatch.setattr(ui, "ask", fake_ask)

    ai._install_skill(c, entry, label="test", yes=False)

    assert "Does foo things." in asked["question"]
    assert c.commands == ["skills add owner/repo --global --yes --agent universal --agent claude-code --skill foo"]


def test_install_skill_pins_the_cli_telemetry_off(monkeypatch):
    """The `skills` CLI reports to add-skill.vercel.sh unless told not to, and it is on by default.

    PULSE runs it unattended, so the choice is PULSE's rather than something to inherit — the rule
    being that a feature which phones home by default is a decision, not a default. Asserted on
    both names because the CLI honours either and dropping one upstream must not silently re-enable
    it.
    """
    c = _FakeContext()
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)

    ai._install_skill(c, {"repo": "owner/repo"}, label="test", yes=True)

    assert c.envs == [{"DO_NOT_TRACK": "1", "DISABLE_TELEMETRY": "1"}]


def test_install_skill_declining_prompt_skips_command(monkeypatch, capsys):
    c = _FakeContext()
    entry: util.SkillEntry = {"repo": "owner/repo"}
    monkeypatch.setattr(ui, "ask", lambda *a, **k: False)

    ai._install_skill(c, entry, label="test", yes=False)

    assert c.commands == []
    assert "skipped (declined)" in capsys.readouterr().out


def test_install_skill_yes_skips_prompt_and_runs(monkeypatch):
    c = _FakeContext()
    entry: util.SkillEntry = {"repo": "owner/repo"}
    monkeypatch.setattr(ui, "ask", _fail_if_asked("yes=True must never prompt"))

    ai._install_skill(c, entry, label="test", yes=True)

    assert c.commands == ["skills add owner/repo --global --yes --agent universal --agent claude-code --skill '*'"]


def test_install_skill_dry_run_never_prompts_or_runs(monkeypatch):
    c = _FakeContext()
    entry: util.SkillEntry = {"repo": "owner/repo"}
    monkeypatch.setattr(ui, "ask", _fail_if_asked("dry run must never prompt"))
    util.DRY_RUN = True

    ai._install_skill(c, entry, label="test", yes=False)

    assert c.commands == []


def test_install_skill_names_universal_beside_claude_code_by_default(monkeypatch):
    """Not decoration: with claude-code alone, CLI 1.9.0 copies into ~/.claude/skills and writes
    nothing to ~/.agents/skills, which every other agent reads. Two target directories are what
    make it keep the canonical copy and link Claude Code to it."""
    c = _FakeContext()
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)

    ai._install_skill(c, {"repo": "owner/repo"}, label="test", yes=True)

    assert "--agent universal --agent claude-code" in c.commands[0]


def test_install_skill_an_entrys_own_agents_replace_the_default(monkeypatch):
    c = _FakeContext()
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)

    ai._install_skill(c, {"repo": "owner/repo", "agents": ["codex"]}, label="test", yes=True)

    assert "--agent codex --skill" in c.commands[0]
    assert "universal" not in c.commands[0]


# ---------------------------------------------------------------------------
# update_skills — the counterpart that `inv upgrade` runs
# ---------------------------------------------------------------------------


def test_update_skills_runs_a_global_update_with_telemetry_off(tmp_path, monkeypatch):
    c = _FakeContext()
    monkeypatch.setattr(ai.Path, "home", lambda: tmp_path)

    ai.update_skills(c)

    assert c.commands == ["skills update --global --yes"]
    assert c.envs == [{"DO_NOT_TRACK": "1", "DISABLE_TELEMETRY": "1"}]


def test_update_skills_restarts_crowleys_listener_where_it_is_installed(tmp_path, monkeypatch):
    c = _FakeContext()
    monkeypatch.setattr(ai.Path, "home", lambda: tmp_path)
    script = tmp_path / ".agents" / "skills" / "plan-conveyor" / "scripts" / "crowley.py"
    script.parent.mkdir(parents=True)
    script.touch()

    ai.update_skills(c)

    assert c.commands[-1].endswith("open --no-browser")
    assert "crowley.py" in c.commands[-1]


def test_update_skills_dry_run_runs_nothing(capsys):
    c = _FakeContext()
    util.DRY_RUN = True

    ai.update_skills(c)

    assert c.commands == []
    assert "would run: skills update --global --yes" in capsys.readouterr().out


def test_update_skills_skips_when_the_cli_exists_nowhere(monkeypatch, capsys):
    c = _FakeContext()
    monkeypatch.setattr(ai.util, "command_exists", lambda name: False)
    monkeypatch.setattr(ai.node, "nvm_command", lambda command: None)

    ai.update_skills(c)

    assert c.commands == []
    assert "skipped" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# --skill selection — pure filtering, no filesystem
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, None),
        ("plan-docs", {"plan-docs"}),
        ("a,b", {"a", "b"}),
        (" a , b ", {"a", "b"}),
        ("a,,b,", {"a", "b"}),
        ("", set()),
    ],
)
def test_selected_skill_names(value, expected):
    assert ai._selected_skill_names(value) == expected


def test_entry_skill_names_local_uses_directory_name():
    assert ai._entry_skill_names({"source": "local", "path": "skills/plan-docs"}) == ["plan-docs"]


def test_entry_skill_names_remote_uses_declared_names():
    assert ai._entry_skill_names({"source": "npx", "repo": "o/r", "names": ["a", "b"]}) == ["a", "b"]


def test_entry_skill_names_remote_without_names_is_unknowable():
    # No `names` means "every skill in that repo" — only the `skills` CLI can enumerate those.
    assert ai._entry_skill_names({"source": "npx", "repo": "o/r"}) is None


def test_select_entry_without_selection_passes_everything_through():
    entry: util.SkillEntry = {"source": "npx", "repo": "o/r"}
    assert ai._select_entry(entry, None) is entry


def test_select_entry_local_match_and_miss():
    entry: util.SkillEntry = {"source": "local", "path": "skills/plan-docs"}
    assert ai._select_entry(entry, {"plan-docs"}) is entry
    assert ai._select_entry(entry, {"something-else"}) is None


def test_select_entry_narrows_remote_names_to_the_requested_ones():
    entry: util.SkillEntry = {"source": "npx", "repo": "o/r", "names": ["a", "b"]}

    assert ai._select_entry(entry, {"a"}) == {"source": "npx", "repo": "o/r", "names": ["a"]}
    # the original entry is not mutated
    # pyrefly: ignore[not-required-key-access]  -- the fixture entry above sets `names`
    assert entry["names"] == ["a", "b"]


def test_select_entry_hands_undeclared_names_to_a_whole_repo_entry_with_its_agents():
    # The CLI validates the name; what this task contributes is the entry's own `agents`, which a
    # hand-typed `skills add --skill <name>` lacks.
    entry: util.SkillEntry = {"source": "npx", "repo": "o/r", "agents": ["claude-code"]}

    chosen = ai._select_entry(entry, {"x", "declared"}, frozenset({"declared"}))

    assert chosen == {"source": "npx", "repo": "o/r", "agents": ["claude-code"], "names": ["x"]}
    assert "names" not in entry


def test_select_entry_skips_a_whole_repo_entry_when_every_name_is_declared_elsewhere():
    assert ai._select_entry({"source": "npx", "repo": "o/r"}, {"a"}, frozenset({"a"})) is None


# ---------------------------------------------------------------------------
# _install_declared_skills — dispatch by source, threading `yes` through
# ---------------------------------------------------------------------------


def test_install_declared_skills_dispatches_both_sources_and_threads_yes(monkeypatch):
    """Both sources go to the same installer since 2026-09-07 — what differs is only the argument
    it hands `skills add`. The dispatch still has to reach it for each, and skip a disabled
    package."""
    calls = []
    monkeypatch.setattr(
        ai,
        "_install_skill",
        lambda c, entry, *, label, yes: calls.append(
            (entry.get("source"), entry.get("path") or entry.get("repo"), label, yes)
        ),
    )
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {
                "pkg-a": {
                    "platforms": EVERYWHERE,
                    "enabled": True,
                    "skills": [{"source": "local", "path": "skills/a"}],
                },
                "pkg-b": {"platforms": EVERYWHERE, "enabled": True, "skills": [{"source": "npx", "repo": "o/r"}]},
                "pkg-disabled": {
                    "platforms": EVERYWHERE,
                    "enabled": False,
                    "skills": [{"source": "local", "path": "skills/c"}],
                },
                "pkg-no-skills": {"platforms": EVERYWHERE, "enabled": True},
            }
        },
    )

    ai._install_declared_skills(MockContext(), Path("/base"), yes=True)

    assert calls == [("local", "skills/a", "pkg-a", True), ("npx", "o/r", "pkg-b", True)]


def _stub_two_skill_packages(monkeypatch, calls):
    monkeypatch.setattr(
        ai,
        "_install_skill",
        lambda c, entry, *, label, yes: calls.append(
            ("local", entry["path"]) if entry.get("source") == "local" else ("npx", entry.get("names"))
        ),
    )
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {
                "pkg-a": {
                    "platforms": EVERYWHERE,
                    "enabled": True,
                    "skills": [{"source": "local", "path": "skills/plan-docs"}],
                },
                "pkg-b": {
                    "platforms": EVERYWHERE,
                    "enabled": True,
                    "skills": [{"source": "local", "path": "skills/db-defaults"}],
                },
                "pkg-c": {
                    "platforms": EVERYWHERE,
                    "enabled": True,
                    "skills": [{"source": "npx", "repo": "o/r", "names": ["a", "b"]}],
                },
            }
        },
    )


def test_install_declared_skills_selection_installs_only_the_named_skill(monkeypatch):
    calls = []
    _stub_two_skill_packages(monkeypatch, calls)

    ai._install_declared_skills(MockContext(), Path("/base"), yes=True, selected={"plan-docs"})

    assert calls == [("local", "skills/plan-docs")]


def test_install_declared_skills_selection_narrows_a_remote_entrys_names(monkeypatch):
    calls = []
    _stub_two_skill_packages(monkeypatch, calls)

    ai._install_declared_skills(MockContext(), Path("/base"), yes=True, selected={"a"})

    assert calls == [("npx", ["a"])]


def test_install_declared_skills_no_selection_installs_everything(monkeypatch):
    calls = []
    _stub_two_skill_packages(monkeypatch, calls)

    ai._install_declared_skills(MockContext(), Path("/base"), yes=True)

    assert len(calls) == 3


def test_install_declared_skills_unmatched_selection_raises_and_lists_declared(monkeypatch):
    # A typo'd --skill that silently did no work would look exactly like a successful refresh.
    calls = []
    _stub_two_skill_packages(monkeypatch, calls)

    with pytest.raises(ValueError, match="matched no declared skill") as excinfo:
        ai._install_declared_skills(MockContext(), Path("/base"), yes=True, selected={"plan-doc"})

    assert "plan-docs" in str(excinfo.value)
    assert calls == []


def test_install_declared_skills_selection_reaches_a_whole_repo_entry(monkeypatch):
    calls = []
    _stub_two_skill_packages(monkeypatch, calls)
    packages = util.load_config()["packages"]
    packages["pkg-d"] = {"platforms": EVERYWHERE, "enabled": True, "skills": [{"source": "npx", "repo": "o/whole"}]}
    monkeypatch.setattr(util, "load_config", lambda: {"packages": packages})

    ai._install_declared_skills(MockContext(), Path("/base"), yes=True, selected={"plan-docs", "upstream-only"})

    assert calls == [("local", "skills/plan-docs"), ("npx", ["upstream-only"])]


def test_install_declared_skills_refuses_an_undeclared_name_with_two_whole_repo_entries(monkeypatch):
    # Each would be handed the name and the CLI exits 1 for the one lacking it — a refresh that
    # fails halfway rather than one that picks a source.
    monkeypatch.setattr(ai, "_install_skill", _fail_if_asked("should not install"))
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {
                "pkg-a": {"platforms": EVERYWHERE, "enabled": True, "skills": [{"source": "npx", "repo": "o/one"}]},
                "pkg-b": {"platforms": EVERYWHERE, "enabled": True, "skills": [{"source": "npx", "repo": "o/two"}]},
            }
        },
    )

    with pytest.raises(ValueError, match="more than one entry installs a whole repo"):
        ai._install_declared_skills(MockContext(), Path("/base"), yes=True, selected={"x"})


def test_install_declared_skills_warns_on_unknown_source(monkeypatch, capsys):
    monkeypatch.setattr(ai, "_install_skill", _fail_if_asked("should not install"))
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {"packages": {"pkg": {"platforms": EVERYWHERE, "enabled": True, "skills": [{"source": "weird"}]}}},
    )

    ai._install_declared_skills(MockContext(), Path("/base"), yes=True)

    assert "unknown source" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# skills task — thin orchestration, same shape as tests/unit/test_phases.py
# ---------------------------------------------------------------------------


def _stub_skills_task_helpers(monkeypatch, calls):
    monkeypatch.setattr(ai, "_ensure_agents_skills", lambda base, *, label: calls.append(("ensure", base, label)))
    monkeypatch.setattr(
        ai,
        "_install_declared_skills",
        lambda c, base, *, yes, selected=None: calls.append(("install", base, yes, selected)),
    )
    monkeypatch.setattr(ai, "_apply_static_claude_permissions", lambda: calls.append(("perms",)))
    monkeypatch.setattr(ai, "_apply_additional_directories", lambda: calls.append(("dirs",)))
    monkeypatch.setattr(ai, "_apply_declared_default_mode", lambda *, yes: calls.append(("mode", yes)))
    monkeypatch.setattr(ai, "_apply_declared_auto_mode", lambda *, yes: calls.append(("auto", yes)))
    monkeypatch.setattr(ai, "_apply_declared_skill_listing_budget", lambda *, yes: calls.append(("budget", yes)))
    monkeypatch.setattr(ai, "_apply_declared_account_sync", lambda *, yes: calls.append(("sync", yes)))
    monkeypatch.setattr(ai, "_apply_declared_statusline", lambda *, yes: calls.append(("statusline", yes)))
    monkeypatch.setattr(ai, "_apply_declared_hooks", lambda: calls.append(("hooks",)))
    monkeypatch.setattr(ai, "_apply_declared_plugins", lambda: calls.append(("plugins",)))
    monkeypatch.setattr(ai, "_note_copilot_permissions", lambda: calls.append(("copilot",)))


def test_skills_task_default_dir_applies_permissions_and_threads_yes(monkeypatch):
    # ai.install_skills is @task-wrapped, and invoke's Task.__call__ insists its first arg be a real
    # Context — .body is the plain underlying function, same pattern as calling any other
    # helper directly. MockContext() rather than None: the helpers declare `c: Context`, and a
    # None would be a type error even though every helper here is stubbed out.
    calls = []
    _stub_skills_task_helpers(monkeypatch, calls)

    ai.install_skills.body(MockContext(), yes=True)
    assert ("perms",) in calls
    assert ("dirs",) in calls
    assert ("mode", True) in calls
    assert ("auto", True) in calls
    assert ("budget", True) in calls
    assert ("sync", True) in calls
    assert ("statusline", True) in calls
    assert ("plugins",) in calls
    assert ("copilot",) in calls
    assert ("install", Path.home(), True, None) in calls


def test_skills_task_with_dir_skips_permissions_and_copilot(monkeypatch, tmp_path):
    calls = []
    _stub_skills_task_helpers(monkeypatch, calls)

    ai.install_skills.body(MockContext(), dir=str(tmp_path), yes=False)

    assert ("perms",) not in calls
    assert ("dirs",) not in calls
    assert ("mode",) not in calls
    assert ("statusline",) not in calls
    assert ("copilot",) not in calls
    assert ("install", tmp_path, False, None) in calls


def test_skills_task_with_skill_filters_and_skips_global_settings(monkeypatch):
    # Permissions/statusLine/Copilot are global — nothing to do with which skill was named.
    calls = []
    _stub_skills_task_helpers(monkeypatch, calls)

    ai.install_skills.body(MockContext(), yes=True, skill="plan-docs")

    assert ("perms",) not in calls
    assert ("statusline",) not in calls
    assert ("copilot",) not in calls
    assert ("install", Path.home(), True, {"plan-docs"}) in calls


# ---------------------------------------------------------------------------
# _hook_merge / _apply_declared_hooks — manifest-tracked, like the permission tiers
# ---------------------------------------------------------------------------

_HOOK = "zsh ~/.claude/direnv-hook.sh"


def _group(command: str, matcher: str | None = None) -> util.HookGroup:
    group: util.HookGroup = {"hooks": [{"type": "command", "command": command}]}
    if matcher:
        group["matcher"] = matcher
    return group


def test_hook_merge_adds_a_group_per_declared_event():
    merged = ai._hook_merge({}, {"SessionStart": [_HOOK], "CwdChanged": [_HOOK]}, {})

    assert merged == {"CwdChanged": [_group(_HOOK)], "SessionStart": [_group(_HOOK)]}


def test_hook_merge_leaves_every_hook_it_did_not_write():
    # A hand-written hook under the same event, and one under another event, both survive.
    existing = {"SessionStart": [_group("echo mine")], "PreToolUse": [_group("audit.sh", matcher="Bash")]}

    merged = ai._hook_merge(existing, {"SessionStart": [_HOOK]}, {})

    assert merged == {
        "PreToolUse": [_group("audit.sh", matcher="Bash")],
        "SessionStart": [_group("echo mine"), _group(_HOOK)],
    }


def test_hook_merge_takes_back_only_what_it_wrote_and_no_longer_declares():
    both: util.HookGroup = {"hooks": [{"type": "command", "command": _HOOK}, {"type": "command", "command": "x"}]}
    existing = {"SessionStart": [both]}

    merged = ai._hook_merge(existing, {}, {"SessionStart": [_HOOK]})

    assert merged == {"SessionStart": [_group("x")]}


def test_hook_merge_drops_an_event_left_empty():
    merged = ai._hook_merge({"CwdChanged": [_group(_HOOK)]}, {}, {"CwdChanged": [_HOOK]})

    assert merged == {}


def test_hook_merge_reports_no_change_as_none():
    existing = {"SessionStart": [_group(_HOOK)]}

    assert ai._hook_merge(existing, {"SessionStart": [_HOOK]}, {"SessionStart": [_HOOK]}) is None


def test_apply_declared_hooks_writes_settings_and_manifest(monkeypatch, tmp_path):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {
                "claude-direnv-hook": {
                    "platforms": EVERYWHERE,
                    "claude_hooks": {"SessionStart": _HOOK, "CwdChanged": _HOOK},
                }
            }
        },
    )
    monkeypatch.setattr(util, "load_overrides", dict)
    monkeypatch.setattr(util, "_excluded_tags", set)
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"allow": []}})
    written: list[util.ClaudeSettings] = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    manifest = tmp_path / "hooks-manifest.json"
    monkeypatch.setattr(ai, "_HOOKS_MANIFEST", manifest)

    ai._apply_declared_hooks()

    assert written == [
        {
            "permissions": {"allow": []},
            "hooks": {"CwdChanged": [_group(_HOOK)], "SessionStart": [_group(_HOOK)]},
        }
    ]
    assert json.loads(manifest.read_text(encoding="utf-8")) == {"CwdChanged": [_HOOK], "SessionStart": [_HOOK]}


# ---------------------------------------------------------------------------
# _plugin_commands / _apply_declared_plugins — the `claude plugin` CLI stays the writer
# ---------------------------------------------------------------------------

_MKT = ai._PLUGIN_MARKETPLACE
_LSP = f"basedpyright-lsp@{_MKT}"


def _registered(path: Path = ai._PLUGIN_MARKETPLACE_DIR) -> dict[str, dict[str, dict[str, str]]]:
    return {_MKT: {"source": {"source": "directory", "path": str(path)}}}


def test_plugin_commands_register_the_marketplace_then_install():
    cmds = ai._plugin_commands({}, {}, ["basedpyright-lsp"], [])

    assert cmds == [
        ["plugin", "marketplace", "add", str(ai._PLUGIN_MARKETPLACE_DIR)],
        ["plugin", "install", _LSP],
    ]


def test_plugin_commands_are_empty_when_in_line():
    assert ai._plugin_commands({_LSP: True}, _registered(), ["basedpyright-lsp"], ["basedpyright-lsp"]) == []


def test_plugin_commands_leave_a_plugin_the_user_disabled_alone():
    assert ai._plugin_commands({_LSP: False}, _registered(), ["basedpyright-lsp"], []) == []


def test_plugin_commands_reregister_a_moved_checkout_and_reinstall():
    cmds = ai._plugin_commands({_LSP: True}, _registered(Path("/old/clone")), ["basedpyright-lsp"], [])

    assert cmds == [
        ["plugin", "marketplace", "remove", _MKT],
        ["plugin", "marketplace", "add", str(ai._PLUGIN_MARKETPLACE_DIR)],
        ["plugin", "install", _LSP],
    ]


def test_plugin_commands_uninstall_only_what_this_installed_and_no_longer_declares():
    enabled = {_LSP: True, f"mine@{_MKT}": True}

    cmds = ai._plugin_commands(enabled, _registered(), [], ["basedpyright-lsp", "gone"])

    assert cmds == [["plugin", "uninstall", _LSP]]


def test_apply_declared_plugins_runs_the_cli_and_records_the_manifest(monkeypatch, tmp_path):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {"packages": {"basedpyright-lsp": {"platforms": EVERYWHERE, "claude_plugins": ["basedpyright-lsp"]}}},
    )
    monkeypatch.setattr(util, "load_overrides", dict)
    monkeypatch.setattr(util, "_excluded_tags", set)
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "load_claude_settings", dict)
    monkeypatch.setattr(shutil, "which", lambda _: "claude")
    ran: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda argv, check: ran.append(argv))
    manifest = tmp_path / "plugins-manifest.json"
    monkeypatch.setattr(ai, "_PLUGINS_MANIFEST", manifest)

    ai._apply_declared_plugins()

    assert ran == [
        ["claude", "plugin", "marketplace", "add", str(ai._PLUGIN_MARKETPLACE_DIR)],
        ["claude", "plugin", "install", _LSP],
    ]
    assert json.loads(manifest.read_text(encoding="utf-8")) == ["basedpyright-lsp"]


# ---------------------------------------------------------------------------
# _apply_declared_statusline — no manifest, just absent/matches/conflicts
# ---------------------------------------------------------------------------

_DECLARED_STATUSLINE = {"type": "command", "command": "bash ~/.claude/statusline-command.sh"}


def _stub_declared_statusline_package(monkeypatch, value=_DECLARED_STATUSLINE):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {"claude-statusline": {"platforms": EVERYWHERE, "enabled": True, "claude_statusline": value}}
        },
    )


@pytest.mark.parametrize(
    ("package", "field", "apply"),
    [
        ("claude-statusline", "claude_statusline", lambda: ai._apply_declared_statusline(yes=True)),
        ("claude-code", "claude_default_mode", lambda: ai._apply_declared_default_mode(yes=True)),
        ("claude-code", "claude_auto_mode", lambda: ai._apply_declared_auto_mode(yes=True)),
        (
            "claude-code",
            "claude_skill_listing_budget_fraction",
            lambda: ai._apply_declared_skill_listing_budget(yes=True),
        ),
        ("claude-code", "claude_account_sync", lambda: ai._apply_declared_account_sync(yes=True)),
        ("claude-code", "claude_env", lambda: ai._apply_declared_env(yes=True)),
    ],
    ids=["statusline", "default-mode", "auto-mode", "budget", "account-sync", "env"],
)
def test_a_single_value_setting_from_another_platforms_package_is_never_applied(monkeypatch, package, field, apply):
    # On Windows, `--yes` once replaced the machine's PowerShell statusLine with Linux's bash one.
    other = next(p.value for p in util.Platform if p is not util.current_platform())
    monkeypatch.setattr(
        util, "load_config", lambda: {"packages": {package: {"platforms": [other], field: {"type": "command"}}}}
    )
    monkeypatch.setattr(util, "load_claude_settings", _fail_if_asked("other platform's package, must not apply"))

    apply()


def test_apply_declared_statusline_writes_when_absent(monkeypatch, capsys):
    _stub_declared_statusline_package(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("no existing value, must never prompt"))

    ai._apply_declared_statusline()

    assert written == [{"statusLine": _DECLARED_STATUSLINE}]
    assert "statusLine updated" in capsys.readouterr().out


def test_apply_declared_statusline_noop_when_already_correct(monkeypatch, capsys):
    _stub_declared_statusline_package(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"statusLine": _DECLARED_STATUSLINE})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("already correct, must never write"))
    monkeypatch.setattr(ui, "ask", _fail_if_asked("already correct, must never prompt"))

    ai._apply_declared_statusline()

    assert "already up to date" in capsys.readouterr().out


def test_apply_declared_statusline_declined_overwrite_leaves_existing(monkeypatch, capsys):
    _stub_declared_statusline_package(monkeypatch)
    existing = {"type": "command", "command": "some-other-script"}
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"statusLine": existing})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("declined, must never write"))
    monkeypatch.setattr(ui, "ask", lambda *a, **k: False)

    ai._apply_declared_statusline()

    assert "left existing custom value in place" in capsys.readouterr().out


def test_apply_declared_statusline_confirmed_overwrite_writes(monkeypatch, capsys):
    _stub_declared_statusline_package(monkeypatch)
    existing = {"type": "command", "command": "some-other-script"}
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"statusLine": existing, "theme": "dark"})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)

    ai._apply_declared_statusline()

    assert written == [{"statusLine": _DECLARED_STATUSLINE, "theme": "dark"}]
    assert "statusLine updated" in capsys.readouterr().out


def test_apply_declared_statusline_dry_run_never_writes_or_prompts(monkeypatch, capsys):
    _stub_declared_statusline_package(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"statusLine": {"type": "command", "command": "x"}})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("dry run must never write"))
    monkeypatch.setattr(ui, "ask", _fail_if_asked("dry run must never prompt"))
    util.DRY_RUN = True

    ai._apply_declared_statusline()

    assert "statusLine" in capsys.readouterr().out


def test_apply_declared_statusline_noop_when_nothing_declared(monkeypatch):
    monkeypatch.setattr(util, "load_config", lambda: {"packages": {}})
    monkeypatch.setattr(util, "load_claude_settings", _fail_if_asked("nothing declared, must never read settings"))
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("nothing declared, must never write"))
    monkeypatch.setattr(ui, "ask", _fail_if_asked("nothing declared, must never prompt"))

    ai._apply_declared_statusline()


# ---------------------------------------------------------------------------
# _apply_additional_directories — manifest-tracked merge, same shape as static permissions
# ---------------------------------------------------------------------------


def _stub_declared_dirs(monkeypatch, tmp_path, dirs):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {
                "claude-code": {"platforms": EVERYWHERE, "enabled": True, "claude_additional_directories": dirs}
            }
        },
    )
    monkeypatch.setattr(ai, "_STATIC_DIRS_MANIFEST", tmp_path / "dirs-manifest.json")


def test_apply_additional_directories_writes_expanded_paths_and_manifest(monkeypatch, tmp_path, capsys):
    _stub_declared_dirs(monkeypatch, tmp_path, ["/tmp/claude-1000", "~/.claude/jobs"])
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"allow": ["Bash(ls:*)"]}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)

    ai._apply_additional_directories()

    expected = sorted(["/tmp/claude-1000", (Path.home() / ".claude" / "jobs").as_posix()])
    assert written == [{"permissions": {"allow": ["Bash(ls:*)"], "additionalDirectories": expected}}]
    assert json.loads((tmp_path / "dirs-manifest.json").read_text(encoding="utf-8")) == expected
    assert "additionalDirectories updated" in capsys.readouterr().out


def test_apply_additional_directories_keeps_hand_added_dir_and_removes_only_ours(monkeypatch, tmp_path):
    _stub_declared_dirs(monkeypatch, tmp_path, ["/tmp/claude-1000"])
    (tmp_path / "dirs-manifest.json").write_text(json.dumps(["/old/ours"]), encoding="utf-8", newline="\n")
    monkeypatch.setattr(
        util,
        "load_claude_settings",
        lambda: {"permissions": {"additionalDirectories": ["/old/ours", "/theirs"]}},
    )
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)

    ai._apply_additional_directories()

    assert written[0]["permissions"]["additionalDirectories"] == ["/theirs", "/tmp/claude-1000"]


def test_apply_additional_directories_noop_when_up_to_date(monkeypatch, tmp_path, capsys):
    _stub_declared_dirs(monkeypatch, tmp_path, ["/tmp/claude-1000"])
    existing = {"permissions": {"additionalDirectories": ["/tmp/claude-1000"]}}
    monkeypatch.setattr(util, "load_claude_settings", lambda: existing)
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("up to date, must never write"))

    ai._apply_additional_directories()

    assert "already up to date" in capsys.readouterr().out


def test_apply_additional_directories_dry_run_never_writes(monkeypatch, tmp_path, capsys):
    _stub_declared_dirs(monkeypatch, tmp_path, ["/tmp/claude-1000"])
    monkeypatch.setattr(util, "load_claude_settings", lambda: {})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("dry run must never write"))
    util.DRY_RUN = True

    ai._apply_additional_directories()

    assert "MISSING 1" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# _apply_declared_default_mode — scalar, statusline-shaped: absent/matches/conflicts
# ---------------------------------------------------------------------------


def _stub_declared_mode(monkeypatch, value="acceptEdits"):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {"packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True, "claude_default_mode": value}}},
    )


def test_apply_declared_default_mode_sets_when_absent(monkeypatch, capsys):
    _stub_declared_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"allow": []}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("no existing value, must never prompt"))

    ai._apply_declared_default_mode()

    assert written == [{"permissions": {"allow": [], "defaultMode": "acceptEdits"}}]
    assert "defaultMode set to 'acceptEdits'" in capsys.readouterr().out


def test_apply_declared_default_mode_noop_when_already_correct(monkeypatch, capsys):
    _stub_declared_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"defaultMode": "acceptEdits"}})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("already correct, must never write"))
    monkeypatch.setattr(ui, "ask", _fail_if_asked("already correct, must never prompt"))

    ai._apply_declared_default_mode()

    assert "already up to date" in capsys.readouterr().out


def test_apply_declared_default_mode_declined_overwrite_leaves_existing(monkeypatch, capsys):
    _stub_declared_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"defaultMode": "auto"}})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("declined, must never write"))
    monkeypatch.setattr(ui, "ask", lambda *a, **k: False)

    ai._apply_declared_default_mode()

    assert "left existing value in place" in capsys.readouterr().out


def test_apply_declared_default_mode_confirmed_overwrite_writes(monkeypatch):
    _stub_declared_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"defaultMode": "auto"}, "theme": "dark"})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)

    ai._apply_declared_default_mode()

    assert written == [{"permissions": {"defaultMode": "acceptEdits"}, "theme": "dark"}]


def test_apply_declared_default_mode_noop_when_nothing_declared(monkeypatch):
    monkeypatch.setattr(
        util, "load_config", lambda: {"packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True}}}
    )
    monkeypatch.setattr(util, "load_claude_settings", _fail_if_asked("nothing declared, must never read settings"))

    ai._apply_declared_default_mode()


def test_apply_declared_default_mode_yes_replaces_without_asking(monkeypatch):
    # `-y` answers the replace question the way apt's `-y` answers every prompt; without it a
    # non-interactive run declines, so an agent's Bash call could never move the mode at all.
    _stub_declared_mode(monkeypatch, value="auto")
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"defaultMode": "acceptEdits"}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("yes given, must never prompt"))

    ai._apply_declared_default_mode(yes=True)

    assert written == [{"permissions": {"defaultMode": "auto"}}]


# ---------------------------------------------------------------------------
# _apply_declared_auto_mode — the whole autoMode block as one value
# ---------------------------------------------------------------------------

_AUTO_MODE = {"environment": ["$defaults", "Source control: github.com/example"], "allow": ["$defaults", "x"]}


def _stub_declared_auto_mode(monkeypatch, value=_AUTO_MODE):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {"packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True, "claude_auto_mode": value}}},
    )


def test_apply_declared_auto_mode_sets_when_absent(monkeypatch, capsys):
    _stub_declared_auto_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("no existing block, must never prompt"))

    ai._apply_declared_auto_mode()

    assert written == [{"permissions": {}, "autoMode": _AUTO_MODE}]
    assert "autoMode set" in capsys.readouterr().out


def test_apply_declared_auto_mode_noop_when_equal(monkeypatch, capsys):
    _stub_declared_auto_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"autoMode": dict(_AUTO_MODE)})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("already equal, must never write"))

    ai._apply_declared_auto_mode()

    assert "already up to date" in capsys.readouterr().out


def test_apply_declared_auto_mode_declines_a_different_block_by_default(monkeypatch, capsys):
    # A block edited from /permissions' Auto mode tab is the user's; replacing it needs a yes.
    _stub_declared_auto_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"autoMode": {"environment": ["mine"]}})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("declined, must never write"))
    monkeypatch.setattr(ui, "ask", lambda *a, **k: False)

    ai._apply_declared_auto_mode()

    assert "left existing block in place" in capsys.readouterr().out


def test_apply_declared_auto_mode_yes_replaces_a_different_block(monkeypatch):
    _stub_declared_auto_mode(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"autoMode": {"environment": ["mine"]}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)

    ai._apply_declared_auto_mode(yes=True)

    assert written == [{"autoMode": _AUTO_MODE}]


# ---------------------------------------------------------------------------
# _apply_declared_skill_listing_budget — same scalar shape, one numeric twist
# ---------------------------------------------------------------------------


def _stub_declared_budget(monkeypatch, value=0.03):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {
                "claude-code": {"platforms": EVERYWHERE, "enabled": True, "claude_skill_listing_budget_fraction": value}
            }
        },
    )


def test_apply_declared_budget_sets_when_absent(monkeypatch, capsys):
    _stub_declared_budget(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"permissions": {"allow": []}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("no existing value, must never prompt"))

    ai._apply_declared_skill_listing_budget()

    assert written == [{"permissions": {"allow": []}, "skillListingBudgetFraction": 0.03}]
    assert "skillListingBudgetFraction set to 0.03" in capsys.readouterr().out


def test_apply_declared_budget_noop_when_already_correct(monkeypatch, capsys):
    _stub_declared_budget(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"skillListingBudgetFraction": 0.03})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("already correct, must never write"))
    monkeypatch.setattr(ui, "ask", _fail_if_asked("already correct, must never prompt"))

    ai._apply_declared_skill_listing_budget()

    assert "already up to date" in capsys.readouterr().out


def test_apply_declared_budget_declined_overwrite_leaves_existing(monkeypatch, capsys):
    _stub_declared_budget(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"skillListingBudgetFraction": 0.05})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("declined, must never write"))
    monkeypatch.setattr(ui, "ask", lambda *a, **k: False)

    ai._apply_declared_skill_listing_budget()

    assert "left existing value in place" in capsys.readouterr().out


def test_apply_declared_budget_confirmed_overwrite_keeps_other_keys(monkeypatch):
    _stub_declared_budget(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"skillListingBudgetFraction": 0.01, "theme": "dark"})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", lambda *a, **k: True)

    ai._apply_declared_skill_listing_budget()

    assert written == [{"skillListingBudgetFraction": 0.03, "theme": "dark"}]


def test_apply_declared_budget_noop_when_nothing_declared(monkeypatch):
    monkeypatch.setattr(
        util, "load_config", lambda: {"packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True}}}
    )
    monkeypatch.setattr(util, "load_claude_settings", _fail_if_asked("nothing declared, must never read settings"))

    ai._apply_declared_skill_listing_budget()


def test_apply_declared_budget_treats_a_declared_zero_as_declared(monkeypatch):
    """`if not declared` would read 0.0 as "nothing declared" and skip — the one way this scalar
    differs from the string-valued siblings either side of it. 0.0 is a real setting (list no
    skills at all), so the guard is `is None`."""
    _stub_declared_budget(monkeypatch, value=0.0)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("no existing value, must never prompt"))

    ai._apply_declared_skill_listing_budget()

    assert written == [{"skillListingBudgetFraction": 0.0}]


# ---------------------------------------------------------------------------
# _apply_declared_account_sync — the same three outcomes, once per key
# ---------------------------------------------------------------------------

_PINNED_OFF = {"syncClaudeAiSkills": False, "syncClaudeAiPlugins": False}


def _stub_declared_account_sync(monkeypatch, value=_PINNED_OFF):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {"packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True, "claude_account_sync": value}}},
    )


def test_apply_declared_account_sync_pins_both_keys_when_absent(monkeypatch, capsys):
    _stub_declared_account_sync(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"theme": "dark"})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("no existing value, must never prompt"))

    ai._apply_declared_account_sync()

    assert written == [{"theme": "dark", "syncClaudeAiSkills": False, "syncClaudeAiPlugins": False}]
    out = capsys.readouterr().out
    assert "syncClaudeAiSkills set to False" in out
    assert "syncClaudeAiPlugins set to False" in out


def test_apply_declared_account_sync_noop_when_already_pinned(monkeypatch, capsys):
    _stub_declared_account_sync(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: dict(_PINNED_OFF))
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("already pinned, must never write"))
    monkeypatch.setattr(ui, "ask", _fail_if_asked("already pinned, must never prompt"))

    ai._apply_declared_account_sync()

    assert capsys.readouterr().out.count("already up to date") == 2


def test_apply_declared_account_sync_asks_per_key_and_keeps_a_declined_one(monkeypatch, capsys):
    """A user who turned the skill sync on by hand is asked about that key alone; declining it leaves
    it on, and the other key is still pinned."""
    _stub_declared_account_sync(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"syncClaudeAiSkills": True})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    asked = []
    monkeypatch.setattr(ui, "ask", lambda question, *a, **k: asked.append(question) or False)

    ai._apply_declared_account_sync()

    assert len(asked) == 1
    assert "syncClaudeAiSkills=True" in asked[0]
    assert written == [{"syncClaudeAiSkills": True, "syncClaudeAiPlugins": False}]
    assert "syncClaudeAiSkills: left existing value in place" in capsys.readouterr().out


def test_apply_declared_account_sync_noop_when_nothing_declared(monkeypatch):
    monkeypatch.setattr(
        util, "load_config", lambda: {"packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True}}}
    )
    monkeypatch.setattr(util, "load_claude_settings", _fail_if_asked("nothing declared, must never read settings"))

    ai._apply_declared_account_sync()


# ---------------------------------------------------------------------------
# _apply_declared_env — the same three outcomes, once per variable inside `env`
# ---------------------------------------------------------------------------

_SUBAGENT_DEFAULTS = {"CLAUDE_CODE_SUBAGENT_MODEL": "sonnet", "CLAUDE_CODE_SUBAGENT_EFFORT": "medium"}


def _stub_declared_env(monkeypatch):
    monkeypatch.setattr(
        util,
        "load_config",
        lambda: {
            "packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True, "claude_env": _SUBAGENT_DEFAULTS}}
        },
    )


def test_apply_declared_env_adds_to_the_variables_already_there(monkeypatch):
    _stub_declared_env(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"theme": "dark", "env": {"HAND_ADDED": "1"}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    monkeypatch.setattr(ui, "ask", _fail_if_asked("no existing value, must never prompt"))

    ai._apply_declared_env()

    assert written == [{"theme": "dark", "env": {"HAND_ADDED": "1", **_SUBAGENT_DEFAULTS}}]


def test_apply_declared_env_noop_when_already_set(monkeypatch, capsys):
    _stub_declared_env(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"env": dict(_SUBAGENT_DEFAULTS)})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("already set, must never write"))
    monkeypatch.setattr(ui, "ask", _fail_if_asked("already set, must never prompt"))

    ai._apply_declared_env()

    assert capsys.readouterr().out.count("already up to date") == 2


def test_apply_declared_env_asks_per_variable_and_keeps_a_declined_one(monkeypatch, capsys):
    _stub_declared_env(monkeypatch)
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "opus"}})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)
    asked = []
    monkeypatch.setattr(ui, "ask", lambda question, *a, **k: asked.append(question) or False)

    ai._apply_declared_env()

    assert len(asked) == 1
    assert "env.CLAUDE_CODE_SUBAGENT_MODEL='opus'" in asked[0]
    assert written == [{"env": {"CLAUDE_CODE_SUBAGENT_MODEL": "opus", "CLAUDE_CODE_SUBAGENT_EFFORT": "medium"}}]
    assert "env.CLAUDE_CODE_SUBAGENT_MODEL: left existing value in place" in capsys.readouterr().out


# --- static Claude permissions (allow / deny / ask) --------------------------------------------
#
# deny and ask matter more than allow here: in `auto` mode a classifier decides, so an allow rule
# is largely moot, while deny and ask still apply. These cover the merge itself — which is what
# guarantees a rule PULSE never wrote is not removed — and that all three tiers reach settings.json
# in one write.


def _stub_permission_packages(monkeypatch, **fields: list[str]) -> None:
    monkeypatch.setattr(
        util, "load_config", lambda: {"packages": {"claude-code": {"platforms": EVERYWHERE, "enabled": True, **fields}}}
    )


def test_static_perm_merge_leaves_a_rule_this_mechanism_never_wrote(tmp_path):
    manifest = tmp_path / "applied.json"
    manifest.write_text(json.dumps(["Bash(ours:*)"]), encoding="utf-8", newline="\n")

    merged = ai._static_perm_merge(["Bash(ours:*)", "Read(./hand-added)"], ["Bash(new:*)"], manifest)

    # The hand-added rule survives; only the rule the manifest claims is dropped.
    assert merged == ["Read(./hand-added)", "Bash(new:*)"]


def test_static_perm_merge_returns_none_when_nothing_changes(tmp_path):
    manifest = tmp_path / "applied.json"
    manifest.write_text(json.dumps(["Bash(ours:*)"]), encoding="utf-8", newline="\n")

    assert ai._static_perm_merge(["Bash(ours:*)"], ["Bash(ours:*)"], manifest) is None


def test_static_perm_merge_with_no_manifest_removes_nothing(tmp_path):
    # First run on a machine: nothing is ours yet, so every existing rule is kept.
    merged = ai._static_perm_merge(["Read(./theirs)"], ["WebSearch"], tmp_path / "absent.json")

    assert merged == ["Read(./theirs)", "WebSearch"]


def test_apply_static_permissions_writes_all_three_tiers_once(monkeypatch, tmp_path, capsys):
    _stub_permission_packages(
        monkeypatch,
        claude_permissions_allow=["WebSearch"],
        claude_permissions_deny=["Read(./.env)"],
        claude_permissions_ask=["Bash(dangerouslyDisableSandbox:true)"],
    )
    monkeypatch.setattr(
        ai,
        "_STATIC_PERM_TIERS",
        tuple((key, field, tmp_path / f"{key}.json") for key, field, _ in ai._STATIC_PERM_TIERS),
    )
    monkeypatch.setattr(util, "load_claude_settings", lambda: {"theme": "dark"})
    written = []
    monkeypatch.setattr(util, "write_claude_settings", written.append)

    ai._apply_static_claude_permissions()

    assert len(written) == 1, "three tiers must produce one settings write, not three"
    assert written[0] == {
        "theme": "dark",
        "permissions": {
            "allow": ["WebSearch"],
            "deny": ["Read(./.env)"],
            "ask": ["Bash(dangerouslyDisableSandbox:true)"],
        },
    }
    assert "static permissions updated" in capsys.readouterr().out


def test_apply_static_permissions_dry_run_reports_each_tier_and_never_writes(monkeypatch, tmp_path, capsys):
    _stub_permission_packages(monkeypatch, claude_permissions_deny=["Read(./.env)"])
    monkeypatch.setattr(
        ai,
        "_STATIC_PERM_TIERS",
        tuple((key, field, tmp_path / f"{key}.json") for key, field, _ in ai._STATIC_PERM_TIERS),
    )
    monkeypatch.setattr(util, "load_claude_settings", lambda: {})
    monkeypatch.setattr(util, "write_claude_settings", _fail_if_asked("dry run must never write"))
    monkeypatch.setattr(util, "DRY_RUN", True)

    ai._apply_static_claude_permissions()

    out = capsys.readouterr().out
    assert "(deny): MISSING 1" in out
    assert "(allow): ok" in out


# --- ai.check-rule-prerequisites -------------------------------------------------------------
#
# A `[needs direnv]` label on a ~/.agents/AGENTS.md rule is a claim that direnv is there. These cover the
# decision itself (_stale_prerequisites is pure) plus the label parsing that feeds it.


def test_stale_prerequisites_is_quiet_when_every_dependency_is_enabled():
    rules = [("bash.md", "Invoking a venv tool", "needs direnv")]
    assert ai._stale_prerequisites(rules, {"direnv"}, {"direnv"}) == []


def test_stale_prerequisites_reports_a_package_that_is_declared_but_disabled():
    """The case the check exists for: someone switches direnv off and the rule keeps asserting it."""
    rules = [("bash.md", "Invoking a venv tool", "needs direnv")]
    (line,) = ai._stale_prerequisites(rules, {"direnv"}, set())
    assert "direnv" in line
    assert "disabled or tag-excluded" in line


def test_stale_prerequisites_reports_a_package_setup_toml_never_declared():
    rules = [("bash.md", "Some rule", "needs nonesuch")]
    (line,) = ai._stale_prerequisites(rules, set(), set())
    assert "does not declare" in line


def test_stale_prerequisites_ignores_labels_that_name_no_package():
    """`[Claude Code]` is a harness label, and `needs setup.toml` names a file — neither is a
    package, and reporting them would make the check cry wolf on every single run."""
    rules = [
        ("bash.md", "Viewing files", "Claude Code"),
        ("research.md", "Installing a tool", "needs setup.toml"),
        ("git.md", "Ssh", "needs PULSE's zprofile"),
    ]
    assert ai._stale_prerequisites(rules, set(), set()) == []


def test_labelled_rules_reads_headings_and_skips_the_readme(tmp_path, monkeypatch):
    frag = tmp_path / "agents-md"
    frag.mkdir()
    (frag / "bash.md").write_text(
        "## Bash & tool use\n\n### Plain rule\n\nBody.\n\n### Labelled rule  [needs direnv]\n\nBody.\n",
        encoding="utf-8",
        newline="\n",
    )
    (frag / "README.md").write_text("### Not a rule  [needs direnv]\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(ai, "_AGENTS_MD_FRAGMENTS", frag)

    assert ai._labelled_rules() == [("bash.md", "Labelled rule", "needs direnv")]


# ---------------------------------------------------------------------------
# Which installer runs, and what --skill means to APM
# ---------------------------------------------------------------------------


def test_skill_under_apm_updates_the_whole_source_and_never_narrows_the_manifest(monkeypatch):
    calls: list[tuple[str, object]] = []
    monkeypatch.setattr(apm_skills, "active", lambda: True)
    monkeypatch.setattr(ai, "_declared_skills", lambda: [("agent-skills", {"source": "npx", "repo": "o/all"})])
    monkeypatch.setattr(apm_skills, "sync", lambda _c, wanted, **_k: calls.append(("sync", wanted)))
    monkeypatch.setattr(apm_skills, "update", lambda _c, packages, **_k: calls.append(("update", packages)))
    monkeypatch.setattr(apm_skills, "installed_names", lambda _where: {"one"})

    ai._sync_skills(MockContext(), Path("/base"), yes=True, selected={"one"})

    assert calls == [("sync", [apm_skills.Source("o/all", local=False, names=None)]), ("update", ["o/all"])]


def test_leaving_apm_removes_its_skills_before_the_cli_installs(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(apm_skills, "installed_names", lambda _where: {"one"})
    monkeypatch.setattr(ai, "_skills_command", lambda command: command)
    monkeypatch.setattr(apm_skills, "remove_all", lambda _c, **_k: calls.append("remove"))
    monkeypatch.setattr(ai, "_install_declared_skills", lambda *_a, **_k: calls.append("install"))

    ai._sync_skills(MockContext(), Path("/base"), yes=True)

    assert calls == ["remove", "install"]


def test_leaving_apm_waits_for_the_cli_to_exist(monkeypatch):
    monkeypatch.setattr(apm_skills, "installed_names", lambda _where: {"one"})
    monkeypatch.setattr(ai, "_skills_command", lambda _command: None)
    monkeypatch.setattr(apm_skills, "remove_all", _fail_if_asked("nothing could install them again"))

    ai._sync_skills(MockContext(), Path("/base"), yes=True)
