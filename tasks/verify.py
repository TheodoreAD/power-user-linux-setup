from pathlib import Path

from invoke import Context, task

from . import apt, deploy, util

# Hard ceiling on any single check, via coreutils `timeout` — not a fallback/retry, just a bound
# on the one attempt. Necessary in practice, not just in theory: auditing this task against a real
# machine hung the whole session when it hit `nyancat --version` — nyancat ignores unrecognized
# flags and just runs its terminal animation forever instead of exiting. Without this, one
# badly-behaved package could hang `inv setup` (and, demonstrated live, the machine it runs on)
# indefinitely. A `verify_cmd` override doesn't need to repeat `timeout` itself; it's applied here
# uniformly to every 'cmd' check regardless of source.
_TIMEOUT_SECS = 15

# Methods that install a straightforwardly invocable command, verified by convention as
# `<check_cmd or table-key> --version` unless overridden.
_INVOKABLE = {
    util.PackageMethod.APT,
    util.PackageMethod.APT_REPO,
    util.PackageMethod.DEB_GITHUB,
    util.PackageMethod.DEB_URL,
    util.PackageMethod.UV_TOOL,
    util.PackageMethod.BINARY,
    util.PackageMethod.NVM,
    util.PackageMethod.SCOOP,
    util.PackageMethod.INSTALLER,
}


def _path_only(name: str, cfg: util.PackageConfig, method: util.PackageMethod) -> tuple[str, str] | None:
    """Methods with no invocable command by nature — verified by existence only (same file/dir
    the install-time "already installed" check already looks for), never by running anything.
    Found during the audit pass that invoking one of these to "verify" it would be actively
    unsafe: a wrapper-script's dest may be a script meant to be sourced by SUDO_ASKPASS or to
    launch a background proxy, not run standalone and re-entered as a health check. None for
    any other method."""
    if method == util.PackageMethod.GIT_CLONE:
        if "dest" not in cfg:
            raise util.missing_fields(name, "dest")
        return "path", cfg["dest"]
    if method == util.PackageMethod.APPARMOR_PROFILE:
        if "profile" not in cfg:
            raise util.missing_fields(name, "profile")
        return "path", cfg["profile"]
    on_windows = (util.PackageMethod.SCOOP, util.PackageMethod.INSTALLER)
    if method in on_windows and (check_path := cfg.get("check_path")):  # a font, or an app that opens a window
        return "path", check_path
    return None


def _resolve_wrapper_script(name: str, cfg: util.PackageConfig) -> tuple[str, str]:
    """Existence alone doesn't catch a deploy that landed stale/partial/hand-edited content —
    confirmed as a real gap, not theoretical: this session needed a manual diff twice to confirm
    ~/.agents/AGENTS.md actually matched its repo-side source after a redeploy, exactly what this check
    exists to make unnecessary. A "deploy" check asks tasks/deploy.py's classifier — the same
    answer `inv deploy.status` gives — rather than re-implementing the content comparison here.
    Every wrapper-script package currently declares content_file or assembled_from (no
    inline-`content` variant is actually in use), but fall back to existence-only for a
    hypothetical future one that doesn't, rather than erroring."""
    if "dest" not in cfg:
        raise util.missing_fields(name, "dest")
    if cfg.get("content_file") or cfg.get("assembled_from"):
        return "deploy", cfg["dest"]
    return "path", cfg["dest"]


def _deploy_check(m: deploy.Managed, state: deploy.State) -> tuple[bool, str]:
    """(passed, message) for one deployed path, from the shared classification.

    MANAGED content (wrapper-script, skills) must be exactly what a fresh deploy would write —
    anything else is a stale, partial, or hand-edited destination, and fails. SEEDED content
    (config_files) is the user's after first install, so only its absence fails; a customized or
    out-of-date copy is reported and passes, since flagging it would fail `inv setup` on every
    config the user has ever touched.
    """
    if state == deploy.State.CLEAN:
        return True, "ok"
    if state == deploy.State.ABSENT:
        return False, f"{m.path} not found — not deployed"
    if m.policy == deploy.Policy.SEEDED:
        return True, f"ok (your copy differs from {m.source} — yours to own)"
    return False, f"{m.path} {deploy.SUMMARY[state]} — see `inv deploy.status --name {m.package}`"


def _skipped(name: str, cfg: util.PackageConfig) -> str | None:
    if cfg.get("verify") is False:
        return "opted out (verify = false)"
    if cfg.get("keep_only") and not util.command_exists(cfg.get("check_cmd", name)):
        return "not installed here, and only kept up to date where it is"
    return None


def _resolve(name: str, cfg: util.PackageConfig, method: util.PackageMethod) -> tuple[str, str]:
    """Return (kind, target) for one package — 'skip'/'path'/'cmd'/'error', and the reason,
    path, or shell command respectively. One deterministic outcome per package, no fallback chain.
    """
    if reason := _skipped(name, cfg):
        return "skip", reason
    if verify_cmd := cfg.get("verify_cmd"):
        return "cmd", verify_cmd

    if path_only := _path_only(name, cfg, method):
        return path_only

    if method in _INVOKABLE:
        return "cmd", f"{cfg.get('check_cmd', name)} --version"

    if method == util.PackageMethod.ARCHIVE:
        return "cmd", f"{cfg.get('check_cmd', cfg.get('bin_pick', name))} --version"

    if method == util.PackageMethod.SCRIPT:
        if (check_path := cfg.get("check_path")) and not cfg.get("check_cmd"):
            return "path", check_path
        return "cmd", f"{cfg.get('check_cmd', name)} --version"

    if method == util.PackageMethod.WRAPPER_SCRIPT:
        return _resolve_wrapper_script(name, cfg)

    if method == util.PackageMethod.GNOME_EXTENSION:
        # Always skipped by default, not just tag-gated: no automated path — not even inv setup —
        # ever calls inv gnome.install-extensions (deliberately; see tasks/gnome.py, never touch a live
        # GNOME session automatically). Tags alone don't capture that, since gnome/gui aren't
        # excluded on a default desktop install where this method's entries are otherwise fully
        # tag-eligible — checking them by default would fail inv setup for extensions it never
        # attempted to install in the first place. Still checkable per-package via an explicit
        # verify_cmd (e.g. after running inv gnome.install-extensions by hand): the
        # `gnome-extensions list | grep -qF <uuid>` query itself is safe and read-only, just not
        # the default here.
        return "skip", "gnome-extension — not installed by inv setup, see inv gnome.install-extensions"

    return "error", f"unhandled method={method.value}"


def _all_checks() -> list[tuple[str, str, str]]:
    # [packages.node] (method="nvm") is read via packages_by_method() here even though
    # node.install itself (tasks/node.py) bypasses it and ignores tags/enabled entirely — fine
    # today since that section carries neither field, but would silently diverge from what
    # node.install actually does if tags/enabled were ever added to it later.
    checks = [
        (name, *_resolve(name, cfg, method))
        for method in util.PackageMethod
        for name, cfg in util.packages_by_method(method).items()
    ]
    # method = "zsh" entries are config-only (zshrc/zshenv/zprofile snippets) and invisible to
    # packages_by_method() by design (no "zsh" PackageMethod member) — accounted for here
    # explicitly so nothing silently has zero coverage. Tag- and overrides.toml-blind, unlike
    # zsh.configure itself; harmless because every row this produces is a "skip" with nothing to
    # verify, so the only effect is that an excluded package is still named as skipped. Re-checked
    # 2026-09-06 in the audit that moved ai.py, deploy.py and home.py onto enabled_packages(): this
    # one stays as it is, because naming a skipped package costs a line and hiding one costs the
    # coverage guarantee the block exists for.
    checks += [
        (name, "skip", "config-only, no command to verify")
        for name, cfg in util.load_config()["packages"].items()
        if cfg.get("method") == "zsh" and cfg.get("enabled", True)
    ]
    # Deployed paths that aren't a package's primary artifact: any method's `config_files`
    # mappings and every `skills` entry. The registry is the one place that knows them all;
    # wrapper-script destinations are already covered above (via _resolve, so verify_cmd /
    # verify = false still apply to them) and are excluded here so nothing is checked twice.
    checks += [
        (m.package, "deploy", str(m.path))
        for m in deploy.managed_paths().values()
        if m.mechanism not in (deploy.Mechanism.WRAPPER_SCRIPT, deploy.Mechanism.ASSEMBLED)
    ]
    checks += _mirror_checks()
    checks += _nvidia_checks()
    return checks


def _nvidia_checks() -> list[tuple[str, str, str]]:
    """One check on a machine with an NVIDIA driver installed: the kernel the next boot uses has
    an `nvidia` module. Not a package's own check — the driver comes from Ubuntu, not setup.toml —
    but the failure it catches is silent until a reboot comes up at 640x480, and every path to it
    (a manual `apt upgrade`, a kernel installed before the lockstep drop-in existed) ends here.
    The target is the kernel version, or empty when /boot/vmlinuz names none."""
    if not apt.nvidia_drivers_here():
        return []
    return [("nvidia-kernel-module", "nvidia", apt.boot_kernel() or "")]


def _nvidia_check(kernel: str) -> tuple[bool, str]:
    if not kernel:
        return False, "/boot/vmlinuz is not a link to a kernel, so the next boot's kernel is unknown"
    version = apt.nvidia_module_version(kernel)
    if version is None:
        return False, (
            f"kernel {kernel}, the one the next boot uses, has no nvidia module — that boot comes up "
            "at 640x480. Fix before rebooting: the 'Stuck at 640' entry in docs/troubleshooting.md"
        )
    return True, f"kernel {kernel} has nvidia {version}"


def _mirror_checks() -> list[tuple[str, str, str]]:
    """One check per `also_deploy_to` whose agent is actually installed here.

    A deploy check proves the instructions file holds the right bytes at its own path; it says
    nothing about whether each agent can *see* it, and a missing or stale mirror is silent — the
    agent simply runs without the rules, or with last week's. Mirrors whose parent directory doesn't
    exist are skipped for the same reason the installer skips creating them: that agent isn't
    installed, so its missing mirror is correct.

    Every destination is a vendor path, so that test is the whole rule. The `always` opt-out this
    used to carry went with `~/AGENTS.md` on 2026-09-09, its only user.
    """
    return [
        (name, "mirror", str(mirror))
        for name, cfg in util.enabled_packages().items()
        for mirror in deploy.mirror_dests(cfg)
        if mirror.parent.is_dir()
    ]


def _mirror_source(mirror: Path) -> Path | None:
    """The deployed file `mirror` is supposed to be a copy of, or None if nothing declares it."""
    for cfg in util.enabled_packages().values():
        dest = cfg.get("dest")
        if dest and any(m == mirror for m in deploy.mirror_dests(cfg)):
            return Path(dest).expanduser()
    return None


def _mirror_check(target: str) -> tuple[bool, str]:
    """(passed, message) for one declared mirror.

    Correctness is "holds exactly the bytes of the file this repo deploys". That is a stronger
    question than the symlink version this replaced could ask, and it is the *right* question: a
    copy is only as good as its freshness, so the check that matters is content equality rather
    than the existence of a link. A stale mirror is the failure mode the whole mechanism introduced
    on 2026-09-07, and this is what catches it.
    """
    mirror = Path(target).expanduser()
    source = _mirror_source(mirror)
    if source is None:
        return False, f"{target} is not declared as a mirror by any enabled package"
    if not mirror.is_file():
        kind = "a directory" if mirror.is_dir() else "missing"
        return False, f"{target} is {kind} — that agent isn't reading the deployed file"
    if mirror.is_symlink():
        return False, f"{target} is still a symlink — re-run `inv deploy.all` to replace it with a copy"
    if not source.is_file():
        return False, f"{target} has nothing to mirror: {source} is missing"
    if mirror.read_bytes() != source.read_bytes():
        return False, f"{target} has drifted from {source} — re-run `inv deploy.all`"
    return True, f"{target} == {source}"


def _run_bounded(c: Context, target: str) -> None:
    """Run one check, for _TIMEOUT_SECS at most. Windows has no coreutils `timeout`: its own program of
    that name only waits. There invoke's limit does it, which ends the shell and, unlike coreutils,
    not reliably what the shell started."""
    if util.current_platform() == util.Platform.WINDOWS:
        c.run(target, hide=True, timeout=_TIMEOUT_SECS)
    else:
        c.run(f"timeout {_TIMEOUT_SECS}s {target}", hide=True)


def _classify_deploy(target: str) -> tuple[deploy.Managed, deploy.State]:
    m = deploy.lookup(target)
    if m is None:
        raise RuntimeError(f"[verify] {target} is a deploy check target but isn't in the deploy registry")
    return m, deploy.classify(m)


@task
def all(c: Context):  # noqa: A001, C901
    """Prove every package this run installed actually works, not just that it's present.
    Convention-based: default check is `<check_cmd or name> --version` for invocable methods,
    existence for methods with no command by nature (git-clone/apparmor-profile), and the deploy
    classifier's verdict (tasks/deploy.py, the same one `inv deploy.status` reports) for every
    path this repo deploys under ~ — wrapper-script `content_file`s, `config_files`, skills —
    since existence alone doesn't catch a deploy that landed stale/partial/hand-edited content,
    only that something is there. A customized `config_files` copy passes (it's yours after the
    first install); anything else that differs fails. gnome-extension always skips (inv setup
    never installs extensions — see tasks/gnome.py). Override per package in setup.toml with
    `verify_cmd` (different invocation) or `verify = false` (no functional check is possible at
    all). A GUI application whose only interface is a window needs one of those — audited
    2026-08-30, the whole class is `freelens` and `telegram-desktop`, and what each can honestly
    promise depends on how it is packaged (see contributing/verify.md, "Auditing the rest of the
    class"). No fallback chain — first failure
    aborts immediately (plain c.run(), no warn=True), the deliberate opposite of apt.py's
    warn=True-and-continue pattern: this task exists to catch exactly what that pattern lets
    through silently. Every invocation is bounded by _TIMEOUT_SECS — a hang counts as a failure,
    not an exemption.
    """
    checks = _all_checks()

    if util.DRY_RUN:
        for name, kind, target in checks:
            if kind == "skip":
                print(f"[verify] {name}: skipped")
            elif kind == "path":
                print(f"[verify] {name}: {util.ok_label(Path(target).expanduser().exists())}")
            elif kind == "deploy":
                print(f"[verify] {name}: {util.ok_label(_deploy_check(*_classify_deploy(target))[0])}")
            elif kind == "mirror":
                print(f"[verify] {name}: {util.ok_label(_mirror_check(target)[0])}")
            elif kind == "cmd":
                print(f"[verify] {name}: {util.ok_label(util.command_exists(target.split()[0]))}")
            elif kind == "nvidia":
                print(f"[verify] {name}: {util.ok_label(_nvidia_check(target)[0])}")
            else:
                print(f"[verify] {name}: MISSING ({target})")
        return

    for name, kind, target in checks:
        if kind == "skip":
            print(f"[verify] {name}: skipped ({target})")
        elif kind == "path":
            if not Path(target).expanduser().exists():
                raise RuntimeError(f"[verify] {name}: {target} not found")
            print(f"[verify] {name}: ok")
        elif kind == "deploy":
            passed, message = _deploy_check(*_classify_deploy(target))
            if not passed:
                raise RuntimeError(f"[verify] {name}: {message} — redeploy needed (`inv deploy.all`)")
            print(f"[verify] {name}: {message}")
        elif kind == "mirror":
            passed, message = _mirror_check(target)
            if not passed:
                raise RuntimeError(f"[verify] {name}: {message} — re-run `inv tools.install`")
            print(f"[verify] {name}: {message}")
        elif kind == "cmd":
            _run_bounded(c, target)
            print(f"[verify] {name}: ok")
        elif kind == "nvidia":
            passed, message = _nvidia_check(target)
            if not passed:
                raise RuntimeError(f"[verify] {name}: {message}")
            print(f"[verify] {name}: {message}")
        else:
            raise RuntimeError(f"[verify] {name}: {target}")
