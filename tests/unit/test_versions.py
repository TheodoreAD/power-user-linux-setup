"""tasks/versions.py and the override path of every installer that takes a version."""

from typing import cast

import pytest
from invoke import Context, Exit

from tasks import apt, herdr, inventory, node, python, scoop, tools, util, verify, version_status, versions

REFS = """aaa\trefs/tags/v0.9.2
bbb\trefs/tags/v0.19.0
ccc\trefs/tags/v0.20.0-rc1
ddd\trefs/tags/stable
"""


class Run:
    """A fake Context.run: keeps the commands, answers what `answers` holds by substring."""

    def __init__(self, answers: dict[str, str] | None = None) -> None:
        self.commands: list[str] = []
        self.answers = answers or {}

    def run(self, command: str, **_: object):
        self.commands.append(command)
        out = next((out for part, out in self.answers.items() if part in command), "")
        return type("Result", (), {"ok": True, "stdout": out, "stderr": ""})()

    def context(self) -> Context:
        return cast(Context, cast(object, self))


@pytest.fixture
def overrides(monkeypatch):
    def write(**wanted: str) -> None:
        text = "".join(f'[packages.{n.replace("_", "-")}]\nversion = "{v}"\n' for n, v in wanted.items())
        util.OVERRIDES_PATH.write_text(text, encoding="utf-8")
        util.load_version_overrides.cache_clear()

    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    monkeypatch.setattr(util, "DRY_RUN", False)
    return write


def test_without_an_override_nothing_is_asked():
    assert versions.asked("repo-tasks") is None
    assert versions.uv_requirement("apm", "apm-cli==1.0.2") == "apm-cli==1.0.2"
    assert versions.target("go", lambda: pytest.fail("no lookup without latest")) is None


def test_newest_tag_is_the_highest_release_and_nothing_else():
    assert versions.newest_of(REFS) == "v0.19.0"
    assert versions.newest_of("eee\trefs/tags/stable\n") is None


@pytest.mark.parametrize(
    ("package", "wanted", "expected"),
    [
        ("apm-cli==1.0.2", "1.1.0", "apm-cli==1.1.0"),
        ("apm-cli==1.0.2", "latest", "apm-cli"),
        (
            "repo-tasks @ git+https://host/a/repo-tasks@main",
            "v0.18.0",
            "repo-tasks @ git+https://host/a/repo-tasks@v0.18.0",
        ),
        (
            "repo-tasks @ git+https://host/a/repo-tasks@main",
            "latest",
            "repo-tasks @ git+https://host/a/repo-tasks@v9.0.0",
        ),
        ("repo-tasks @ git+https://host/a/repo-tasks", "v0.1.0", "repo-tasks @ git+https://host/a/repo-tasks@v0.1.0"),
    ],
)
def test_uv_requirement_under_an_override(monkeypatch, overrides, package, wanted, expected):
    monkeypatch.setattr(versions, "newest_tag", lambda _repo: "v9.0.0")
    name = "apm" if package.startswith("apm") else "repo-tasks"
    overrides(**{name.replace("-", "_"): wanted})
    assert versions.uv_requirement(name, package) == expected


@pytest.mark.parametrize("value", ['"; rm -rf /"', "'-x'", "3"])
def test_a_value_that_is_no_version_raises(value):
    util.OVERRIDES_PATH.write_text(f"[packages.apm]\nversion = {value}\n", encoding="utf-8")
    with pytest.raises(RuntimeError, match="version must be"):
        util.load_version_overrides()


def test_a_package_that_takes_no_version_is_named_and_ignored(overrides, capsys):
    overrides(git="2.0")
    assert versions.asked("git") is None
    assert "[packages.git] can't be installed at a chosen version" in capsys.readouterr().out


def test_install_tools_installs_the_asked_version_and_records_it(monkeypatch, overrides):
    overrides(apm="1.1.0")
    monkeypatch.setattr(util, "command_exists", lambda _name: True)
    monkeypatch.setattr(versions, "uv_tools", lambda: {"apm-cli": "1.1.0"})
    monkeypatch.setattr(python.deploy, "apply_config_files", lambda *_: None)
    run = Run()
    python.install_tools.body(run.context(), name="apm")
    assert run.commands[0].endswith("apm-cli==1.1.0")
    assert versions.recorded("apm") == "1.1.0"


def test_keep_only_leaves_a_machine_without_the_tool_alone(monkeypatch, overrides):
    monkeypatch.setattr(util, "command_exists", lambda name: name == "uv")
    monkeypatch.setattr(versions, "uv_tools", dict)
    run = Run()
    python.install_tools.body(run.context(), name="repo-tasks")
    assert run.commands == []
    cfg = util.enabled_packages()["repo-tasks"]
    assert verify._resolve("repo-tasks", cfg, util.PackageMethod.UV_TOOL)[0] == "skip"


def test_windows_installs_repo_tasks_with_its_inv(monkeypatch):
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    monkeypatch.setattr(util, "command_exists", lambda _name: True)
    monkeypatch.setattr(versions, "uv_tools", dict)
    monkeypatch.setattr(python.deploy, "apply_config_files", lambda *_: None)
    run = Run()
    python.install_tools.body(run.context(), name="repo-tasks")
    assert "--with-executables-from invoke --force" in run.commands[0]
    assert run.commands[0].endswith('"repo-tasks @ git+https://github.com/TheodoreAD/repo-tasks@main"')


def test_an_archive_is_reinstalled_only_when_the_asked_version_differs(monkeypatch, overrides, tmp_path):
    cfg: util.PackageConfig = {**util.load_config()["packages"]["go"]}
    cfg["install_dir"], cfg["extract_to"] = str(tmp_path / "go"), str(tmp_path)
    monkeypatch.setattr(tools, "_check_tool", lambda *_: True)
    monkeypatch.setattr(util, "ensure_symlink_path", lambda *_: False)
    monkeypatch.setattr(util, "verify_sha256", lambda *_: None)
    run = Run()
    tools._install_archive(run.context(), "go", cfg)
    assert run.commands == []

    overrides(go="go1.20.1")
    record = Run()
    versions.record("go", "go1.20.1")
    tools._install_archive(record.context(), "go", cfg)
    assert record.commands == []

    versions.record("go", "go1.19")
    tools._install_archive(record.context(), "go", cfg)
    assert "go1.20.1.linux-amd64.tar.gz" in record.commands[0]
    assert versions.recorded("go") == "go1.20.1"


def test_a_deb_github_override_replaces_the_tag_and_latest_looks_it_up(overrides):
    cfg = cast(util.PackageConfig, cast(object, {"repo": "a/b", "tag": "v1", "tag_prefix": "v"}))
    name = next(n for n, c in util.load_config()["packages"].items() if c.get("method") == "deb-github")
    overrides(**{name.replace("-", "_"): "v2.0.0"})
    assert apt._resolve_version(Run().context(), name, cfg) == "2.0.0"
    overrides(**{name.replace("-", "_"): "latest"})
    run = Run({"releases/latest": "https://github.com/a/b/releases/tag/v3.0.0"})
    assert apt._resolve_version(run.context(), name, cfg) == "3.0.0"


def test_a_binary_url_takes_the_asked_version(overrides):
    cfg = util.load_config()["packages"]["ctlptl"]
    overrides(ctlptl="0.8.0")
    assert tools._version(Run().context(), "ctlptl", cfg, "download_url") == "0.8.0"


def test_node_installs_the_asked_version(monkeypatch, overrides):
    overrides(node="22.1.0")
    monkeypatch.setattr(node.Path, "exists", lambda _self: True)
    run = Run({"node --version": "v22.1.0"})
    node.install.body(run.context())
    assert any("nvm install 22.1.0 && nvm alias default 22.1.0" in c for c in run.commands)
    assert versions.recorded("node") == "22.1.0"


def test_tsukimori_takes_another_release_without_a_reviewed_commit(monkeypatch, overrides, tmp_path):
    overrides(herdr_tsukimori="latest")
    monkeypatch.setattr(versions, "newest_tag", lambda _repo: "v9.0.0")
    monkeypatch.setattr(herdr, "TSUKIMORI", tmp_path)
    repo = herdr._pinned()[0]
    run = Run({"remote get-url": repo, "rev-list": "f" * 40})
    herdr._take_release(run.context())
    assert f"git -C {tmp_path} fetch --quiet origin tag v9.0.0" in run.commands
    assert run.commands[-1].endswith(f"checkout --quiet --detach {'f' * 40}")
    assert versions.recorded("herdr-tsukimori") == "v9.0.0"


@pytest.mark.parametrize(
    ("wanted", "have", "expected"),
    [
        ("1.0.0", "2.0.0", ["download", "uninstall", "install", "hold"]),
        ("1.0.0", None, ["install", "hold"]),
        ("2.0.0", "2.0.0", ["hold"]),
        ("latest", "2.0.0", ["unhold", "update"]),
    ],
)
def test_scoop_moves_an_app_to_the_asked_version(monkeypatch, wanted, have, expected):
    calls: list[str] = []
    now = {"version": have}

    def fake(*args: str) -> None:
        calls.append(args[0])
        if args[0] == "install":
            now["version"] = wanted

    monkeypatch.setattr(scoop, "_run", fake)
    monkeypatch.setattr(scoop, "_ensure_bucket", lambda _b: None)
    monkeypatch.setattr(scoop, "installed", lambda _a: now["version"] is not None)
    monkeypatch.setattr(scoop, "installed_version", lambda _a: now["version"])
    monkeypatch.setattr(scoop, "_fetched", lambda *_: True)
    scoop._install_version("ripgrep", {}, "main", "ripgrep", wanted)
    assert calls == expected


def test_scoop_keeps_what_is_there_when_the_version_cannot_be_fetched(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(scoop, "_run", lambda *args: calls.append(args[0]))
    monkeypatch.setattr(scoop, "_ensure_bucket", lambda _b: None)
    monkeypatch.setattr(scoop, "installed", lambda _a: True)
    monkeypatch.setattr(scoop, "installed_version", lambda _a: "2.0.0")
    monkeypatch.setattr(scoop, "_fetched", lambda *_: False)
    with pytest.raises(Exit, match=r"2\.0\.0 is left installed"):
        scoop._install_version("ripgrep", {}, "main", "ripgrep", "1.0.0")
    assert calls == ["download"]


def test_on_windows_a_node_override_is_nodes_version_and_leaves_fnm_alone(monkeypatch, overrides):
    overrides(node="22.1.0")
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    monkeypatch.setattr(scoop, "installed", lambda _app: True)
    monkeypatch.setattr(scoop, "_script", lambda: util.OVERRIDES_PATH)
    monkeypatch.setattr(scoop, "_allow_local_scripts", lambda: None)
    monkeypatch.setattr(scoop, "_ensure_scoop", lambda: None)
    monkeypatch.setattr(scoop, "use_shims", lambda: None)
    monkeypatch.setattr(scoop, "_run", lambda *args: pytest.fail(f"scoop ran {args}"))
    monkeypatch.setattr(scoop.deploy, "apply_config_files", lambda *_: None)
    scoop.install_packages.body(Run().context(), name="node")
    versions.record("node", "22.1.0")
    monkeypatch.setattr(scoop, "installed_version", lambda _app: "1.39.0")
    monkeypatch.setattr(versions, "uv_tools", dict)
    monkeypatch.setattr(inventory, "said_by", lambda _command: None)
    monkeypatch.setattr(node, "default_version", lambda: None)
    monkeypatch.setattr(versions, "uv_commits", dict)
    assert ("node", "22.1.0 (overrides.toml)", "22.1.0") in version_status.rows()


def test_status_lists_what_is_asked_beside_what_is_installed(monkeypatch, overrides):
    overrides(repo_tasks="latest")
    monkeypatch.setattr(versions, "uv_tools", lambda: {"repo-tasks": "0.19.0"})
    monkeypatch.setattr(inventory, "said_by", lambda _command: None)
    monkeypatch.setattr(node, "default_version", lambda: None)
    monkeypatch.setattr(versions, "uv_commits", dict)
    monkeypatch.setattr(herdr, "TSUKIMORI", util.OVERRIDES_PATH.parent / "no-checkout")
    rows = {name: (wanted, have) for name, wanted, have in version_status.rows()}
    assert rows["repo-tasks"] == ("latest (overrides.toml)", "0.19.0")
    assert rows["apm"] == ("1.0.2 (setup.toml)", "not recorded")
    assert rows["herdr-tsukimori"] == ("v0.5.0 (setup.toml)", "not recorded")


def test_commit_of_a_tool_installed_from_a_branch_is_read_from_its_install_record(monkeypatch, tmp_path):
    # `uv tool list` shows only a version for one installed from `@main`, which never matches a locked commit.
    commit = "b" * 40
    record = tmp_path / "repo-tasks" / "lib" / "python3.14" / "site-packages" / "repo_tasks-0.20.0.dist-info"
    record.mkdir(parents=True)
    (record / "direct_url.json").write_text(f'{{"vcs_info": {{"commit_id": "{commit}"}}}}', encoding="utf-8")
    done = type("Done", (), {"stdout": f"{tmp_path}\n", "returncode": 0})()
    monkeypatch.setattr(versions.shutil, "which", lambda _name: "uv")
    monkeypatch.setattr(versions.subprocess, "run", lambda *_args, **_kwargs: done)
    monkeypatch.setattr(versions, "uv_tools", lambda: {"repo-tasks": "0.20.0", "copier": "9.19.3"})
    assert versions.uv_commits() == {"repo-tasks": commit}


def test_the_installed_node_is_nvms_default_not_the_one_on_path(monkeypatch):
    # A shell keeps the Node it started with after `nvm alias default` has moved.
    monkeypatch.setattr(node, "default_version", lambda: "26.15.0")
    monkeypatch.setattr(inventory, "said_by", lambda _command: "26.15.1")
    assert inventory.Inventory.node() == "26.15.0"
