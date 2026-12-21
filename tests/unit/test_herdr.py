"""Unit tests for tasks/herdr.py's install_mods — what it copies, what it leaves alone, and which
edits it makes to a fresh copy only.

The commands it runs (git clone, go run, git apply, herdr-app check) are recorded rather than run:
each needs the network or a Herdr install. A clone is simulated by laying out the folders the task
reads from, so the copying itself is real and happens under tmp_path, never in the home directory.
"""

import json
from pathlib import Path
from typing import cast, override

import pytest
from invoke import Config, Context, Result
from invoke.exceptions import Exit

from tasks import deploy, herdr


class _Recorder(Context):
    """Records every command; `git clone` lays out the mod folders the task copies from."""

    def __init__(self, mods_dir: Path, *, patched: bool = False, patch_fits: bool = True) -> None:
        super().__init__()
        self._patched: bool = patched
        self._patch_fits: bool = patch_fits
        self.commands: list[str] = []
        self.envs: list[dict[str, str]] = []
        self._mods_dir: Path = mods_dir

    @override
    def run(self, command: str, **kwargs: object) -> Result:
        self.commands.append(command)
        env = kwargs.get("env")
        self.envs.append(env if isinstance(env, dict) else {})
        words = command.split()
        if words[0] == "git" and "clone" in words:
            clone = Path(words[-1])
            source = next(s for s in herdr._SOURCES if s.repo == words[-2])
            for path in source.mods:
                (clone / path).mkdir(parents=True)
                (clone / path / "mod.json").write_text('{"title": "upstream"}\n', encoding="utf-8")
        if words[:2] == ["go", "-C"]:
            (self._mods_dir / "branch-pr").mkdir()
        exited = 0
        if "--check" in words:
            fits = self._patched if "--reverse" in words else self._patch_fits
            exited = 0 if fits else 1
        return Result(command=command, exited=exited)

    def applied(self, patch: str) -> list[int]:
        """Where `patch` was applied, as opposed to only checked."""
        name = Path(patch).name
        return [i for i, c in enumerate(self.commands) if c.endswith(name) and " apply " in c and "--check" not in c]


@pytest.fixture
def app_home(tmp_path, monkeypatch) -> Path:
    home = tmp_path / "herdr-app"
    (home / "mods").mkdir(parents=True)
    monkeypatch.setattr(herdr, "APP_HOME", home)
    monkeypatch.setattr(herdr, "MODS_DIR", home / "mods")
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "state" / "deployed.json")
    return home


def test_install_mods_refuses_before_the_app_has_created_its_folder(tmp_path, monkeypatch):
    """The mods folder appears on Herdr's first start; installing into a folder the app has not
    made yet would put mods where a later first start may not expect them."""
    monkeypatch.setattr(herdr, "MODS_DIR", tmp_path / "missing" / "mods")

    with pytest.raises(Exit, match="start Herdr once"):
        herdr.install_mods(_Recorder(tmp_path))


def test_install_mods_copies_every_mod_and_seeds_the_layout(app_home):
    context = _Recorder(app_home / "mods")

    herdr.install_mods(context)

    every = [*herdr.mod_names(), *herdr.own_mod_names()]
    assert sorted(p.name for p in (app_home / "mods").iterdir()) == sorted(every)
    assert (app_home / "layouts" / "estro.json").is_file()
    assert (app_home / "layouts" / "estro-issues.svg").is_file()
    assert [c for c in context.commands if c.startswith("herdr-app check")] == [
        f"herdr-app check {app_home / 'mods' / name}" for name in every
    ]


def test_install_mods_updates_this_repos_own_mod_but_not_an_upstream_one(app_home, monkeypatch, tmp_path):
    """An own mod's source is this repo, so a re-run after it changed brings the new version; an
    upstream mod already there is left alone, as above."""
    own = tmp_path / "own"
    (own / "herdr-sessions").mkdir(parents=True)
    (own / "herdr-sessions" / "mod.json").write_text('{"v": 1}\n', encoding="utf-8")
    monkeypatch.setattr(herdr, "_OWN_MODS_DIR", own)
    monkeypatch.setattr(herdr, "_CREATURE_MODS", ())  # its source is not in the stand-in repo
    monkeypatch.setattr(herdr, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(deploy, "_REPO_ROOT", tmp_path)
    (tmp_path / "config" / "herdr-app" / "layouts").mkdir(parents=True)
    for name in ("estro.json", "estro-issues.svg"):
        (tmp_path / "config" / "herdr-app" / "layouts" / name).write_text("{}\n", encoding="utf-8")
    herdr.install_mods(_Recorder(app_home / "mods"))

    (own / "herdr-sessions" / "mod.json").write_text('{"v": 2}\n', encoding="utf-8")
    herdr.install_mods(_Recorder(app_home / "mods"))

    assert (app_home / "mods" / "herdr-sessions" / "mod.json").read_text(encoding="utf-8") == '{"v": 2}\n'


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
        # The spirits' module is a new file beside the mod's own, inert unless a patch imports it.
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


@pytest.mark.parametrize(
    ("patched", "fits", "applied"),
    [(False, True, 1), (True, True, 0), (False, False, 0)],
    ids=["not there yet", "already there", "the folder differs"],
)
def test_install_mods_adds_the_later_patches_once_and_only_where_they_fit(app_home, capsys, patched, fits, applied):
    """Unlike the other edits they also reach a mod installed before the patch existed."""
    for mod in {mod for mod, _patch in herdr._ADDED_PATCHES}:
        (app_home / "mods" / mod).mkdir()
    context = _Recorder(app_home / "mods", patched=patched, patch_fits=fits)

    herdr.install_mods(context)

    patches = [patch for _mod, patch in herdr._ADDED_PATCHES]
    assert [len(context.applied(patch)) for patch in patches] == [applied] * len(patches)
    assert ("delete" in capsys.readouterr().out) is (not fits and not patched)


@pytest.mark.parametrize("autocrlf", ["false", "true"])
def test_a_patch_applies_to_a_crlf_mod_whatever_git_is_set_to(app_home, tmp_path, monkeypatch, autocrlf):
    """Git for Windows converts checkouts to CRLF while this repo's patches are LF. The attributes
    file decides, so the machine's own git settings don't."""
    config = tmp_path / "gitconfig"
    _ = config.write_text(f"[core]\n\tautocrlf = {autocrlf}\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    mod = app_home / "mods" / "some-mod"
    mod.mkdir()
    _ = (mod / "f.js").write_bytes(b"a\r\nb\r\nc\r\n")
    patch = tmp_path / "add-x.patch"
    _ = patch.write_bytes(b"--- a/f.js\n+++ b/f.js\n@@ -1,3 +1,4 @@\n a\n b\n+x\n c\n")
    context = Context(Config(overrides={"run": {"in_stream": False, "hide": True}}))

    herdr._add_patch(context, "some-mod", str(patch))
    herdr._add_patch(context, "some-mod", str(patch))  # the second run finds it there

    assert (mod / "f.js").read_bytes() == b"a\nb\nx\nc\n"


def test_install_mods_puts_this_repos_themes_where_herdr_lists_them(app_home):
    herdr.install_mods(_Recorder(app_home / "mods"))

    assert sorted(p.name for p in (app_home / "themes").iterdir()) == ["tsukimori-mist.json", "tsukimori.json"]


def _contrast(a: str, b: str) -> float:
    """WCAG 2 contrast ratio of two `#rrggbb` colours."""

    def luminance(colour: str) -> float:
        channels = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        r, g, b = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


_THEME_FILES = sorted((herdr._REPO_ROOT / herdr._THEMES).glob("*.json"))


@pytest.mark.parametrize("path", _THEME_FILES, ids=[p.stem for p in _THEME_FILES])
def test_theme_text_is_readable_on_its_background(path):
    """`minimum_contrast` is 1, so Herdr rescues no colour a theme gets wrong. 0 and 7 (15 on a
    light theme) are the backdrop colours of each appearance and are not text."""
    theme = cast(dict[str, object], json.loads(path.read_text(encoding="utf-8")))
    ansi = cast(list[str], theme["ansi"])
    colours = cast(dict[str, str], theme["colors"])
    background = cast(str, theme["background"])

    assert len(ansi) == 16
    assert _contrast(cast(str, theme["foreground"]), background) >= 7
    for index in (*range(1, 7), *range(8, 15)):
        assert _contrast(ansi[index], background) >= 3, f"ansi{index}"
    for name in ("muted", "dim"):
        assert _contrast(colours[name], colours["chrome"]) >= 3, name


def test_the_patch_and_layout_sources_are_in_the_repo():
    for _mod, patch in herdr._ADDED_PATCHES:
        assert (herdr._REPO_ROOT / patch).is_file()
    for managed in herdr.managed_files():
        assert managed.src.is_file()


def test_the_toolbar_is_deployed_whole_and_better_tabs_is_not_installed():
    """The layout's bar is this repo's own mod, which every run deploys with its icons; the upstream
    one it replaced is neither installed nor patched."""
    files = herdr.managed_files()
    deployed = {m.path.relative_to(herdr.MODS_DIR).as_posix() for m in files if herdr.MODS_DIR in m.path.parents}

    assert {"tsukimori-toolbar/mod.json", "tsukimori-toolbar/main.js", "tsukimori-toolbar/icons/plus.svg"} <= deployed
    assert "tsukimori-toolbar" in herdr.own_mod_names()
    assert "better-tabs" not in herdr.mod_names()
    assert all(mod != "better-tabs" for mod, _patch in herdr._ADDED_PATCHES)
    layout = (herdr._REPO_ROOT / "config" / "herdr-app" / "layouts" / "estro.json").read_text(encoding="utf-8")
    assert '"mod": "tsukimori-toolbar"' in layout
    assert "better-tabs" not in layout


def test_the_sidebar_is_deployed_whole_with_the_spirit_and_better_sidebar_is_not_installed():
    """The layout's lists, footer and panel toggle are this repo's own mod, which every run deploys with
    its icons and the shared spirit beside its views; the upstream one it replaced, and the patches and
    added files that went with it, are gone."""
    files = herdr.managed_files()
    deployed = {m.path.relative_to(herdr.MODS_DIR).as_posix() for m in files if herdr.MODS_DIR in m.path.parents}

    assert {
        "tsukimori-sidebar/mod.json",
        "tsukimori-sidebar/main.js",
        "tsukimori-sidebar/icons/pull-request.svg",
        "tsukimori-sidebar/views/creature.js",
    } <= deployed
    assert "tsukimori-sidebar" in herdr.own_mod_names()
    assert "better-sidebar" not in herdr.mod_names()
    assert all(mod != "better-sidebar" for mod, _patch in herdr._ADDED_PATCHES)
    assert not (herdr._REPO_ROOT / "config" / "herdr-app" / "additions").exists()
    layout = (herdr._REPO_ROOT / "config" / "herdr-app" / "layouts" / "estro.json").read_text(encoding="utf-8")
    assert layout.count('"mod": "tsukimori-sidebar"') == 3
    assert "better-sidebar" not in layout
