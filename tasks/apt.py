import os
import shutil
import subprocess
from enum import StrEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import unquote

from invoke import Context, Exit, task

from . import deploy, lock, receipts, util, versions

# Ubuntu system keys that legitimately live in trusted.gpg.d — everything else is old-style.
_SYSTEM_TRUSTED_D = frozenset(
    {
        "ubuntu-keyring-2012-cdimage.gpg",
        "ubuntu-keyring-2018-archive.gpg",
    }
)

_KEYRINGS_DIRS = [Path("/etc/apt/keyrings"), Path("/usr/share/keyrings")]

_APT_CONF = Path("/etc/apt/apt.conf.d/99-pulse")
_APT_CONF_CONTENT = 'DPkg::Progress-Fancy "false";\n'


# ---------------------------------------------------------------------------
# apt configuration
# ---------------------------------------------------------------------------


@task
def configure(c: Context):
    """Write /etc/apt/apt.conf.d/99-pulse: disable dpkg progress bars."""
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    util.require_apt()
    current = util.sudo_read(c, _APT_CONF) == _APT_CONF_CONTENT and util.readable_by_all(_APT_CONF)
    if util.DRY_RUN:
        print(f"[apt.configure] {util.ok_label(current)}")
        return
    if current:
        print("[apt.configure] already configured")
        return
    _APT_CONF.parent.mkdir(parents=True, exist_ok=True)
    util.sudo_write(c, _APT_CONF, _APT_CONF_CONTENT)
    print(f"[apt.configure] written → {_APT_CONF}")


# ---------------------------------------------------------------------------
# NVIDIA kernel lockstep
#
# unattended-upgrades installs a new kernel through the meta packages, but refuses any upgrade that
# removes a package — and moving the NVIDIA driver to the version a new kernel's prebuilt module
# needs removes the old kernel's module. So the kernel goes in and the module for it does not, and
# the next boot has no `nvidia` module: GNOME falls back to simpledrm at 640x480. Hit 2026-09-28 and
# again 2026-10-10. There is no u-u option permitting removals (checked in its source 2026-11-08),
# so the metas are blacklisted instead and a kernel arrives only with a manual `apt full-upgrade`,
# which does move the module. The cost, accepted by the user 2026-10-20: kernel security updates no
# longer install unattended. Symptom, diagnosis and the manual fix: docs/troubleshooting.md.
# ---------------------------------------------------------------------------

_KERNEL_LOCKSTEP_CONF = Path("/etc/apt/apt.conf.d/99-pulse-kernel-lockstep")
# u-u matches each entry with re.match, so the start is anchored and the `$` anchors the end.
_KERNEL_METAS = ("linux-generic", "linux-image-generic", "linux-headers-generic")
_KERNEL_LOCKSTEP_CONTENT = (
    "// Written by `inv apt.configure-kernel-lockstep` (power-user-linux-setup). The kernel meta\n"
    "// packages move only with a manual `apt full-upgrade`, so the NVIDIA module moves with them.\n"
    "Unattended-Upgrade::Package-Blacklist {\n"
    + "".join(f'    "{meta}(-hwe-[0-9.]+)?$";\n' for meta in _KERNEL_METAS)
    + "};\n"
)
_BOOT_VMLINUZ = Path("/boot/vmlinuz")


def installed_nvidia_drivers(dpkg_status: str) -> list[str]:
    """Installed package names from `dpkg-query -W -f '${db:Status-Abbrev} ${Package}\\n'` output.

    Pure, so it is testable without dpkg. `rc` lines — removed, config left behind — are not
    installed, and a machine accumulates one per retired driver branch.
    """
    return [line.split()[1] for line in dpkg_status.splitlines() if line.startswith("ii ") and len(line.split()) > 1]


def nvidia_drivers_here() -> list[str]:
    """The `nvidia-driver-*` packages installed on this machine; empty where there is no dpkg."""
    if not shutil.which("dpkg-query"):
        return []
    result = subprocess.run(
        ["dpkg-query", "-W", "-f=${db:Status-Abbrev} ${Package}\n", "nvidia-driver-*"],
        capture_output=True,
        text=True,
        check=False,  # exits 1 when no package matches the pattern, which is an answer
    )
    return installed_nvidia_drivers(result.stdout)


def boot_kernel(vmlinuz: Path = _BOOT_VMLINUZ) -> str | None:
    """The kernel version the next boot uses by default: what /boot/vmlinuz links to on Ubuntu,
    which the kernel packages point at the newest installed kernel. None if it is not such a link."""
    try:
        name = vmlinuz.readlink().name
    except OSError:
        return None
    return name.removeprefix("vmlinuz-") if name.startswith("vmlinuz-") else None


def nvidia_module_version(kernel: str) -> str | None:
    """The `nvidia` module version installed for `kernel`, or None if that kernel has none."""
    result = subprocess.run(
        ["modinfo", "-k", kernel, "-F", "version", "nvidia"], capture_output=True, text=True, check=False
    )
    return (result.stdout.strip() or None) if result.returncode == 0 else None


@task
def configure_kernel_lockstep(c: Context):
    """Stop unattended-upgrades installing a kernel the NVIDIA module can't follow. Idempotent.

    Writes /etc/apt/apt.conf.d/99-pulse-kernel-lockstep, blacklisting the kernel meta packages in
    unattended-upgrades, only on a machine with an `nvidia-driver-*` package installed — and removes
    it again from one that no longer has one. Kernels then arrive with `sudo apt full-upgrade`.
    """
    util.require_apt()
    drivers = nvidia_drivers_here()
    present = _KERNEL_LOCKSTEP_CONF.exists()
    if not drivers:
        if util.DRY_RUN:
            print(f"[kernel-lockstep] no NVIDIA driver: {'MISSING  (stale drop-in to remove)' if present else 'ok'}")
        elif present:
            util.ensure_sudo()
            c.run(f"{util.SUDO} rm -f {_KERNEL_LOCKSTEP_CONF}")
            print(f"[kernel-lockstep] no NVIDIA driver installed — removed {_KERNEL_LOCKSTEP_CONF}")
        else:
            print("[kernel-lockstep] no NVIDIA driver installed — nothing to do")
        return
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    current = util.sudo_read(c, _KERNEL_LOCKSTEP_CONF) == _KERNEL_LOCKSTEP_CONTENT and util.readable_by_all(
        _KERNEL_LOCKSTEP_CONF
    )
    if util.DRY_RUN:
        print(f"[kernel-lockstep] {', '.join(drivers)}: {util.ok_label(current)}")
        return
    if current:
        print("[kernel-lockstep] already configured")
        return
    util.sudo_write(c, _KERNEL_LOCKSTEP_CONF, _KERNEL_LOCKSTEP_CONTENT)
    print(f"[kernel-lockstep] written → {_KERNEL_LOCKSTEP_CONF} (for {', '.join(drivers)})")
    print("[kernel-lockstep] kernels now arrive only with `sudo apt full-upgrade` — run it regularly")


# ---------------------------------------------------------------------------
# Package failures: tolerated per package, reported once, still fatal
#
# A single unavailable package used to end a whole run at the first `apt-get install` that
# returned non-zero, leaving every later package uninstalled — and the shape is not specific to
# any one release: a package pulled from the archive, a mirror serving a partial index, or a typo
# in setup.toml all look the same from here. The opposite reflex, `warn=True` everywhere, is worse:
# it hides real failures behind output nobody reads to the end.
#
# So failures are collected rather than raised, every installable package still gets installed, and
# _report_failures() raises once at the end of the task with the whole list. The run fails — just
# after doing all the work it could, and saying exactly what it could not do.
# ---------------------------------------------------------------------------

# name of the setup.toml section -> what could not be installed for it
Failures = dict[str, list[str]]


def _install_batch(c: Context, name: str, packages: list[str]) -> list[str]:
    """Install `packages` in one apt call, and return the ones that could not be installed.

    The retry is not redundant work: `apt-get install` resolves the whole command line before it
    installs anything, so one unavailable name means *none* of its batch-mates were installed
    either. Only by asking for them one at a time does the archive say which package was actually
    the problem — and the siblings get installed instead of being lost to it.
    """
    if c.run(util.apt_command(f"install -y {' '.join(packages)}"), warn=True).ok:
        return []
    if len(packages) == 1:
        print(f"[{name}] FAILED: {packages[0]}")
        return list(packages)
    print(f"[{name}] batch install failed — retrying {len(packages)} package(s) individually")
    failed: list[str] = []
    for pkg in packages:
        if c.run(util.apt_command(f"install -y {pkg}"), warn=True).ok:
            continue
        print(f"[{name}] FAILED: {pkg}")
        failed.append(pkg)
    return failed


def _report_failures(label: str, failed: Failures) -> None:
    """Raise once with everything that could not be installed, or return quietly if nothing did."""
    if not failed:
        return
    total = sum(len(pkgs) for pkgs in failed.values())
    lines = [f"  [{name}] {', '.join(pkgs)}" for name, pkgs in sorted(failed.items())]
    raise Exit(
        f"[{label}] {total} package(s) could not be installed — everything else was:\n" + "\n".join(lines),
        code=1,
    )


# ---------------------------------------------------------------------------
# apt (base packages)
# ---------------------------------------------------------------------------


def _install_apt_package(c: Context, name: str, cfg: util.PackageConfig) -> list[str]:
    packages = util.apt_packages(name, cfg)
    if util.DRY_RUN:
        parts = [f"{p}:{util.ok_label(util.apt_installed(p))}" for p in packages]
        print(f"[{name}] {',  '.join(parts)}")
        return []
    missing = [p for p in packages if not util.apt_installed(p)]
    failed: list[str] = []
    if missing:
        print(f"[{name}] installing: {', '.join(missing)}")
        failed = _install_batch(c, name, missing)
        _ = receipts.take(name, cfg, [f"apt:{p}" for p in missing if p not in failed])
    else:
        print(f"[{name}] already installed")
    for sym in cfg.get("symlinks", []):
        if util.ensure_symlink(sym["src"], sym["dst"]):
            print(f"[{name}] symlink: {sym['dst']} -> {sym['src']}")
    deploy.apply_config_files(name, cfg)
    return failed


@task
def install_base(c: Context):
    """Install base apt packages from config."""
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    util.require_apt()
    pkgs = util.packages_by_method(util.PackageMethod.APT)
    if util.DRY_RUN:
        for name, cfg in pkgs.items():
            _install_apt_package(c, name, cfg)
        return
    needs_update = any(not util.apt_installed(p) for name, cfg in pkgs.items() for p in util.apt_packages(name, cfg))
    if needs_update:
        c.run(util.apt_command("update"))
    failed: Failures = {}
    for name, cfg in pkgs.items():
        if pkg_failed := _install_apt_package(c, name, cfg):
            failed[name] = pkg_failed
    _report_failures("apt.install-base", failed)


# ---------------------------------------------------------------------------
# apt-repo (external repos)
# ---------------------------------------------------------------------------


def _install_key(c: Context, url: str, gpg: Path, *, warn: bool = False) -> bool:
    """Fetch an armored signing key and write it dearmored to `gpg`. Returns whether it worked.

    Fetched to a file as this user, then one lone sudo, never `curl … | sudo gpg`: a pipeline makes
    bash fork, and a forked sudo misses the credential cache in any run without a terminal — see
    util.sudo_write. `--batch --yes` because refresh_keys overwrites an existing key, and gpg's
    "overwrite?" question has nobody to answer it.
    """
    with TemporaryDirectory(prefix="pulse-key-") as tmp:
        armored = Path(tmp) / "armored"
        if not c.run(f"curl -fsSL {url} -o {armored}", warn=warn).ok:
            return False
        return c.run(f"{util.SUDO} gpg --batch --yes --dearmor -o {gpg} {armored}", warn=warn).ok


def _register_repo(c: Context, name: str, cfg: util.PackageConfig, codename: str) -> tuple[bool, bool]:
    """Write GPG key and sources entry. Returns (apt update needed, registration succeeded).

    The two are separate answers and conflating them was the bug: a repo that failed to register
    and one that was already registered both need no `apt update`, but only the first means its
    packages have nowhere to come from.
    """
    if "gpg_path" not in cfg or "gpg_url" not in cfg or "sources_path" not in cfg or "sources_entry" not in cfg:
        raise util.missing_fields(name, "gpg_path", "gpg_url", "sources_path", "sources_entry")
    gpg = Path(cfg["gpg_path"])
    sources = Path(cfg["sources_path"])
    needs_update = False

    if not gpg.exists():
        if not _install_key(c, cfg["gpg_url"], gpg, warn=True):
            print(f"[{name}] FAILED: GPG key fetch — repo not registered")
            return needs_update, False
        needs_update = True

    entry = cfg["sources_entry"].format(gpg_path=gpg, codename=codename)
    if not sources.exists() or sources.read_text(encoding="utf-8").strip() != entry.strip():
        if not util.sudo_write(c, sources, entry + "\n", warn=True):
            print(f"[{name}] FAILED: sources file write — repo not registered")
            return needs_update, False
        needs_update = True

    return needs_update, True


def _install_repo_packages(c: Context, name: str, cfg: util.PackageConfig) -> list[str]:
    missing = [p for p in util.apt_packages(name, cfg) if not util.apt_installed(p)]
    failed: list[str] = []
    if missing:
        print(f"[{name}] installing: {', '.join(missing)}")
        failed = _install_batch(c, name, missing)
        _ = receipts.take(name, cfg, [f"apt:{p}" for p in missing if p not in failed])
    else:
        print(f"[{name}] already installed")
    if post_install := cfg.get("post_install"):
        c.run(post_install, warn=True)
    return failed


def _status_repo(name: str, cfg: util.PackageConfig) -> None:
    if "gpg_path" not in cfg or "sources_path" not in cfg:
        raise util.missing_fields(name, "gpg_path", "sources_path")
    gpg = Path(cfg["gpg_path"])
    sources = Path(cfg["sources_path"])
    repo_ok = gpg.exists() and sources.exists()
    packages = util.apt_packages(name, cfg)
    pkg_parts = [f"{p}:{util.ok_label(util.apt_installed(p))}" for p in packages]
    print(f"[{name}] repo:{util.ok_label(repo_ok)}  {',  '.join(pkg_parts)}")


@task
def install_repos(c: Context):
    """Set up external apt repos and install their packages."""
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    util.require_apt()
    pkgs = util.packages_by_method(util.PackageMethod.APT_REPO)

    if util.DRY_RUN:
        for name, cfg in pkgs.items():
            _status_repo(name, cfg)
        return

    # lsb_release (package lsb-release) and gpg (package gnupg) aren't guaranteed present on a
    # fresh/minimal install, and this runs before apt.install_base — which is where setup.toml's other
    # apt packages get installed — ever gets a chance to. Not declared as [packages.*] entries for
    # that reason: they wouldn't install in time to help here anyway, so they're ensured directly.
    # gnupg matters because _register_repo() below pipes each repo's signing key through
    # `gpg --dearmor`; without it that fails silently (caught by warn=True) and apt falls back to
    # whatever stale version, if any, ships in Ubuntu's own repos. `apt update` first since a
    # minimal/container base image (or one that's had /var/lib/apt/lists cleaned in an earlier
    # Docker layer) may have no package index at all yet — `apt install` would 404 on "Unable to
    # locate package" otherwise.
    missing_prereqs = [
        pkg for pkg, cmd in [("lsb-release", "lsb_release"), ("gnupg", "gpg")] if not util.command_exists(cmd)
    ]
    if missing_prereqs:
        c.run(util.apt_command("update"))
        c.run(util.apt_command(f"install -y {' '.join(missing_prereqs)}"))
    codename = c.run("lsb_release -cs", hide=True).stdout.strip()

    # Phase 1: register all repos, then one apt update.
    needs_update = False
    failed: Failures = {}
    registered: list[tuple[str, util.PackageConfig]] = []
    for name, cfg in pkgs.items():
        update, ok = _register_repo(c, name, cfg, codename)
        needs_update |= update
        if ok:
            registered.append((name, cfg))
        elif unavailable := [p for p in util.apt_packages(name, cfg) if not util.apt_installed(p)]:
            # Nothing to install from: phase 2 would only ask apt for a package no source provides.
            failed[name] = unavailable
    if needs_update:
        c.run(util.apt_command("update"), warn=True)

    # Phase 2: install packages from the repos that registered.
    for name, cfg in registered:
        if pkg_failed := _install_repo_packages(c, name, cfg):
            failed[name] = pkg_failed

    _report_failures("apt.install-repos", failed)


# ---------------------------------------------------------------------------
# deb-github / deb-url
# ---------------------------------------------------------------------------


class DebOutcome(StrEnum):
    """What became of one `dpkg -i`, and only the last of the three is a failure.

    The distinction is the whole reason install_debs can report failures at all. `dpkg -i` exits
    non-zero for a .deb whose dependencies are not on the system yet, which the closing
    `apt-get install -f -y` repairs — so that exit code is not evidence and UNCONFIGURED is a normal
    intermediate state. A download that 404s or an archive with no .deb in it is repaired by
    nothing.
    """

    INSTALLED = "installed"
    UNCONFIGURED = "unconfigured"
    FAILED = "failed"


def tag_from_release_url(url: str) -> str | None:
    """The version named by a `…/releases/tag/<tag>` URL, less one leading `v`, or None.

    None covers the case that is not an error to curl: a repo with no releases redirects
    `/releases/latest` to `/releases` with a 200, so the final URL is the only thing that says
    nothing was resolved. The `v` is dropped because `tag_prefix` puts it back when downloading.
    """
    _, found, tag = url.strip().partition("/releases/tag/")
    if not found or not tag:
        return None
    return unquote(tag).removeprefix("v")


def _resolve_version(c: Context, name: str, cfg: util.PackageConfig) -> str | None:
    """Return the version/tag string for a deb-github package, or None on failure.

    Reads the tag off where github.com's `/releases/latest` redirects, not from api.github.com.
    The API is unauthenticated here, so it allows 60 requests an hour per IP, and a shared CI runner
    or a corporate NAT can use that up before this runs. The first weekly `stable` promotion failed
    on exactly that, 2026-09-29, for two packages at once. The web redirect is not subject to that
    limit and needs no token; it is what GitHub's own runner-images build scripts use.
    """
    if versions.asked(name) is None and "tag" in cfg:
        return cfg["tag"]
    if wanted := versions.chosen(name):
        # tag_prefix is added back when downloading.
        prefix = cfg.get("tag_prefix", "v")
        return wanted.removeprefix(prefix) if prefix else wanted
    return newest_release(c, name, cfg)


def newest_release(c: Context, name: str, cfg: util.PackageConfig) -> str | None:
    """The version of a repo's newest GitHub release, or None on failure, with the reason printed."""
    if "repo" not in cfg:
        raise util.missing_fields(name, "repo")
    result = c.run(
        # The null device by its name on this system, and double quotes, which cmd.exe reads too.
        f'curl -fsSLI --retry 3 -o {os.devnull} -w "%{{url_effective}}" '
        f"https://github.com/{cfg['repo']}/releases/latest",
        hide=True,
        warn=True,
    )
    version = tag_from_release_url(result.stdout) if result.ok else None
    if not version:
        # Say why. The previous version hid curl's stderr and printed only "could not fetch", which
        # left a rate limit, a typo'd repo and a repo with no releases looking identical.
        reason = result.stderr.strip() if not result.ok else f"no release tag in {result.stdout.strip()!r}"
        print(f"[{name}] WARNING: could not resolve the latest release ({reason or 'no output'}) — skipping")
        return None
    return version


def _dpkg_install(c: Context, name: str, cfg: util.PackageConfig, version: str) -> DebOutcome:
    """Download and dpkg-install a deb-github asset.

    Some projects (e.g. flameshot's CI artifacts) publish the .deb wrapped in a .zip rather than
    as a bare asset — unzip to a scratch dir and install whatever .deb is inside.

    Every FAILED return here is a download or archive problem, which is why they can be reported as
    failures without waiting for `apt-get install -f`: see DebOutcome.
    """
    if "repo" not in cfg or "asset" not in cfg:
        raise util.missing_fields(name, "repo", "asset")
    tag_prefix = cfg.get("tag_prefix", "v")
    asset = cfg["asset"].format(version=version)
    downloaded = f"/tmp/{asset}"
    result = c.run(
        f"curl -fsSL https://github.com/{cfg['repo']}/releases/download/{tag_prefix}{version}/{asset} -o {downloaded}",
        warn=True,
    )
    if not result.ok:
        print(f"[{name}] FAILED: download of {asset}")
        return DebOutcome.FAILED
    if checksum_url := cfg.get("checksum_url"):
        try:
            util.verify_sha256(c, name, Path(downloaded), asset, checksum_url.format(version=version))
        except RuntimeError as err:
            # Reported and skipped like a failed download, not raised: one bad .deb is one package.
            print(f"[{name}] FAILED: {str(err).removeprefix(f'[{name}] ')}")
            c.run(f"rm -f {downloaded}", warn=True)
            return DebOutcome.FAILED

    if downloaded.endswith(".zip"):
        extract_dir = f"/tmp/{name}-deb-extract"
        c.run(f"rm -rf {extract_dir} && mkdir -p {extract_dir}", warn=True)
        if not c.run(f"unzip -oq {downloaded} -d {extract_dir}", warn=True).ok:
            print(f"[{name}] FAILED: could not unzip {asset}")
            c.run(f"rm -rf {downloaded} {extract_dir}", warn=True)
            return DebOutcome.FAILED
        deb_result = c.run(f"find {extract_dir} -name '*.deb' | head -1", hide=True, warn=True)
        deb = deb_result.stdout.strip()
        if not deb:
            print(f"[{name}] FAILED: no .deb inside {asset}")
            c.run(f"rm -rf {downloaded} {extract_dir}", warn=True)
            return DebOutcome.FAILED
        accepted = c.run(util.dpkg_command(f"-i {deb}"), warn=True).ok
        c.run(f"rm -rf {downloaded} {extract_dir}", warn=True)
    else:
        accepted = c.run(util.dpkg_command(f"-i {downloaded}"), warn=True).ok
        c.run(f"rm -f {downloaded}", warn=True)
    return DebOutcome.INSTALLED if accepted else DebOutcome.UNCONFIGURED


def _dpkg_install_and_report(
    c: Context, name: str, cfg: util.PackageConfig, version: str, verb: str, past_verb: str
) -> str | None:
    """Download+dpkg-install `version` and print a "<verb>..."/"<past_verb>" pair around it —
    shared by the first-install path (installing/installed) and upgrade_debs() (upgrading/upgraded).

    Returns a one-line reason when the package cannot be installed at all, for the caller's failure
    summary, and None otherwise — including for UNCONFIGURED, which is not a failure.
    """
    tag_prefix = cfg.get("tag_prefix", "v")
    print(f"[{name}] {verb} {tag_prefix}{version}...")
    outcome = _dpkg_install(c, name, cfg, version)
    if outcome is DebOutcome.INSTALLED:
        print(f"[{name}] {past_verb} {tag_prefix}{version}")
        return None
    if outcome is DebOutcome.UNCONFIGURED:
        # Previously this printed nothing at all, so a package dpkg had left unconfigured was
        # indistinguishable in the log from one that was never reached.
        print(f"[{name}] {tag_prefix}{version} unconfigured — deferred to `apt-get install -f`")
        return None
    # And this line used to print for a 404 too, promising a repair that cannot apply: `-f` fixes a
    # package dpkg has, and a download that failed left dpkg nothing to fix.
    return f"could not fetch {tag_prefix}{version}"


def _note_deb(name: str, cfg: util.PackageConfig, *, fresh: bool) -> None:
    """A receipt for a .deb dpkg took. One it left unconfigured has no command yet and gets none."""
    if fresh and util.command_exists(cfg.get("check_cmd", name)):
        _ = receipts.take(name, cfg)


def _install_github_deb(c: Context, name: str, cfg: util.PackageConfig) -> str | None:
    if util.DRY_RUN:
        ok = util.command_exists(cfg.get("check_cmd", name))
        print(f"[{name}] {util.ok_label(ok)}")
        return None

    failure: str | None = None
    present = util.command_exists(cfg.get("check_cmd", name))
    if present and versions.asked(name) is None:
        print(f"[{name}] already installed")
    else:
        version = _resolve_version(c, name, cfg)
        if version is None:
            return "could not resolve the latest release"
        if present and versions.recorded(name) == version:
            print(f"[{name}] already at {version}")
        else:
            failure = _dpkg_install_and_report(c, name, cfg, version, "installing", "installed")
            if failure is None:
                versions.record(name, version)
                _note_deb(name, cfg, fresh=not present)

    deploy.apply_config_files(name, cfg)
    return failure


def _report_deb_result(name: str, accepted: bool) -> None:
    """Say what dpkg did — including the unconfigured case, which used to print nothing.

    Not a failure: see _dpkg_install's docstring for why the `apt-get install -f -y` at the end of
    install_debs() is the thing that decides.
    """
    print(f"[{name}] installed" if accepted else f"[{name}] unconfigured — deferred to `apt-get install -f`")


def _install_manual_deb(c: Context, name: str, page: str) -> None:
    """Ask for the path to a hand-downloaded .deb — but only where someone can answer.

    The three `download_page` packages are the ones with no scriptable URL at all (Citrix), so a
    prompt is the whole mechanism rather than a fallback. What it must not do is prompt where
    nobody is sitting: this is the repo's "nothing run through invoke may wait for typed input"
    invariant, and it is the one read that is Python's own rather than a child process's — which is
    how it survived the pass that fixed every `c.run` case (contributing/interactive-input.md). In a
    container bake or an unattended `inv wsl.install` the old `input()` raised EOFError with stdin
    closed and blocked forever with stdin an open pipe, the second being indistinguishable from a
    slow download.
    """
    if not util.interactive():
        print(f"[{name}] skipped — needs a .deb fetched by hand from {page}")
        print(f"[{name}] next: re-run this task from a terminal, or install that .deb yourself")
        return
    print(f"\n[{name}] Manual download required.")
    print(f"  Download the .deb from: {page}")
    # prompt_text over a bare input(): it carries the same non-interactive gate, so the skip above
    # decides the message rather than being the only thing standing between an unattended run and a
    # hang. The "" default is what keeps Enter meaning skip — without it the helper re-prompts on an
    # empty answer.
    path = (util.prompt_text("  Path to downloaded .deb (or Enter to skip):", default="")).strip()
    if not path:
        print(f"[{name}] skipped")
        return
    _report_deb_result(name, c.run(util.dpkg_command(f"-i {path}"), warn=True).ok)


def _url_version(c: Context, name: str, cfg: util.PackageConfig) -> str | None:
    """What goes into a deb-url's `{version}`: the override's or the lock's, else what `version_cmd` prints, or
    None where that failed."""
    if wanted := versions.chosen(name):
        return wanted
    if "version_cmd" not in cfg:
        raise util.missing_fields(name, "version_cmd")
    result = c.run(cfg["version_cmd"], hide=True, warn=True)
    if not result.ok:
        print(f"[{name}] FAILED: version_cmd — cannot build the download URL")
        return None
    return result.stdout.strip()


def _install_deb_url(c: Context, name: str, cfg: util.PackageConfig) -> str | None:
    if util.DRY_RUN:
        ok = util.command_exists(cfg.get("check_cmd", name))
        print(f"[{name}] {util.ok_label(ok)}")
        return None
    present = util.command_exists(cfg.get("check_cmd", name))
    if present and versions.asked(name) is None:
        print(f"[{name}] already installed")
        return None
    url = cfg.get("url", "")
    if not url:
        page = cfg.get("download_page", "")
        if not page:
            # A declaration that can never install anything, so it is a failure rather than a skip
            # — unlike the manual-download branch below, which is a package the run deliberately
            # left alone.
            print(f"[{name}] FAILED: neither url nor download_page is set")
            return "no url or download_page in setup.toml"
        _install_manual_deb(c, name, page)
        return None
    version = None
    if "{version}" in url:
        version = _url_version(c, name, cfg)
        if version is None:
            return "version_cmd failed, so the download URL could not be built"
        if present and versions.recorded(name) == version:
            print(f"[{name}] already at {version}")
            return None
        url = url.format(version=version)
    print(f"[{name}] installing...")
    deb = f"/tmp/{name}.deb"
    if not c.run(f'curl -fsSL "{url}" -o {deb}', warn=True).ok:
        print(f"[{name}] FAILED: download from {url}")
        c.run(f"rm -f {deb}", warn=True)
        return "download failed"
    accepted = c.run(util.dpkg_command(f"-i {deb}"), warn=True).ok
    # Unconditional, unlike the `&& rm` this replaced: a dpkg failure used to leave the .deb in
    # /tmp, where the next run neither reuses nor cleans it.
    c.run(f"rm -f {deb}", warn=True)
    _report_deb_result(name, accepted)
    _note_deb(name, cfg, fresh=not present)
    if version:
        versions.record(name, version)
    return None


def _cache_size_report(c: Context, label: str) -> None:
    result = c.run("du -sh /var/cache/apt/archives", hide=True, warn=True)
    size = result.stdout.split()[0] if result.ok and result.stdout.split() else "0"
    print(f"[{label}] archive cache: {size}")


@task
def clean_cache(c: Context):
    """Remove apt's downloaded .deb cache for packages no longer available at their cached
    version (`apt-get autoclean`) — conservative, keeps .debs for currently-installed versions
    cached for reinstall. Opt-in, not part of `inv setup`/`apt.install-base` — see `inv clean.caches`.
    For a full wipe of /var/cache/apt/archives instead, see `apt.clean-cache-full`.
    """
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    util.require_apt()
    if util.DRY_RUN:
        _cache_size_report(c, "apt.clean-cache")
        return
    c.run(util.apt_command("autoclean"))
    print("[apt.clean-cache] obsolete entries removed from /var/cache/apt/archives")


@task
def clean_cache_full(c: Context):
    """Remove apt's entire downloaded .deb cache (/var/cache/apt/archives), including .debs for
    currently-installed packages — apt just re-downloads them if reinstalled. Opt-in, not part of
    `inv setup`/`apt.install-base` — see `inv clean.all-full`.
    """
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    util.require_apt()
    if util.DRY_RUN:
        _cache_size_report(c, "apt.clean-cache-full")
        return
    c.run(util.apt_command("clean"))
    print("[apt.clean-cache-full] /var/cache/apt/archives cleared")


@task
def install_debs(c: Context):
    """Install packages sourced from GitHub releases or direct deb URLs.

    Fails the run when a package could not be fetched at all, the same way install_base does — a
    run where every download 404'd used to exit 0 having installed nothing.

    What made that look unanswerable is that `dpkg -i`'s exit code genuinely is not evidence here:
    it goes non-zero for a package whose dependencies are not in place yet, and the closing
    `apt-get install -f -y` is what repairs exactly that. But only that one outcome is ambiguous.
    A release lookup that returned nothing, a 404, an archive with no .deb in it — none of those
    leave dpkg anything to repair, so they can be reported without waiting for the `-f` pass and
    without a second existence sweep duplicating `verify.all`. See DebOutcome.

    What is still not covered, deliberately: a package that downloaded fine, dpkg left
    unconfigured, and `-f` then failed to repair. That one needs the check_cmd sweep `verify.all`
    already performs one phase later, and duplicating it here would buy a slightly earlier failure
    for a second copy of the same list.
    """
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    util.require_apt()
    failed: Failures = {}
    for name, cfg in util.packages_by_method(util.PackageMethod.DEB_GITHUB).items():
        if reason := _install_github_deb(c, name, cfg):
            failed[name] = [reason]
    for name, cfg in util.packages_by_method(util.PackageMethod.DEB_URL).items():
        if reason := _install_deb_url(c, name, cfg):
            failed[name] = [reason]

    # Both loops above install via plain `dpkg -i`, which doesn't resolve dependencies — a .deb
    # needing a package not already on the system (e.g. google-chrome-stable needing
    # fonts-liberation/libasound2/libnspr4/libnss3, unremarkable on an aged daily-driver machine but
    # missing on a fresh install) leaves dpkg with that package "unconfigured" instead of actually
    # installed. `apt-get install -f` resolves and installs whatever's currently missing for any
    # package dpkg left in that state; cheap no-op if nothing broke.
    #
    # Its own exit code, unlike dpkg's, is evidence: this is the repair, so nothing comes after it
    # to make a failure here provisional.
    if not util.DRY_RUN and not c.run(util.apt_command("install -f -y"), warn=True).ok:
        failed["apt-get install -f"] = ["could not repair the packages dpkg left unconfigured"]

    _report_failures("apt.install-debs", failed)


@task
def uninstall(c: Context, name: str):
    """Purge the apt packages declared for a setup.toml section (any method), e.g. inv apt.uninstall citrix-workspace.

    Also removes any `cleanup_paths` declared on the section — leftover files/dirs that aren't
    dpkg-owned (vendor installers under /opt, stale logs, orphaned dconf locks, etc.) and so
    survive a plain `apt purge`.
    """
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    cfg = util.load_config()["packages"].get(name)
    if not cfg:
        print(f"[apt.uninstall] no such section: {name}")
        return
    packages = util.apt_packages(name, cfg)
    installed = [p for p in packages if util.apt_installed(p)]
    cleanup_paths = [Path(p).expanduser() for p in cfg.get("cleanup_paths", [])]

    if util.DRY_RUN:
        print(f"[{name}] would purge: {', '.join(installed)}" if installed else f"[{name}] not installed")
        for path in cleanup_paths:
            # lexists / is_symlink: a broken symlink still needs removing but path.exists() follows
            # the link and reports False for it, which would silently skip it here.
            present = path.exists() or path.is_symlink()
            print(f"[{name}] {'would remove' if present else 'clean'}: {path}")
        return

    if installed:
        c.run(util.apt_command(f"purge -y {' '.join(installed)}"))
        c.run(util.apt_command("autoremove -y"), warn=True)
        print(f"[{name}] purged: {', '.join(installed)}")
    else:
        print(f"[{name}] not installed")

    dconf_touched = False
    for path in cleanup_paths:
        if not (path.exists() or path.is_symlink()):
            continue
        c.run(f"{util.SUDO} rm -rf {path}")
        print(f"[{name}] removed: {path}")
        dconf_touched |= path.is_relative_to("/etc/dconf")
    if dconf_touched:
        c.run(f"{util.SUDO} dconf update", warn=True)
        print(f"[{name}] dconf database recompiled")


@task
def upgrade_debs(c: Context):
    """Upgrade all deb-github packages to their latest versions (re-downloads and reinstalls each), and
    write what they are at now into this machine's setup.lock.

    Reports the same failures install_debs does, for the same reason — an upgrade sweep where every
    download 404'd is worth more than a zero exit.
    """
    failed: Failures = {}
    for name, cfg in util.packages_by_method(util.PackageMethod.DEB_GITHUB).items():
        # Not _resolve_version: that one stays at the lock, and moving past it is what this is for.
        held = versions.asked(name) or cfg.get("tag")
        version = _resolve_version(c, name, cfg) if held else newest_release(c, name, cfg)
        if version is None:
            failed[name] = ["could not resolve the latest release"]
            continue
        if reason := _dpkg_install_and_report(c, name, cfg, version, "upgrading to", "upgraded to"):
            failed[name] = [reason]
        else:
            versions.record(name, version)
            if not held:
                lock.put({name: version})
    _report_failures("apt.upgrade-debs", failed)


@task
def refresh_keys(c: Context):
    """Re-download GPG keys for all enabled apt-repo sources."""
    util.ensure_sudo()  # standalone-safe: no sudo call inside c.run may prompt
    for name, cfg in util.packages_by_method(util.PackageMethod.APT_REPO).items():
        if "gpg_path" not in cfg or "gpg_url" not in cfg:
            raise util.missing_fields(name, "gpg_path", "gpg_url")
        gpg = Path(cfg["gpg_path"])
        _install_key(c, cfg["gpg_url"], gpg)
        print(f"[{name}] key refreshed → {gpg}")


def _report_stale_backup(c: Context, f: Path, label: str) -> None:
    if util.DRY_RUN:
        print(f"[apt/keys] {label}/{f.name}: stale backup")
    else:
        c.run(f"{util.SUDO} rm {f}", hide=True)
        print(f"[apt/keys] {label}/{f.name}: removed stale backup")


def _audit_trusted_gpg(c: Context) -> bool:
    """trusted.gpg must be empty; any key here implicitly trusts ALL repos (no signed-by
    scoping). Returns True if clean."""
    trusted = Path("/etc/apt/trusted.gpg")
    if not (trusted.exists() and trusted.stat().st_size > 0):
        print("[apt/keys] trusted.gpg: empty ✓")
        return True
    result = c.run(
        f"gpg --no-default-keyring --keyring {trusted} --list-keys 2>/dev/null",
        hide=True,
        warn=True,
    )
    count = len([line for line in result.stdout.splitlines() if line.startswith("pub ")])
    if util.DRY_RUN:
        print(f"[apt/keys] trusted.gpg: {count} key(s) present — should be empty (trusts all repos)")
    else:
        c.run(f"{util.SUDO} truncate -s 0 {trusted}", hide=True)
        print(f"[apt/keys] trusted.gpg: cleared {count} legacy key(s)")
    return False


def _audit_trusted_gpg_d(c: Context) -> bool:
    """Ubuntu system keys are expected; anything else is old-style (not signed-by). Returns True
    if clean."""
    trusted_d = Path("/etc/apt/trusted.gpg.d")
    if not trusted_d.exists():
        return True
    clean = True
    for f in sorted(trusted_d.iterdir()):
        if f.name.endswith("~"):
            clean = False
            _report_stale_backup(c, f, "trusted.gpg.d")
        elif f.name not in _SYSTEM_TRUSTED_D:
            clean = False
            print(f"[apt/keys] trusted.gpg.d/{f.name}: old-style key (not signed-by) — check if repo still active")
    return clean


def _audit_keyrings(c: Context) -> bool:
    """Check for ~ backup files (safe to remove) in the modern keyrings dirs. Returns True if clean."""
    clean = True
    for keyrings_dir in _KEYRINGS_DIRS:
        if not keyrings_dir.exists():
            continue
        for f in sorted(keyrings_dir.iterdir()):
            if f.name.endswith("~"):
                clean = False
                _report_stale_backup(c, f, keyrings_dir.name)
    return clean


@task
def audit_keys(c: Context):
    """Audit apt key hygiene — report legacy keys, old-style trust, stale backups.

    Safe fixes (clear trusted.gpg, remove ~ backups) run automatically in live mode.
    Old-style trusted.gpg.d entries are reported only — they need manual review.
    """
    trusted_gpg_clean = _audit_trusted_gpg(c)
    trusted_gpg_d_clean = _audit_trusted_gpg_d(c)
    keyrings_clean = _audit_keyrings(c)

    if trusted_gpg_clean and trusted_gpg_d_clean and keyrings_clean:
        print("[apt/keys] all key locations clean ✓")
