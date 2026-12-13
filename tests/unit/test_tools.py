"""Unit tests for tasks/tools.py's _install_wrapper_script — the install-time writer for
`content_file` packages such as ~/.agents/AGENTS.md. Since it delegates the content write to
tasks/deploy.py, what's tested here is the contract at this call site: a fresh destination is
created, a hand-edited one is never silently overwritten (the exact loss this conversion exists to
close), and PULSE_ASSUME_YES restores the unattended overwrite. The symlink writer itself moved to
tasks/deploy.py on 2026-09-04; the tests exercising it through this installer stayed here, since
this call site is what has to keep wiring it correctly. See tests/README.md.

Also covers _install_archive's compression handling, which is the one part of that installer with
a format it cannot declare: the archive is fetched to a file and read with `tar -xf` so tar sniffs
gzip/xz/bzip2 itself. These run the real shell against real tarballs over file:// URLs — the bug
being guarded is a tar invocation, so mocking the run would test nothing.

And _install_script's download, the same way and for the same reason: the bug was a pipeline whose
exit code was its last stage's, which only a real shell exhibits.
"""

import hashlib
import subprocess
from pathlib import Path
from typing import (
    cast,
    override,
)

import pytest
from invoke import Context, MockContext, Result

from tasks import deploy, tools, util
from tests.platforms import needs_symlinks, posix_only


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    """Repo root and deploy manifest under tmp_path — never the real repo or ~/.local/state."""
    monkeypatch.setattr(deploy, "_REPO_ROOT", tmp_path)
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "state" / "deployed.json")
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "ASSUME_YES", False)
    (tmp_path / "config.sh").write_text("echo hi\n", encoding="utf-8", newline="\n")


def _cfg(tmp_path, *, also_deploy_to: str | list[str | util.MirrorEntry] | None = None) -> util.PackageConfig:
    cfg: util.PackageConfig = {"dest": str(tmp_path / "deployed.sh"), "content_file": "config.sh"}
    if also_deploy_to is not None:
        cfg["also_deploy_to"] = also_deploy_to
    return cfg


@posix_only("checks the executable bit, which Windows does not keep")
def test_install_wrapper_script_writes_matching_content(tmp_path):
    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))

    dest = tmp_path / "deployed.sh"
    assert dest.read_text(encoding="utf-8") == "echo hi\n"
    assert dest.stat().st_mode & 0o111, "a wrapper script must be executable"


def test_install_wrapper_script_records_the_write_in_the_deploy_manifest(tmp_path):
    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))

    entry = deploy.load_manifest()[str(tmp_path / "deployed.sh")]
    assert entry["package"] == "test-tool"
    assert entry["source"] == "config.sh"


def test_install_wrapper_script_raises_when_dest_doesnt_match_after_write(tmp_path, monkeypatch):
    # The exact gap this check exists to catch: the write call "succeeds" but what actually landed
    # on disk doesn't match — simulated here by racing a second writer in between our write and
    # our own re-read, rather than mocking the write (which would just prove the mock works).
    dest = tmp_path / "deployed.sh"
    real_write_bytes = Path.write_bytes

    def racing_write_bytes(self, data, *args, **kwargs):
        n = real_write_bytes(self, data, *args, **kwargs)
        if self == dest:
            real_write_bytes(self, b"clobbered by something else\n")
        return n

    monkeypatch.setattr(Path, "write_bytes", racing_write_bytes)

    with pytest.raises(RuntimeError, match="doesn't match"):
        tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))
    assert not deploy._MANIFEST.exists(), "a failed write must never be recorded as ours"


def test_install_wrapper_script_never_silently_overwrites_a_hand_edit(tmp_path, monkeypatch, capsys):
    # The regression this conversion exists to prevent: ~/.agents/AGENTS.md edited at the destination,
    # then `inv tools.install` — which used to overwrite unconditionally. Non-tty, no --yes: the
    # edit survives, and the run says so instead of looking like a successful install.
    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))
    dest = tmp_path / "deployed.sh"
    dest.write_text("echo edited by hand\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr("sys.stdin", type("NoTTY", (), {"isatty": staticmethod(lambda: False)})())

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))

    assert dest.read_text(encoding="utf-8") == "echo edited by hand\n"
    out = capsys.readouterr().out
    assert "-echo edited by hand" in out
    assert "+echo hi" in out
    assert "left alone" in out


def test_install_wrapper_script_overwrites_a_hand_edit_under_pulse_assume_yes(tmp_path, monkeypatch, capsys):
    # The unattended path (bootstrap-devcontainer.sh sets PULSE_ASSUME_YES=1): overwrite, and say so.
    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))
    dest = tmp_path / "deployed.sh"
    dest.write_text("echo edited by hand\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(util, "ASSUME_YES", True)
    monkeypatch.setattr(util, "confirm", lambda *a, **k: pytest.fail("PULSE_ASSUME_YES must not prompt"))

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))

    assert dest.read_text(encoding="utf-8") == "echo hi\n"
    assert "overwrote" in capsys.readouterr().out


def test_install_wrapper_script_redeploys_a_changed_source_without_prompting(tmp_path, monkeypatch):
    # The destination still holds exactly what PULSE last wrote, so nothing can be lost.
    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))
    (tmp_path / "config.sh").write_text("echo v2\n", encoding="utf-8", newline="\n")
    monkeypatch.setattr(util, "confirm", lambda *a, **k: pytest.fail("a stale redeploy must not prompt"))

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))

    assert (tmp_path / "deployed.sh").read_text(encoding="utf-8") == "echo v2\n"


def test_install_wrapper_script_dry_run_reports_ok_or_missing_without_writing(tmp_path, monkeypatch, capsys):
    # phases.py's "already looks complete" probe greps this output for MISSING — the label must
    # survive the conversion, and a dry run must never write or record anything.
    monkeypatch.setattr(util, "DRY_RUN", True)

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path))

    assert "MISSING" in capsys.readouterr().out
    assert not (tmp_path / "deployed.sh").exists()
    assert not deploy._MANIFEST.exists()


def test_install_wrapper_script_writes_the_mirror(tmp_path):
    mirror = tmp_path / "CLAUDE.md"

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path, also_deploy_to=str(mirror)))

    assert not mirror.is_symlink()
    assert mirror.read_text(encoding="utf-8") == (tmp_path / "deployed.sh").read_text(encoding="utf-8")


def test_install_wrapper_script_leaves_someone_elses_file_at_a_mirror_path_alone(tmp_path, capsys):
    mirror = tmp_path / "CLAUDE.md"
    mirror.write_text("a real file nobody here wrote\n", encoding="utf-8", newline="\n")

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path, also_deploy_to=str(mirror)))

    assert mirror.read_text(encoding="utf-8") == "a real file nobody here wrote\n"
    assert "Leaving it alone" in capsys.readouterr().out


def test_install_wrapper_script_writes_every_mirror_in_a_list(tmp_path):
    """One canonical file, copied into several agents' own instruction paths."""
    claude = tmp_path / "dot-claude" / "CLAUDE.md"
    copilot = tmp_path / "dot-copilot" / "copilot-instructions.md"
    claude.parent.mkdir()
    copilot.parent.mkdir()

    cfg = _cfg(tmp_path, also_deploy_to=[str(claude), str(copilot)])
    tools._install_wrapper_script(MockContext(), "test-tool", cfg)

    deployed = (tmp_path / "deployed.sh").read_text(encoding="utf-8")
    assert claude.read_text(encoding="utf-8") == copilot.read_text(encoding="utf-8") == deployed
    assert not claude.is_symlink()
    assert not copilot.is_symlink()


def test_install_wrapper_script_skips_a_mirror_whose_parent_doesnt_exist(tmp_path, capsys):
    """A missing ~/.codex means Codex isn't installed — creating it to hold an instruction file
    would make an absent agent look present, so the link is reported and skipped instead."""
    absent = tmp_path / "dot-codex" / "AGENTS.md"

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path, also_deploy_to=[str(absent)]))

    assert not absent.parent.exists()
    assert "skipped" in capsys.readouterr().out


def test_install_wrapper_script_writes_for_installed_agents_and_skips_the_rest(tmp_path):
    """One absent agent must not stop the others from being written."""
    present = tmp_path / "dot-claude" / "CLAUDE.md"
    present.parent.mkdir()
    absent = tmp_path / "dot-codex" / "AGENTS.md"

    cfg = _cfg(tmp_path, also_deploy_to=[str(absent), str(present)])
    tools._install_wrapper_script(MockContext(), "test-tool", cfg)

    assert present.read_text(encoding="utf-8") == (tmp_path / "deployed.sh").read_text(encoding="utf-8")
    assert not absent.parent.exists()


def test_mirror_dests_expands_every_declared_path(tmp_path):
    """Every destination is a vendor path and therefore conditional. The `always = true` table form
    that opted one out was retired with `~/AGENTS.md`, its only user, on 2026-09-09."""
    dests = deploy.mirror_dests(_cfg(tmp_path, also_deploy_to=[str(tmp_path / "a"), str(tmp_path / "b")]))

    assert dests == [tmp_path / "a", tmp_path / "b"]


def test_mirror_dests_accepts_a_bare_string(tmp_path):
    """One destination is still the common case — a wrapper script aliased under another name."""
    assert deploy.mirror_dests(_cfg(tmp_path, also_deploy_to=str(tmp_path / "a"))) == [tmp_path / "a"]


def test_mirror_dests_rejects_a_table_without_platforms(tmp_path):
    """A table exists only to narrow platforms, so `{ path }` alone (the retired `always` form's
    shape) is refused by name rather than reaching `Path()` and reporting on `os.PathLike`. The cast
    is the point — this is TOML a type checker never sees, which is why the runtime check exists."""
    bad = cast("object", {"dest": str(tmp_path / "d.sh"), "also_deploy_to": [{"path": "x"}]})
    cfg = cast("util.PackageConfig", bad)
    with pytest.raises(TypeError, match=r"also_deploy_to takes a path string or a \{ path, platforms \} table"):
        deploy.mirror_dests(cfg)


@pytest.mark.parametrize(
    ("platform", "expected"),
    [(util.Platform.LINUX, ["claude", "copilot"]), (util.Platform.WINDOWS, ["claude"])],
    ids=["linux", "windows"],
)
def test_a_mirror_table_applies_only_on_its_platforms(tmp_path, monkeypatch, platform, expected):
    # Copilot's instructions path is Linux-only until Copilot on Windows is decided.
    monkeypatch.setattr(util, "current_platform", lambda: platform)
    cfg = _cfg(tmp_path)
    cfg["also_deploy_to"] = [
        str(tmp_path / "claude"),
        {"path": str(tmp_path / "copilot"), "platforms": ["linux"]},
    ]

    assert deploy.mirror_dests(cfg) == [tmp_path / name for name in expected]


def test_a_dest_change_rewrites_the_old_real_file_as_a_mirror(tmp_path, capsys):
    """Moving a package's `dest` must not leave two real files diverging from each other.

    This is the `agents-md` move of 2026-09-04 in miniature: deploy to path A, repoint `dest` at
    path B, declare A as a mirror. A holds exactly what PULSE wrote, so rewriting it loses nothing —
    and refusing would strand every existing machine in the split-brain state.
    """
    old = tmp_path / "AGENTS.md"
    new = tmp_path / "dot-agents" / "AGENTS.md"
    tools._install_wrapper_script(MockContext(), "agents-md", {"dest": str(old), "content_file": "config.sh"})
    assert old.is_file()
    assert not old.is_symlink()

    # The source moves on in the same step, so the old file is genuinely stale rather than
    # coincidentally identical — otherwise `mirror_ok` short-circuits and this proves nothing.
    (tmp_path / "config.sh").write_text("echo v2\n", encoding="utf-8", newline="\n")
    moved: util.PackageConfig = {
        "dest": str(new),
        "content_file": "config.sh",
        "also_deploy_to": [str(old)],
    }
    tools._install_wrapper_script(MockContext(), "agents-md", moved)

    assert new.read_text(encoding="utf-8") == "echo v2\n"
    assert not old.is_symlink()
    assert old.read_text(encoding="utf-8") == "echo v2\n"
    assert "replaced a stale copy" in capsys.readouterr().out


def test_a_dest_change_rewrites_a_mirror_that_held_the_old_dests_content(tmp_path, capsys):
    """A vendor mirror left holding the previous destination's content is stale, not a hand-edit.

    Without this the four `~/.claude`, `~/.codex`, ... copies keep whatever the old file said after
    a move — the agent reads content that no longer gets updated, and nothing says so.
    """
    old = tmp_path / "AGENTS.md"
    new = tmp_path / "dot-agents" / "AGENTS.md"
    vendor = tmp_path / "dot-claude" / "CLAUDE.md"
    vendor.parent.mkdir()
    tools._install_wrapper_script(
        MockContext(), "agents-md", {"dest": str(old), "content_file": "config.sh", "also_deploy_to": [str(vendor)]}
    )
    assert vendor.read_text(encoding="utf-8") == old.read_text(encoding="utf-8")

    (tmp_path / "config.sh").write_text("echo moved\n", encoding="utf-8", newline="\n")
    moved: util.PackageConfig = {"dest": str(new), "content_file": "config.sh", "also_deploy_to": [str(vendor)]}
    tools._install_wrapper_script(MockContext(), "agents-md", moved)

    assert new.read_text(encoding="utf-8") == "echo moved\n"
    assert vendor.read_text(encoding="utf-8") == "echo moved\n"


def test_a_dest_change_still_refuses_to_replace_a_hand_edited_old_file(tmp_path, capsys):
    """The never-clobber promise outranks the migration: a DIRTY old file is still someone's work."""
    old = tmp_path / "AGENTS.md"
    new = tmp_path / "dot-agents" / "AGENTS.md"
    tools._install_wrapper_script(MockContext(), "agents-md", {"dest": str(old), "content_file": "config.sh"})
    old.write_text("edited by hand after the deploy\n", encoding="utf-8", newline="\n")

    moved: util.PackageConfig = {
        "dest": str(new),
        "content_file": "config.sh",
        "also_deploy_to": [str(old)],
    }
    tools._install_wrapper_script(MockContext(), "agents-md", moved)

    assert old.read_text(encoding="utf-8") == "edited by hand after the deploy\n"
    assert not old.is_symlink()
    assert "Leaving it alone" in capsys.readouterr().out


@needs_symlinks()
def test_a_hand_made_symlink_to_an_unmanaged_file_is_left_alone(tmp_path, capsys):
    """Only a link into something this repo deployed is replaceable — the manifest is the proof."""
    someone_elses = tmp_path / "notes.md"
    someone_elses.write_text("my own file\n", encoding="utf-8", newline="\n")
    link = tmp_path / "CLAUDE.md"
    link.symlink_to(someone_elses)

    tools._install_wrapper_script(MockContext(), "test-tool", _cfg(tmp_path, also_deploy_to=str(link)))

    assert link.resolve() == someone_elses.resolve()
    assert "Leaving it alone" in capsys.readouterr().out


def test_install_wrapper_script_dry_run_ignores_a_link_whose_parent_doesnt_exist(tmp_path, monkeypatch, capsys):
    """The dry run must apply the same absent-agent rule the writer does.

    It didn't, and reported `[agents-md] MISSING` on a machine where `deploy.status` said `ok` and
    the deployed file was correct — because `~/.codex/` and `~/.gemini/` don't exist here and the
    dry-run branch counted their unmade links as failures. A dry run that cries wolf on a healthy
    machine is how a report teaches people to ignore it.
    """
    cfg = _cfg(tmp_path, also_deploy_to=[str(tmp_path / "dot-codex" / "AGENTS.md")])
    tools._install_wrapper_script(MockContext(), "test-tool", cfg)  # deploy the content for real
    capsys.readouterr()
    monkeypatch.setattr(util, "DRY_RUN", True)

    tools._install_wrapper_script(MockContext(), "test-tool", cfg)

    assert "MISSING" not in capsys.readouterr().out


class _ShellContext(Context):
    """Runs the command strings _install_archive builds, for real, via subprocess.

    Only the runner is substituted — the commands, and the tar that executes them, are the real
    ones, which is where the bug being guarded lives. Invoke's own Local runner can't be used here:
    it mirrors stdin (which pytest's capture refuses outright) and leaks the subprocess file
    objects, which pytest's unraisable-exception plugin then reports as a failure in whichever
    unrelated test happens to trigger the collection.
    """

    @override
    def run(self, command: str, **kwargs: object) -> Result:
        done = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        return Result(command=command, stdout=done.stdout, exited=0)


def _tarball(tmp_path: Path, name: str, flag: str) -> Path:
    """A real archive with one file one level down, so strip_components has something to strip."""
    src = tmp_path / "src" / "Telegram"
    src.mkdir(parents=True)
    (src / "binary").write_text("payload\n", encoding="utf-8", newline="\n")
    archive = tmp_path / name
    subprocess.run(["tar", f"-c{flag}f", str(archive), "-C", str(tmp_path / "src"), "Telegram"], check=True)
    return archive


def _archive_cfg(install_dir: Path, archive: Path) -> util.PackageConfig:
    return {
        "download_url": archive.as_uri(),
        "extract_to": str(install_dir),
        "install_dir": str(install_dir),
        "strip_components": 1,
        "check_path": str(install_dir / "binary"),
    }


@pytest.mark.parametrize(("suffix", "flag"), [("tar.gz", "z"), ("tar.xz", "J"), ("tar.bz2", "j")])
def test_install_archive_extracts_every_compression_format(tmp_path, suffix, flag):
    """tar's -z was hardcoded, so anything but gzip failed outright with "Archive is compressed.
    Use -J option". Telegram Desktop ships only .tar.xz, and its download URL carries no extension
    to sniff, so the format has to be detected from the bytes."""
    install_dir = tmp_path / "installed"

    tools._install_archive(_ShellContext(), "t", _archive_cfg(install_dir, _tarball(tmp_path, f"a.{suffix}", flag)))

    assert (install_dir / "binary").read_text(encoding="utf-8") == "payload\n"


def test_install_archive_leaves_no_download_behind(tmp_path):
    """The fetched archive is a temp file — extracting from one must not leave it in install_dir."""
    install_dir = tmp_path / "installed"

    tools._install_archive(_ShellContext(), "t", _archive_cfg(install_dir, _tarball(tmp_path, "a.tar.xz", "J")))

    assert sorted(p.name for p in install_dir.iterdir()) == ["binary"]


def _checksummed(tmp_path: Path, archive: Path, listing: str) -> util.PackageConfig:
    sums = tmp_path / "checksums.txt"
    sums.write_text(listing, encoding="utf-8", newline="\n")
    return {**_archive_cfg(tmp_path / "installed", archive), "checksum_url": sums.as_uri()}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_install_archive_installs_when_the_published_checksum_matches(tmp_path):
    archive = _tarball(tmp_path, "tool_1.0_linux_amd64.tar.gz", "z")
    listing = f"{'0' * 64}  tool_1.0_darwin_arm64.tar.gz\n{_sha256(archive)}  {archive.name}\n"

    tools._install_archive(_ShellContext(), "t", _checksummed(tmp_path, archive, listing))

    assert (tmp_path / "installed" / "binary").read_text(encoding="utf-8") == "payload\n"


def test_install_archive_refuses_a_download_whose_checksum_differs(tmp_path):
    """The case the field exists for: nothing may be extracted from bytes that fail the check."""
    archive = _tarball(tmp_path, "tool.tar.gz", "z")

    with pytest.raises(RuntimeError, match=r"sha256 mismatch for tool\.tar\.gz"):
        tools._install_archive(_ShellContext(), "t", _checksummed(tmp_path, archive, f"{'0' * 64}  tool.tar.gz\n"))

    assert not (tmp_path / "installed").exists()


def test_install_archive_refuses_when_the_list_does_not_name_the_asset(tmp_path):
    """A list with no line for this file is not a pass — a renamed asset would otherwise skip the
    check silently while the field still reads as protection."""
    archive = _tarball(tmp_path, "tool.tar.gz", "z")

    cfg = _checksummed(tmp_path, archive, f"{_sha256(archive)}  other.tar.gz\n")

    with pytest.raises(RuntimeError, match=r"lists no checksum for tool\.tar\.gz"):
        tools._install_archive(_ShellContext(), "t", cfg)


@pytest.mark.parametrize(
    "line",
    [
        pytest.param("{sha}\n", id="bare-hash"),  # dl.google.com's Go sums
        pytest.param("{sha} *{name}\n", id="binary-mode-star"),  # atuin's and JetBrains' sums
    ],
)
def test_install_archive_accepts_the_other_published_sum_formats(tmp_path, line):
    archive = _tarball(tmp_path, "tool.tar.gz", "z")

    listing = line.format(sha=_sha256(archive), name=archive.name)
    tools._install_archive(_ShellContext(), "t", _checksummed(tmp_path, archive, listing))

    assert (tmp_path / "installed" / "binary").exists()


def test_archive_urls_resolve_the_version_once_for_both(tmp_path):
    """Two lookups could straddle a release and pair one version's tarball with the next one's
    checksum list — a mismatch indistinguishable from corruption. MockContext answers each command
    once, so a second lookup would raise."""
    cfg: util.PackageConfig = {
        "version_cmd": "latest",
        "download_url": "https://e/v{version}/tool_{version}.tar.gz",
        "checksum_url": "https://e/v{version}/checksums.txt",
    }
    context = MockContext(run={"latest": Result(stdout="1.2.3\n")}, repeat=False)

    # pyrefly: ignore[not-required-key-access]  -- the fixture `cfg` above sets `download_url`
    assert tools._archive_urls(context, "t", cfg, cfg["download_url"]) == (
        "https://e/v1.2.3/tool_1.2.3.tar.gz",
        "https://e/v1.2.3/checksums.txt",
    )


def test_resolve_url_version_leaves_a_url_with_no_placeholder_alone():
    """Every caller routes through this, so the no-placeholder case must cost nothing — and in
    particular must not demand a version_cmd that the package has no reason to declare."""
    cfg: util.PackageConfig = {}
    assert tools._resolve_url_version(MockContext(), "t", "https://example/bin", cfg, "url") == "https://example/bin"


def test_resolve_url_version_substitutes_every_occurrence():
    """Upstreams that name the version in the asset filename usually also name it in the release
    path, so one substitution is not enough — docker-credential-helpers is exactly that shape."""
    cfg: util.PackageConfig = {"version_cmd": "echo v0.9.9"}
    context = MockContext(run={"echo v0.9.9": Result(stdout="v0.9.9\n", exited=0)})

    resolved = tools._resolve_url_version(context, "t", "https://e/{version}/tool-{version}.bin", cfg, "url")

    assert resolved == "https://e/v0.9.9/tool-v0.9.9.bin"


def test_resolve_url_version_names_the_missing_field_for_the_method_that_asked():
    """The error has to say which field carried the placeholder: `url` for the binary method,
    `download_url` for archive, and a reader with the wrong one looks in the wrong place."""
    with pytest.raises(RuntimeError, match=r"url has \{version\}"):
        tools._resolve_url_version(MockContext(), "t", "https://e/{version}", {}, "url")


def _script_cfg(script_url: str, marker: Path) -> util.PackageConfig:
    return {"script_url": script_url, "shell": f"sh -s -- written {marker}", "check_path": str(marker)}


@posix_only("runs a POSIX sh script")
def test_install_script_refuses_a_download_that_failed(tmp_path):
    """`curl -fsSL <url> | sh` is the shape this repo forbids for its own installer: a failed curl
    hands sh an empty stdin, sh exits 0, and the task printed "installed" over nothing. The download
    now lands in a file first, so its failure is the command's failure."""
    marker = tmp_path / "marker"

    with pytest.raises(subprocess.CalledProcessError):
        tools._install_script(_ShellContext(), "t", _script_cfg((tmp_path / "missing.sh").as_uri(), marker))

    assert not marker.exists()


@posix_only("runs a POSIX sh script")
def test_install_script_runs_the_script_with_the_declared_shell_arguments(tmp_path):
    """`shell` carries arguments after `-s --` (oh-my-zsh's --unattended, rustup's -y), so the
    script must still arrive on stdin for the declared shell rather than as a path it is handed."""
    script = tmp_path / "install.sh"
    script.write_text('printf "%s" "$1" > "$2"\n', encoding="utf-8", newline="\n")
    marker = tmp_path / "marker"

    tools._install_script(_ShellContext(), "t", _script_cfg(script.as_uri(), marker))

    assert marker.read_text(encoding="utf-8") == "written"
