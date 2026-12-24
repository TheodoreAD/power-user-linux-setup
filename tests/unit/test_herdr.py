"""Unit tests for tasks/herdr.py's install_mods — what it copies, what it leaves alone, and which
edits it makes to a fresh copy only.

The commands it runs (git clone, go run, herdr-app check) are recorded rather than run:
each needs the network or a Herdr install. A clone is simulated by laying out the folders the task
reads from, so the copying itself is real and happens under tmp_path, never in the home directory.
What the tsukimori mods and the layout hold is tested in herdr-tsukimori, where they are written.
"""

import dataclasses
import json
import shutil
import subprocess
from contextlib import nullcontext
from pathlib import Path
from typing import IO, cast, override

import pytest
from invoke import Context, Result
from invoke.exceptions import Exit

from tasks import deploy, herdr

_RELEASE = {
    "layouts/estro.json": "{}\n",
    "layouts/estro-issues.svg": "<svg/>\n",
    "themes/tsukimori.json": "{}\n",
    "shared/creature.js": "export const spirit = 1;\n",
    "mods/tsukimori-sidebar/mod.json": "{}\n",
    "mods/tsukimori-sidebar/views/spaces.js": "// v1\n",
    "mods/tsukimori-clearing/mod.json": "{}\n",
    "mods/herdr-sessions/mod.json": "{}\n",
}


def _release(checkout: Path, **changed: str) -> None:
    """Lays out what a checkout of herdr-tsukimori holds, as far as the task reads it."""
    for name, text in {**_RELEASE, **changed}.items():
        file = checkout / "config" / "herdr-app" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        _ = file.write_text(text, encoding="utf-8")


class _Recorder(Context):
    """Records every command; `git clone` lays out the mod folders the task copies from."""

    def __init__(self, mods_dir: Path) -> None:
        super().__init__()
        self.commands: list[str] = []
        self.envs: list[dict[str, str]] = []
        self._mods_dir: Path = mods_dir
        self.origin: str = herdr._TSUKIMORI_REPO
        self.tagged: str = herdr._TSUKIMORI_COMMIT

    @override
    def run(self, command: str, **kwargs: object) -> Result:
        self.commands.append(command)
        env = kwargs.get("env")
        self.envs.append(env if isinstance(env, dict) else {})
        words = command.split()
        if words[0] == "git" and words[-2:-1] == [herdr._TSUKIMORI_REPO]:
            _release(Path(words[-1]))
        elif words[0] == "git" and "clone" in words:
            clone = Path(words[-1])
            source = next(s for s in herdr._SOURCES if s.repo == words[-2])
            for path in source.mods:
                (clone / path).mkdir(parents=True)
                (clone / path / "mod.json").write_text('{"title": "upstream"}\n', encoding="utf-8")
        if words[:2] == ["go", "-C"]:
            (self._mods_dir / "branch-pr").mkdir()
        answers = {"remote get-url origin": self.origin, f"rev-list -n 1 {herdr._TSUKIMORI_TAG}": self.tagged}
        stdout = next((answer + "\n" for asked, answer in answers.items() if command.endswith(asked)), "")
        return Result(command=command, stdout=stdout)


@pytest.fixture
def checked(monkeypatch) -> list[str]:
    """The mods `herdr-app check` was asked about, in order, without a Herdr to ask."""
    names: list[str] = []
    monkeypatch.setattr(herdr, "_check", lambda mod: names.append(mod.name))
    return names


@pytest.fixture
def app_home(tmp_path, monkeypatch, checked) -> Path:
    home = tmp_path / "herdr-app"
    (home / "mods").mkdir(parents=True)
    monkeypatch.setattr(herdr, "APP_HOME", home)
    monkeypatch.setattr(herdr, "MODS_DIR", home / "mods")
    monkeypatch.setattr(herdr, "TSUKIMORI", tmp_path / "share" / "herdr-tsukimori")
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "state" / "deployed.json")
    return home


def test_install_mods_refuses_before_the_app_has_created_its_folder(tmp_path, monkeypatch):
    """The mods folder appears on Herdr's first start; installing into a folder the app has not
    made yet would put mods where a later first start may not expect them."""
    monkeypatch.setattr(herdr, "MODS_DIR", tmp_path / "missing" / "mods")

    with pytest.raises(Exit, match="start Herdr once"):
        herdr.install_mods(_Recorder(tmp_path))


def test_install_mods_copies_every_mod_seeds_the_layout_and_checks_each(app_home, checked):
    context = _Recorder(app_home / "mods")

    herdr.install_mods(context)

    every = [*herdr.mod_names(), *herdr.tsukimori_mod_names()]
    assert sorted(p.name for p in (app_home / "mods").iterdir()) == sorted(every)
    assert (app_home / "layouts" / "estro.json").is_file()
    assert (app_home / "layouts" / "estro-issues.svg").is_file()
    assert checked == every


def test_a_new_release_updates_the_tsukimori_mods_but_not_an_upstream_one(app_home):
    herdr.install_mods(_Recorder(app_home / "mods"))
    upstream = app_home / "mods" / "better-files" / "mod.json"
    _ = upstream.write_text("mine\n", encoding="utf-8")

    _release(herdr.TSUKIMORI, **{"mods/tsukimori-sidebar/views/spaces.js": "// v2\n"})
    herdr.install_mods(_Recorder(app_home / "mods"))

    sidebar = app_home / "mods" / "tsukimori-sidebar" / "views"
    assert (sidebar / "spaces.js").read_text(encoding="utf-8") == "// v2\n"
    for mod in ("tsukimori-sidebar", "tsukimori-clearing"):
        copied = app_home / "mods" / mod / "views" / "creature.js"
        assert copied.read_text(encoding="utf-8") == _RELEASE["shared/creature.js"]
    assert upstream.read_text(encoding="utf-8") == "mine\n"


def test_the_release_is_cloned_once_and_taken_at_its_commit_every_time(app_home):
    first, second = _Recorder(app_home / "mods"), _Recorder(app_home / "mods")

    herdr.install_mods(first)
    herdr.install_mods(second)

    clones = [[c for c in run.commands if "clone" in c and herdr._TSUKIMORI_REPO in c] for run in (first, second)]
    assert [len(c) for c in clones] == [1, 0]
    for run in (first, second):
        assert any(f"checkout --quiet --detach {herdr._TSUKIMORI_COMMIT}" in c for c in run.commands)


@pytest.mark.parametrize(
    ("attribute", "value", "message"),
    [("tagged", "f" * 40, "nothing installed"), ("origin", "https://example.org/other", "not a clone")],
    ids=["the tag was moved", "the folder is something else"],
)
def test_a_release_that_is_not_the_reviewed_one_installs_nothing(app_home, attribute, value, message):
    context = _Recorder(app_home / "mods")
    setattr(context, attribute, value)

    with pytest.raises(Exit, match=message):
        herdr.install_mods(context)

    assert list((app_home / "mods").iterdir()) == []


def test_installed_mods_stay_claimed_when_the_checkout_is_gone(app_home):
    """`deploy.prune` deletes a recorded file nobody claims. A machine that installed the mods while
    they were still in this repo has records and no checkout until it installs again."""
    herdr.install_mods(_Recorder(app_home / "mods"))
    installed = {m.path for m in herdr.managed_files()}

    shutil.rmtree(herdr.TSUKIMORI)

    assert {m.path for m in herdr.managed_files()} == installed


def test_install_mods_clones_each_source_at_its_reviewed_commit(app_home):
    """A pin is what was security-reviewed; a branch head is code nobody has read."""
    context = _Recorder(app_home / "mods")

    herdr.install_mods(context)

    for source in herdr._SOURCES:
        assert any(c.startswith("git ") and c.endswith(f"checkout --quiet {source.commit}") for c in context.commands)


def test_install_mods_leaves_an_existing_mod_and_its_edits_alone(app_home):
    """Never replace a mod that is there: it may carry the person's own settings or changes."""
    for name in ("better-files", "better-changes", "branch-pr"):
        (app_home / "mods" / name).mkdir()
        (app_home / "mods" / name / "mine").write_text("kept\n", encoding="utf-8")
    context = _Recorder(app_home / "mods")

    herdr.install_mods(context)

    for name in ("better-files", "better-changes", "branch-pr"):
        folder = app_home / "mods" / name
        files = sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())
        # The spirits' module is a new file beside the mod's own, inert unless the copy was patched to import it.
        assert files == ["mine", *(["views/creature.js"] if name in herdr._CREATURE_MODS else [])]
        assert (folder / "mine").read_text(encoding="utf-8") == "kept\n"
    assert not any(c.startswith("go -C") for c in context.commands)


def test_install_mods_limits_only_a_fresh_copy(app_home):
    herdr.install_mods(_Recorder(app_home / "mods"))

    manifest = cast(object, json.loads((app_home / "mods" / "better-changes" / "mod.json").read_text(encoding="utf-8")))
    assert manifest == {"title": "upstream", "settings": {"limits": {"files": 100}}}


def test_install_mods_builds_branch_pr_with_the_local_go_toolchain_only(app_home):
    """GOTOOLCHAIN=local keeps `go run` from downloading a toolchain nobody installed."""
    context = _Recorder(app_home / "mods")

    herdr.install_mods(context)

    builds = [i for i, c in enumerate(context.commands) if c.startswith("go -C")]
    assert len(builds) == 1
    # The command embeds a native path, so normalise the separator before matching.
    assert context.commands[builds[0]].replace("\\", "/").endswith("branch-pr/helper run ./install")
    assert context.envs[builds[0]] == {"GOTOOLCHAIN": "local"}


class _App:
    """Stands in for `herdr-app check`: each start takes the next answer, None being none at all."""

    def __init__(self, answers: list[int | None], says: bytes = b"what it said\n") -> None:
        self.answers: list[int | None] = answers
        self.says: bytes = says
        self.started: int = 0
        self.killed: int = 0

    def __call__(self, _command: list[str], *, stdout: IO[bytes], **_kwargs: object) -> _App:
        self.started += 1
        _ = stdout.write(self.says)
        return self

    def wait(self, timeout: float) -> int:
        code = self.answers[self.started - 1]
        if code is None:
            raise subprocess.TimeoutExpired("herdr-app", timeout)
        return code

    def kill(self) -> None:
        self.killed += 1


@pytest.mark.parametrize(
    ("answers", "started", "said"),
    [([0], 1, "checked"), ([None, 0], 2, "checked"), ([None, None, None], 3, "no answer")],
    ids=["it answers", "it answers the second time", "it never does"],
)
def test_a_check_without_an_answer_is_started_again_and_never_waited_for(
    monkeypatch, capsys, tmp_path, answers, started, said
):
    app = _App(answers)
    monkeypatch.setattr(subprocess, "Popen", app)

    herdr._check(tmp_path / "some-mod")

    assert (app.started, app.killed) == (started, answers.count(None))
    assert said in capsys.readouterr().out


@pytest.mark.parametrize(("answers", "refused"), [([1, 0], False), ([1, 1, 1], True)], ids=["busy", "slow"])
def test_an_interrupted_render_is_asked_for_again_before_it_counts(monkeypatch, tmp_path, answers, refused):
    app = _App(answers, says=b"interrupted\n    at render")
    monkeypatch.setattr(subprocess, "Popen", app)

    with pytest.raises(Exit, match="interrupted") if refused else nullcontext():
        herdr._check(tmp_path / "some-mod")

    assert app.started == len(answers)


def test_a_mod_the_check_refuses_ends_the_install_with_its_words(monkeypatch, tmp_path):
    monkeypatch.setattr(subprocess, "Popen", _App([1]))

    with pytest.raises(Exit, match="what it said"):
        herdr._check(tmp_path / "some-mod")


def test_the_themes_land_where_herdr_lists_them(app_home):
    herdr.install_mods(_Recorder(app_home / "mods"))

    assert [p.name for p in (app_home / "themes").iterdir()] == ["tsukimori.json"]


def test_the_replaced_upstream_mods_are_not_installed():
    """The tsukimori toolbar and sidebar took the place of these two."""
    assert {"better-tabs", "better-sidebar"}.isdisjoint(herdr.mod_names())


class _Boot(Context):
    """Records commands and answers `loginctl`'s Linger question."""

    def __init__(self, lingers: bool) -> None:
        super().__init__()
        self.commands: list[str] = []
        self._lingers: bool = lingers

    @override
    def run(self, command: str, **kwargs: object) -> Result:
        self.commands.append(command)
        stdout = ("yes" if self._lingers else "no") + "\n" if command.startswith("loginctl") else ""
        return Result(command=command, stdout=stdout)


@pytest.fixture
def boot_unit(tmp_path, monkeypatch) -> Path:
    unit = tmp_path / "systemd" / "user" / "herdr-core-start.service"
    monkeypatch.setattr(herdr, "BOOT_UNIT", dataclasses.replace(herdr.BOOT_UNIT, path=unit))
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "state" / "deployed.json")
    monkeypatch.setattr(herdr.util, "current_platform", lambda: herdr.util.Platform.LINUX)
    monkeypatch.setattr(herdr.util, "current_user", lambda: "someone")
    return unit


def test_start_at_boot_installs_and_enables_the_unit(boot_unit):
    context = _Boot(lingers=True)

    herdr.start_at_boot(context)

    assert boot_unit.is_file()
    assert "systemctl --user daemon-reload" in context.commands
    assert context.commands[-1] == "systemctl --user enable herdr-core-start.service"
    assert not any("enable-linger" in c for c in context.commands)


@pytest.mark.usefixtures("boot_unit")
def test_start_at_boot_turns_lingering_on_when_it_is_off(monkeypatch):
    """Without lingering a user's units start at login, not at boot, which defeats the point."""
    monkeypatch.setattr(herdr.util, "ensure_sudo", lambda: True)
    context = _Boot(lingers=False)

    herdr.start_at_boot(context)

    assert any(c.endswith("loginctl enable-linger -- someone") for c in context.commands)


@pytest.mark.usefixtures("boot_unit")
def test_start_at_boot_is_linux_only(monkeypatch):
    monkeypatch.setattr(herdr.util, "current_platform", lambda: herdr.util.Platform.WINDOWS)

    with pytest.raises(Exit, match="for Linux"):
        herdr.start_at_boot(_Boot(lingers=True))


def test_the_boot_unit_asks_hc_to_start_the_core_rather_than_running_it():
    """hc starts the core as its own transient service; owning `herdr-core serve` here would leave
    this unit behind on the next `hc server restart`."""
    unit = (Path(herdr.__file__).parent.parent / herdr.BOOT_UNIT.source).read_text(encoding="utf-8")

    starts = [line for line in unit.splitlines() if line.startswith("ExecStart=")]

    assert starts == ["ExecStart=%h/.local/bin/hc server start"]
