import hashlib
import json
import os
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from typing import cast
from urllib.parse import urlparse

from invoke import Context, Exit, task

from . import apt, deploy, node, python, receipts, scoop, util, versions, windows


def _expand(value: str) -> str:
    return str(Path(value).expanduser()) if value.startswith("~") else value


def _check_tool(name: str, cfg: util.PackageConfig) -> bool:
    check_path = cfg.get("check_path")
    if check_path:
        return Path(check_path).expanduser().exists()
    return util.command_exists(cfg.get("check_cmd", name))


def _windows_download(url: str, target: Path) -> bool:
    # Windows' own curl: a file it saves is not marked as downloaded, so nothing stops to ask about it.
    curl = Path(os.environ["SYSTEMROOT"]) / "System32" / "curl.exe"
    return subprocess.run([str(curl), "-fsSL", "-o", str(target), url], check=False).returncode == 0


def json_field(data: object, path: str) -> str:
    """`TBA.0.link` in parsed JSON: names and positions, joined by dots."""
    for part in path.split("."):
        data = cast(list[object], data)[int(part)] if isinstance(data, list) else cast(dict[str, object], data)[part]
    return str(data)


def _install_program(_c: Context, name: str, cfg: util.PackageConfig) -> None:
    """A vendor's installer program on native Windows, run only when its hash is the published one."""
    if util.DRY_RUN or _check_tool(name, cfg):
        print(f"[{name}] {util.ok_label(_check_tool(name, cfg))}")
        return
    print(f"[{name}] installing...", flush=True)
    before = windows.user_environment()
    with TemporaryDirectory(prefix="pulse-installer-", ignore_cleanup_errors=True) as tmp:
        release, program, published = Path(tmp) / "release.json", Path(tmp) / "setup.exe", Path(tmp) / "sha256"
        if not _windows_download(cfg.get("release_url", ""), release):
            raise Exit(f"[{name}] could not find out the newest version")
        data = cast(object, json.loads(release.read_text(encoding="utf-8")))
        wanted = json_field(data, cfg.get("sha256_field", ""))
        if wanted.startswith("https://"):
            wanted = published.read_text(encoding="utf-8") if _windows_download(wanted, published) else ""
        if not _windows_download(json_field(data, cfg.get("url_field", "")), program):
            raise Exit(f"[{name}] the download failed")
        with program.open("rb") as file:
            got = hashlib.file_digest(file, "sha256").hexdigest()
        if got != (wanted.split() or [""])[0].lower():
            raise Exit(f"[{name}] the download does not have the published hash, so it was not run")
        _ = subprocess.run([str(program), *cfg.get("installer_args", [])], check=False, stdin=subprocess.DEVNULL)
    windows.adopt_changes(before, windows.user_environment())
    if not _check_tool(name, cfg):
        raise Exit(f"[{name}] did not install")
    _ = receipts.take(name, cfg)
    print(f"[{name}] installed")


def _install_powershell_script(name: str, cfg: util.PackageConfig) -> None:
    """A vendor's own installer on native Windows, run by the PowerShell every Windows has."""
    print(f"[{name}] installing...", flush=True)
    env = {**util.windows_powershell_env(), **cfg.get("env", {})}
    before = windows.user_environment()
    with TemporaryDirectory(prefix="pulse-script-", ignore_cleanup_errors=True) as tmp:
        script = Path(tmp) / "install.ps1"
        if _windows_download(cfg.get("script_url", ""), script):
            command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "RemoteSigned", "-File", str(script)]
            _ = subprocess.run(command, check=False, env=env, stdin=subprocess.DEVNULL)
    windows.adopt_changes(before, windows.user_environment())
    # Not by its exit code: several of them exit 0 after an error.
    if not _check_tool(name, cfg):
        raise Exit(f"[{name}] did not install; its installer's own message is above")
    _ = receipts.take(name, cfg)
    print(f"[{name}] installed")


def _install_script(c: Context, name: str, cfg: util.PackageConfig) -> None:
    if util.DRY_RUN:
        print(f"[{name}] {util.ok_label(_check_tool(name, cfg))}")
        return
    if _check_tool(name, cfg):
        print(f"[{name}] already installed")
        return

    if "script_url" not in cfg:
        raise util.missing_fields(name, "script_url")
    if util.current_platform() == util.Platform.WINDOWS:
        _install_powershell_script(name, cfg)
        return
    env = {k: _expand(v) for k, v in cfg.get("env", {}).items()}
    shell = cfg.get("shell", "sh")
    print(f"[{name}] installing...")
    # Downloaded to a file and then fed to the shell, never `curl … | sh`: in a pipeline a failed
    # curl hands the shell an empty stdin, the shell exits 0, and this printed "installed" over a
    # download that never happened. `shell` still reads the script from stdin (`sh -s -- …`), so
    # every declared value behaves exactly as it did through the pipe.
    with TemporaryDirectory(prefix="pulse-script-") as tmp:
        script = Path(tmp) / "install.sh"
        c.run(f'curl -fsSL "{cfg["script_url"]}" -o {script}')
        c.run(f"{shell} < {script}", env=env)

    if (
        not cfg.get("single_binary")
        and (src := cfg.get("symlink_from"))
        and util.ensure_symlink_path(src, cfg.get("check_cmd", name))
    ):
        print(f"[{name}] symlink created in ~/.local/bin")

    if post_install := cfg.get("post_install"):
        c.run(post_install, env=env)

    _ = receipts.take(name, cfg)
    print(f"[{name}] installed")


def _resolve_url_version(c: Context, name: str, url: str, cfg: util.PackageConfig, field: str) -> str:
    """Substitute `{version}` in a download URL from `version_cmd` or `version_url`.

    A URL with no `{version}` is returned unchanged, so every caller can route through this. Shared
    by the `archive` and `binary` methods, whose upstreams name the version in the asset filename:
    without it the alternative is a URL frozen at whatever release someone happened to type into
    setup.toml, on a method that skips when the command already exists and therefore never upgrades
    it either. `apt.py`'s deb-url resolution is deliberately not folded in here — it reports and
    returns instead of raising, because a failed .deb install is one package rather than the phase.
    """
    if "{version}" not in url:
        return url
    return url.format(version=_version(c, name, cfg, field))


def _version(c: Context, name: str, cfg: util.PackageConfig, field: str) -> str:
    """The version to install: the one overrides.toml or setup.lock names, else the upstream version
    string from `version_cmd` or `version_url`. `field` names the setting whose `{version}` asked for
    it, so a missing source is reported against the right key."""
    if wanted := versions.chosen(name):
        return wanted
    if version_cmd := cfg.get("version_cmd"):
        return c.run(version_cmd, hide=True).stdout.strip()
    if version_url := cfg.get("version_url"):
        return c.run(f"curl -fsSL {version_url} | head -1", hide=True).stdout.strip()
    raise util.missing_fields(name, f"version_cmd or version_url ({field} has {{version}})")


def _archive_urls(
    c: Context, name: str, cfg: util.PackageConfig, download: str, version: str | None = None
) -> tuple[str, str | None]:
    """`download_url` and the optional `checksum_url`, with `{version}` filled in from one lookup,
    or from `version` where the caller already has it.

    One lookup rather than two calls to _resolve_url_version: `version_cmd` is usually a GitHub
    releases API call, and a release published between two calls would pair one version's tarball
    with the next version's checksum list — a mismatch that reads exactly like a corrupt download.
    """
    checksum = cfg.get("checksum_url")
    templated = [(f, t) for f, t in (("download_url", download), ("checksum_url", checksum)) if t and "{version}" in t]
    if not templated:
        return download, checksum
    version = version or _version(c, name, cfg, templated[0][0])
    return download.format(version=version), checksum.format(version=version) if checksum else None


def _resolved(c: Context, name: str, cfg: util.PackageConfig, url: str, field: str) -> str | None:
    """The version that will be in `url`, or None for a URL that names none."""
    return _version(c, name, cfg, field) if "{version}" in url else None


def _at_asked_version(c: Context, name: str, cfg: util.PackageConfig, url: str, field: str) -> tuple[bool, str | None]:
    """For a package already here: whether to leave it, and the version an override wants instead."""
    if versions.asked(name) is None:
        print(f"[{name}] already installed")
        return True, None
    version = _resolved(c, name, cfg, url, field)
    if versions.recorded(name) == version:
        print(f"[{name}] already at {version}")
        return True, version
    return False, version


def _note(name: str, cfg: util.PackageConfig, *, fresh: bool) -> None:
    """The receipt of a downloaded tool: a new one only when nothing was at any of its paths before."""
    if fresh:
        _ = receipts.take(name, cfg)
    else:
        receipts.refresh(name, cfg)


def _install_binary(c: Context, name: str, cfg: util.PackageConfig) -> None:
    check_cmd = cfg.get("check_cmd", name)
    if util.DRY_RUN:
        print(f"[{name}] {util.ok_label(util.command_exists(check_cmd))}")
        return
    version = None
    if util.command_exists(check_cmd):
        leave, version = _at_asked_version(c, name, cfg, cfg.get("url", ""), "url")
        if leave:
            return
    if "url" not in cfg:
        raise util.missing_fields(name, "url")
    version = version or _resolved(c, name, cfg, cfg["url"], "url")
    url = cfg["url"].format(version=version) if version else cfg["url"]
    dest = Path.home() / ".local" / "bin" / check_cmd
    dest.parent.mkdir(parents=True, exist_ok=True)
    fresh = not receipts.exists(dest)
    print(f"[{name}] installing...")
    c.run(f'curl -fsSL "{url}" -o {dest}')
    c.run(f"chmod +x {dest}")
    _note(name, cfg, fresh=fresh)
    if version:
        versions.record(name, version)
    print(f"[{name}] installed")


def _install_git_clone(c: Context, name: str, cfg: util.PackageConfig) -> None:
    if "dest" not in cfg or "repo" not in cfg:
        raise util.missing_fields(name, "dest", "repo")
    dest = Path(cfg["dest"]).expanduser()
    if util.DRY_RUN:
        print(f"[{name}] {util.ok_label(dest.exists())}")
        return
    if dest.exists():
        print(f"[{name}] already installed")
        return
    depth = cfg.get("depth")
    depth_flag = f"--depth={depth} " if depth else ""
    print(f"[{name}] installing...")
    c.run(f"git clone {depth_flag}{cfg['repo']} {dest}")
    _note(name, cfg, fresh=True)
    print(f"[{name}] installed")


def _install_wrapper_script(c: Context, name: str, cfg: util.PackageConfig) -> None:
    # content_file, not an inline `content` string: the deployed file lives as a real file under
    # config/ in this repo (readable, diffable, editable with normal tooling) and setup.toml just
    # points at it, the same way [packages.p10k]/zsh.py's p10k_configure already reads
    # config/p10k.zsh rather than embedding it. The content write itself goes through
    # tasks/deploy.py — the one writer for every path under ~ — so an edit made at the destination
    # is shown as a diff and asked about, never silently overwritten (which this function used to
    # do, and which ate hand-edits to ~/.agents/AGENTS.md twice in one day). Only the symlink handling
    # stays here: creating/validating a symlink isn't a content write.
    if "dest" not in cfg:
        raise util.missing_fields(name, "dest")
    dest = Path(cfg["dest"]).expanduser()
    # `assembled_from` composes the destination from every fragment declared under the named
    # any-section field instead of copying one `content_file` — see deploy.assemble(). Built here
    # from the cfg passed in rather than looked up in deploy's registry: this installer is called
    # with one section's config, and reaching back into the global one would make it depend on
    # state its caller never supplied.
    if field := cfg.get("assembled_from"):
        managed = deploy.assembled_entry(name, dest, field)
    elif content_file := cfg.get("content_file"):
        managed = deploy.Managed(
            path=dest,
            package=name,
            source=content_file,
            mechanism=deploy.Mechanism.WRAPPER_SCRIPT,
        )
    else:
        raise util.missing_fields(name, "content_file (or assembled_from)")
    mirrors = deploy.mirror_dests(cfg)
    overflow = list(deploy.overflow_entries(name, cfg))

    if util.DRY_RUN:
        # Mirrors whose parent directory is absent are skipped, exactly as `ensure_mirror` and
        # `verify._mirror_checks` skip them: a missing `~/.codex/` means that agent isn't
        # installed, which is a correct state and not a failure. Without this the dry run reported
        # `agents-md` MISSING on a machine where `deploy.status` said `ok` and the deployed file was
        # genuinely right — a false alarm on a healthy machine, which is how a report teaches people
        # to ignore it.
        ok = all(deploy.classify(m) == deploy.State.CLEAN for m in (managed, *overflow)) and all(
            deploy.mirror_ok(mirror, dest) for mirror in mirrors if mirror.parent.is_dir()
        )
        print(f"[{name}] {util.ok_label(ok)}")
        return

    for entry in (managed, *overflow):
        deploy.deploy(entry)
    for mirror in mirrors:
        deploy.ensure_mirror(name, mirror, dest, managed)


def _install_archive(c: Context, name: str, cfg: util.PackageConfig) -> None:  # noqa: C901
    if util.DRY_RUN:
        print(f"[{name}] {util.ok_label(_check_tool(name, cfg))}")
        return
    version = None
    if _check_tool(name, cfg):
        leave, version = _at_asked_version(c, name, cfg, cfg.get("download_url", ""), "download_url")
        if leave:
            return

    if not (download := cfg.get("download_url")):
        raise util.missing_fields(name, "download_url")
    version = version or _resolved(c, name, cfg, download, "download_url")
    url, checksum_url = _archive_urls(c, name, cfg, download, version)
    fresh = not any(receipts.exists(path) for path in receipts.paths(name, cfg))

    print(f"[{name}] installing...")
    # Downloaded to a file rather than piped into tar, because tar can only auto-detect an
    # archive's compression when it can seek: `curl | tar -x` fails outright on anything but the
    # gzip its old hardcoded -z assumed ("Archive is compressed. Use -J option"), while `tar -xf`
    # on the same bytes handles gzip, xz and bzip2 alike. Sniffing the URL suffix instead would
    # not work either — an upstream "latest" endpoint (telegram.org/dl/desktop/linux) carries no
    # extension at all and only reveals the format via redirect.
    with TemporaryDirectory(prefix="pulse-archive-") as tmp:
        tarball = Path(tmp) / "archive"
        c.run(f'curl -fsSL "{url}" -o {tarball}')
        if checksum_url:
            # Raised rather than reported: an archive failing it is not installed, the same
            # first-failure-aborts stance as `inv verify.all`.
            util.verify_sha256(c, name, tarball, PurePosixPath(urlparse(url).path).name, checksum_url)
        if bin_pick := cfg.get("bin_pick"):
            dest = Path.home() / ".local" / "bin" / bin_pick
            dest.parent.mkdir(parents=True, exist_ok=True)
            if cfg.get("bin_in_root"):
                # Binary sits at archive root with no subdirectory
                c.run(f"tar -x -f {tarball} -C {dest.parent} {bin_pick}")
            else:
                strip = cfg.get("strip_components", 1)
                c.run(
                    f"tar -x -f {tarball} --strip-components={strip} -C {dest.parent} "
                    f'--wildcards --wildcards-match-slash "*/{bin_pick}"'
                )
            c.run(f"chmod +x {dest}")
        else:
            if "install_dir" not in cfg or "extract_to" not in cfg:
                raise util.missing_fields(name, "install_dir", "extract_to")
            install_dir = Path(cfg["install_dir"]).expanduser()
            if install_dir.exists():
                shutil.rmtree(install_dir)
            extract_to = Path(cfg["extract_to"]).expanduser()
            strip = cfg.get("strip_components", 0)
            if strip:
                # Strip the versioned top-level dir and extract directly into install_dir.
                install_dir.mkdir(parents=True, exist_ok=True)
                c.run(f"tar -x -f {tarball} --strip-components={strip} --directory {install_dir}")
            else:
                c.run(f"tar -x -f {tarball} --directory {extract_to}")

    if symlinks := cfg.get("symlinks"):
        if "install_dir" not in cfg:
            raise util.missing_fields(name, "install_dir (symlinks are relative to it)")
        for lnk in symlinks:
            if util.ensure_symlink_path(Path(cfg["install_dir"]).expanduser() / lnk["src"], lnk["dst"]):
                print(f"[{name}] symlink: ~/.local/bin/{lnk['dst']}")

    _note(name, cfg, fresh=fresh)
    if version:
        versions.record(name, version)
    print(f"[{name}] installed")


_INSTALLERS = (
    (util.PackageMethod.SCRIPT, _install_script),
    (util.PackageMethod.BINARY, _install_binary),
    (util.PackageMethod.ARCHIVE, _install_archive),
    (util.PackageMethod.GIT_CLONE, _install_git_clone),
    (util.PackageMethod.WRAPPER_SCRIPT, _install_wrapper_script),
)


def _methods_here() -> tuple[tuple[util.PackageMethod, Callable[[Context, str, util.PackageConfig], None]], ...]:
    # The others download Linux programs; `inv deploy.all` writes the wrapper scripts on Windows.
    if util.current_platform() == util.Platform.WINDOWS:
        return ((util.PackageMethod.SCRIPT, _install_script), (util.PackageMethod.INSTALLER, _install_program))
    return _INSTALLERS


@task(help={"name": "Install this one package only"})
def install(c: Context, name: str | None = None):
    """Install tools that use official installer scripts, direct binary downloads, or archives.

    Each package's `config_files` are seeded right after it installs, the same as the apt and deb
    methods already did. Without this a declared config on an `archive` or `git-clone` package
    (`~/.config/wezterm/wezterm.lua`, `~/.p10k.zsh`) was never written during `inv setup` at all —
    it waited for a separate `inv deploy.all` that a fresh machine has no reason to run, while
    `inv verify.all`, at the end of this very phase, requires every declared destination to exist.
    """
    if util.current_platform() == util.Platform.WINDOWS:
        windows.adopt_user_path()
    for method, installer in _methods_here():
        for package, cfg in util.packages_by_method(method).items():
            if name in (None, package):
                installer(c, package, cfg)
                deploy.apply_config_files(package, cfg)


def optional_packages() -> dict[str, util.PackageConfig]:
    """What setup.toml declares for this platform and leaves off."""
    return {
        name: cfg
        for name, cfg in util.load_config()["packages"].items()
        if not cfg.get("enabled", True) and util.applies_here(name, cfg.get("platforms"))
    }


def _remember(name: str) -> None:
    """Turn `name` on in overrides.toml, this machine's own file, so that later runs keep it."""
    said = util.load_overrides().get(name)
    if said is False:
        raise Exit(f"[{name}] is off in {util.OVERRIDES_PATH}; change that line first")
    if said is None:
        old = util.OVERRIDES_PATH.read_text(encoding="utf-8") if util.OVERRIDES_PATH.is_file() else ""
        header = f"[packages.{name}]\n"
        # A table that is there already, for a `version`, can't be opened a second time.
        if header in old:
            new = old.replace(header, f"{header}enabled = true\n", 1)
        else:
            new = f"{old.rstrip()}\n\n{header}enabled = true\n".lstrip()
        util.OVERRIDES_PATH.parent.mkdir(parents=True, exist_ok=True)
        _ = util.OVERRIDES_PATH.write_text(new, encoding="utf-8", newline="\n")
        util.load_overrides.cache_clear()
        print(f"[{name}] on for this machine, in {util.OVERRIDES_PATH}")


APT_METHODS = (util.PackageMethod.APT, util.PackageMethod.APT_REPO)
DEB_METHODS = (util.PackageMethod.DEB_GITHUB, util.PackageMethod.DEB_URL)


def install_one(c: Context, name: str, method: util.PackageMethod) -> None:
    # A method without a choice of one package installs whatever else it finds missing too.
    if method == util.PackageMethod.SCOOP:
        scoop.install_packages(c, name=name)
        if name == versions.NODE:
            # Scoop brings fnm, and fnm the Node that this section is about.
            node.install(c)
    elif method == util.PackageMethod.WRAPPER_SCRIPT and util.current_platform() == util.Platform.WINDOWS:
        deploy.all_(c, name=name)
    elif method == util.PackageMethod.UV_TOOL:
        python.install_tools(c, name=name)
    elif method == util.PackageMethod.NVM:
        node.install(c)
    elif method == util.PackageMethod.APT:
        apt.install_base(c)
    elif method == util.PackageMethod.APT_REPO:
        apt.install_repos(c)
    elif method in DEB_METHODS:
        apt.install_debs(c)
    else:
        install(c, name=name)


@task
def list_optional(c: Context):
    """List the packages that are off by default, for `inv tools.enable`, and which are on here. Read-only."""
    on = util.enabled_packages()
    for name, cfg in sorted(optional_packages().items()):
        print(f"{name}{' (on here)' if name in on else ''}: {cfg.get('description', '').strip()}")


@task(help={"name": "The package, as `inv tools.list-optional` calls it"})
def enable(c: Context, name: str):
    """Turn an optional package on for this machine and install it."""
    if name not in optional_packages():
        raise Exit(f"[{name}] is not an optional package here; `inv tools.list-optional` has them all")
    if util.DRY_RUN:
        print(f"[{name}] would be turned on and installed")
        return
    _remember(name)
    cfg = util.enabled_packages().get(name)
    if cfg is None:
        raise Exit(f"[{name}] stays off: PULSE_EXCLUDE_TAGS excludes one of its tags")
    if "method" not in cfg:
        # A section of settings: there is nothing to install, and several tasks apply it.
        print(f"[{name}] turned on; `inv setup` applies it")
        return
    install_one(c, name, util.PackageMethod(cfg["method"]))


# Matches [packages.rust]'s CARGO_HOME in setup.toml. Only the registry (downloaded crate
# sources/index) is reclaimable cache — the sibling `bin/` under the same CARGO_HOME holds the
# actual cargo/rustc/clippy/rustfmt binaries and must not be touched.
_CARGO_REGISTRY = Path.home() / ".local/share/cargo/registry"
# Compressed .crate downloads — cheap to refetch, no local rebuild cost. The rest of registry/
# (extracted `src/`, the git/sparse `index/`) is slower to reconstruct, so it's left alone by the
# conservative variant.
_CARGO_REGISTRY_CACHE = _CARGO_REGISTRY / "cache"


def _du(c: Context, path: Path) -> str:
    result = c.run(f"du -sh {path}", hide=True, warn=True)
    return result.stdout.split()[0] if result.ok and result.stdout.split() else "0"


@task
def clean_cache(c: Context):
    """Remove cargo's compressed crate-download cache (~/.local/share/cargo/registry/cache), if
    rust is installed — conservative, leaves the extracted sources and index alone (slower to
    rebuild than a plain re-download). Opt-in, not part of `inv setup`/`tools.install` — see
    `inv clean.caches`. For a full wipe of the whole registry instead, see
    `tools.clean-cache-full`.
    """
    if not _CARGO_REGISTRY_CACHE.exists():
        print("[tools.clean-cache] cargo download cache not found — nothing to do")
        return
    if util.DRY_RUN:
        print(f"[tools.clean-cache] cargo download cache: {_du(c, _CARGO_REGISTRY_CACHE)}")
        return
    shutil.rmtree(_CARGO_REGISTRY_CACHE)
    print(f"[tools.clean-cache] removed {_CARGO_REGISTRY_CACHE}")


@task
def clean_cache_full(c: Context):
    """Remove cargo's entire registry cache (~/.local/share/cargo/registry) — compressed
    downloads, extracted sources, and index — if rust is installed. Safe any time — cargo
    re-fetches and re-syncs as needed; doesn't touch the installed rustc/cargo/clippy/rustfmt
    toolchain itself. Opt-in, not part of `inv setup`/`tools.install` — see
    `inv clean.all-full`.
    """
    if not _CARGO_REGISTRY.exists():
        print("[tools.clean-cache-full] cargo registry cache not found — nothing to do")
        return
    if util.DRY_RUN:
        print(f"[tools.clean-cache-full] cargo registry cache: {_du(c, _CARGO_REGISTRY)}")
        return
    shutil.rmtree(_CARGO_REGISTRY)
    print(f"[tools.clean-cache-full] removed {_CARGO_REGISTRY}")
