"""The copies of `config/herdr-app/shared/` that each Herdr mod holds (tasks/herdr_shared.py).

A mod cannot import outside its own folder, so a module two mods need is copied into each, and these
tests are the gate on the copies: the first fails, naming the file and the command that fixes it, the
moment a source is edited without the sync (or a copy is edited instead of the source). The rest run
the same check over a small tree of its own, one fault at a time.
"""

from pathlib import Path

import pytest
from invoke import Context
from invoke.exceptions import Exit

from tasks import herdr, herdr_shared, util


def test_every_copy_in_the_repo_matches_its_source():
    found = herdr_shared.problems()

    assert not found, "\n".join(found)


@pytest.fixture
def app(tmp_path: Path) -> Path:
    """Two mods, one shared module that both hold, and one that is deployed another way."""
    (tmp_path / "shared").mkdir()
    for mod in ("one", "two"):
        (tmp_path / "mods" / mod).mkdir(parents=True)
        _ = (tmp_path / "mods" / mod / "mod.json").write_text("{}\n", encoding="utf-8")
    _ = (tmp_path / "shared" / "manifest.toml").write_text(
        '[modules."a.js"]\nmods = ["one", "two"]\n\n[deployed-elsewhere]\nfiles = ["b.js"]\n', encoding="utf-8"
    )
    _ = (tmp_path / "shared" / "a.js").write_text("export const a = 1;\n", encoding="utf-8")
    _ = (tmp_path / "shared" / "b.js").write_text("export const b = 2;\n", encoding="utf-8")
    return tmp_path


def test_sync_writes_each_copy_with_a_header_naming_its_source_and_the_command(app: Path):
    written = herdr_shared.sync(app)

    assert sorted(path.relative_to(app).as_posix() for path in written) == [
        "mods/one/shared/a.js",
        "mods/two/shared/a.js",
    ]
    copy = (app / "mods" / "one" / "shared" / "a.js").read_text(encoding="utf-8")
    assert copy.startswith("// Copy of shared/a.js: edit the source, then run `inv herdr.sync-shared`\n")
    assert copy.endswith("export const a = 1;\n")
    assert herdr_shared.problems(app) == []
    assert herdr_shared.sync(app) == []  # a second run has nothing to do


def test_a_missing_copy_is_reported_with_its_file_and_the_command(app: Path):
    found = herdr_shared.problems(app)

    assert found == [
        "mods/one/shared/a.js is missing: run `inv herdr.sync-shared`",
        "mods/two/shared/a.js is missing: run `inv herdr.sync-shared`",
    ]


def test_an_edited_source_leaves_every_copy_differing_until_the_sync(app: Path):
    _ = herdr_shared.sync(app)
    _ = (app / "shared" / "a.js").write_text("export const a = 2;\n", encoding="utf-8")

    found = herdr_shared.problems(app)

    assert found == [
        "mods/one/shared/a.js differs from shared/a.js: edit the source, then run `inv herdr.sync-shared`",
        "mods/two/shared/a.js differs from shared/a.js: edit the source, then run `inv herdr.sync-shared`",
    ]
    _ = herdr_shared.sync(app)
    assert herdr_shared.problems(app) == []


def test_an_edited_copy_is_reported_and_the_sync_puts_the_source_back(app: Path):
    _ = herdr_shared.sync(app)
    copy = app / "mods" / "two" / "shared" / "a.js"
    _ = copy.write_text(copy.read_text(encoding="utf-8").replace("= 1", "= 9"), encoding="utf-8")

    assert [line.split(" ")[0] for line in herdr_shared.problems(app)] == ["mods/two/shared/a.js"]
    _ = herdr_shared.sync(app)
    assert "export const a = 1;" in copy.read_text(encoding="utf-8")


def test_a_module_in_no_manifest_entry_is_reported(app: Path):
    _ = (app / "shared" / "c.js").write_text("export const c = 3;\n", encoding="utf-8")

    assert "shared/c.js is in no manifest entry: add it to shared/manifest.toml" in herdr_shared.problems(app)


def test_the_sync_refuses_while_the_manifest_and_the_sources_disagree(app: Path):
    _ = (app / "shared" / "c.js").write_text("export const c = 3;\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"shared/c\.js is in no manifest entry"):
        _ = herdr_shared.sync(app)
    assert not (app / "mods" / "one" / "shared").exists()  # nothing was written


def test_a_manifest_entry_without_a_source_is_reported(app: Path):
    (app / "shared" / "a.js").unlink()

    assert "shared/manifest.toml lists a.js, which has no source in shared/" in herdr_shared.problems(app)


def test_a_manifest_entry_for_a_mod_that_does_not_exist_is_reported(app: Path):
    _ = (app / "shared" / "manifest.toml").write_text('[modules."a.js"]\nmods = ["one", "gone"]\n', encoding="utf-8")

    found = herdr_shared.problems(app)

    assert "shared/manifest.toml lists a.js for gone, which is no mod of this repo" in found


def test_a_copy_that_nothing_lists_any_more_is_reported_and_the_sync_removes_it(app: Path):
    _ = herdr_shared.sync(app)
    stale = app / "mods" / "one" / "shared" / "old.js"
    _ = stale.write_text(herdr_shared.header("old.js"), encoding="utf-8")

    assert herdr_shared.problems(app) == [
        "mods/one/shared/old.js is a copy of nothing the manifest lists: run `inv herdr.sync-shared`"
    ]
    assert herdr_shared.sync(app) == [stale]
    assert not stale.exists()


def test_the_sync_will_not_delete_a_file_that_is_not_a_copy(app: Path):
    _ = herdr_shared.sync(app)
    own = app / "mods" / "one" / "shared" / "mine.js"
    _ = own.write_text("export const mine = 1;\n", encoding="utf-8")

    with pytest.raises(ValueError, match="is not a copy"):
        _ = herdr_shared.sync(app)
    assert own.exists()


def test_the_task_says_what_it_wrote_and_the_command_refuses_with_the_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys
):
    written = tmp_path / "mods" / "one" / "shared" / "a.js"
    written.parent.mkdir(parents=True)
    _ = written.write_text("", encoding="utf-8")
    removed = tmp_path / "mods" / "one" / "shared" / "old.js"
    monkeypatch.setattr(herdr, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(herdr_shared, "sync", lambda: [written, removed])

    herdr.sync_shared(Context())

    said = capsys.readouterr().out
    assert "wrote mods/one/shared/a.js" in said
    assert "removed mods/one/shared/old.js" in said

    def refuse() -> list[Path]:
        raise ValueError("shared/c.js is in no manifest entry")

    monkeypatch.setattr(herdr_shared, "sync", refuse)
    with pytest.raises(Exit, match="no manifest entry"):
        herdr.sync_shared(Context())


def test_the_task_is_development_only_so_the_shim_does_not_publish_it():
    assert util.is_dev_only(herdr.sync_shared)


def test_install_mods_and_deploy_status_cover_every_copy_without_a_special_case():
    """The copies are ordinary files of a mod's folder, so the deploy that copies the folder carries
    them and `deploy.status` can tell when one drifted."""
    deployed = {managed.source for managed in herdr.managed_files()}

    for path in herdr_shared.expected_copies():
        assert path.relative_to(herdr._REPO_ROOT).as_posix() in deployed
