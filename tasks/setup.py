from invoke import Context, Exit, task

from . import (
    ai,
    apt,
    deploy,
    docker,
    fonts,
    git,
    next_steps,
    node,
    overrides,
    phases,
    python,
    scoop,
    system,
    tailscale,
    tools,
    ui,
    util,
    verify,
    windows,
    wsl,
    zsh,
)

# Module-level so tasks/devcontainer.py's check() can dry-run the exact same phase composition
# `inv setup` uses (via phases.probe) instead of a second, driftable copy.
PACKAGES_PHASE = [
    apt.configure,
    apt.configure_kernel_lockstep,
    apt.install_repos,
    apt.install_base,
    docker.configure,
    apt.install_debs,
    tools.install,
    # After tools.install, not beside docker.configure: the credential helper is a `binary`-method
    # package that tools.install is what puts on PATH, and this task is a no-op without it.
    docker.configure_credential_store_in_setup,
    system.install_apparmor_profiles,
    # Before install_tools, not after: the pin is what an unconstrained `uv tool install` resolves
    # against, so applying it second would leave the first run of a fresh machine choosing its own
    # interpreter for every tool that declares no upper bound.
    python.pin_default,
    python.install_tools,
    node.install,
    # After python.install_tools, which installs APM, and node.install, which installs the `skills`
    # CLI that stands in for it where [packages.apm] is off.
    ai.install_skills,
    verify.all,
]
PACKAGES_NOTE = (
    "apt config/repos/packages, Docker, .deb packages, script/binary tools, "
    "AI agent skills scaffolding, AppArmor profiles, Python and Node.js tools, "
    "then a hard functional-verification pass over everything just installed"
)
SHELL_PHASE = [zsh.configure_omz, zsh.configure, zsh.configure_p10k, zsh.set_default_shell]
SHELL_NOTE = "Oh My Zsh theme/plugins, zsh config blocks, Powerlevel10k baseline, default shell"

# Native Windows, as a user without admin. Claude Code is the only agent it installs; `inv tools.enable`
# adds another.
WINDOWS_PHASE = [
    windows.configure_python_utf8,
    scoop.install_packages,
    # The downloaded fonts only: Scoop, just above, brings the Nerd Font.
    fonts.install,
    docker.configure_credential_store_in_setup,
    # Before the uv tools, whose folder it puts on PATH for the rest of this run too.
    windows.configure_path,
    windows.configure_environment,
    windows.configure_vc_runtime,
    node.install,
    python.install_tools,
    # After the uv tools: its daily task runs `spowse`.
    windows.configure_hardware_monitor,
    tools.install,
    # After VS Code, which it makes Git's editor.
    git.apply_settings,
    ai.install_skills_only,
    deploy.all_,
    verify.all,
]
WINDOWS_NOTE = (
    "Scoop and its packages, the user PATH, Git settings, Node, Python tools, Claude Code, Herdr, "
    "editors, skills, dotfiles, "
    "then a check that everything just installed works. Nothing asks for admin"
)


# What needs admin on Windows: never part of the phase above, and run by `inv setup --admin` alone. Each
# step explains itself and asks before Windows does.
WINDOWS_ADMIN_PHASE = [tailscale.setup]
WINDOWS_ADMIN_NOTE = (
    "extras for a PC that is yours, because they need admin. Each one is explained, and asks first: "
    "Tailscale (reach your machines from any network), and keeping NordVPN from starting with Windows "
    "where it is in the way"
)


def _windows(c: Context, admin: bool) -> None:
    if admin:
        phases.run_phase(c, "windows admin", WINDOWS_ADMIN_PHASE, note=WINDOWS_ADMIN_NOTE)
        return
    phases.run_phase(c, "windows", WINDOWS_PHASE, note=WINDOWS_NOTE)
    # Not on a work PC, where these are the organisation's decision and the admin prompt usually is too.
    if not windows.managed_by_an_organisation():
        ui.note("Your own PC, with admin? There are extras, such as reaching it from anywhere: inv setup --admin")


@task
def setup(c: Context, admin: bool = False, overrides_from: str | None = None):
    """Run full machine setup, in phases (system, packages, shell, desktop) — delegates to
    wsl.install under WSL. Each phase is skippable (default: skip) if it already looks done.
    Skips the system/desktop phases automatically in a container or other environment with no
    systemd (and not WSL) — see docs/dev-container.md. On native Windows it is one phase, without
    admin; `--admin` runs the extras that need it instead, each explained and asked about first.

    `--overrides-from=<folder or git address>` first takes your own overrides.toml, setup.lock and
    config files from there, as `inv overrides.absorb` does.
    """
    if overrides_from:
        overrides.take_from(overrides_from)
    if util.current_platform() == util.Platform.WINDOWS:
        _windows(c, admin)
        return
    if admin:
        raise Exit("[setup] --admin is for Windows; on Linux, setup asks for sudo where it needs it")

    if util.is_wsl():
        print(
            "[setup] WSL detected — delegating to `inv wsl.install` (different tag exclusions, "
            "DNS handling, and skips docker.configure/fonts.* by default; see docs/wsl.md). Run "
            "`inv wsl.install` directly if you want its --wslg/--docker/--dns options."
        )
        wsl.install(c)
        return

    # Once, up front: every phase below needs root somewhere, and a password prompt reached from
    # inside a task is either invisible or unanswerable (util.ensure_sudo's header explains why).
    util.ensure_sudo("installing packages and writing system config")

    if not util.has_systemd():
        print(
            "[setup] no systemd detected (not WSL) — skipping the `system` phase (locale/DNS "
            "need systemctl/localectl) and the `desktop` phase (fonts are meaningless in a "
            "headless container). See docs/dev-container.md for the container-specific setup "
            "path, or install/enable systemd if this environment should have it."
        )
        phases.run_phase(c, "packages", PACKAGES_PHASE, note=PACKAGES_NOTE)
        phases.run_phase(c, "shell", SHELL_PHASE, note=SHELL_NOTE)
        next_steps.print_next_steps()
        return

    phases.run_phase(
        c,
        "system",
        [system.set_locale, system.write_curlrc, system.configure_dns, system.raise_inotify_limits],
        note="locale, curl config, DNS, inotify limits for kind/Tilt",
    )

    phases.run_phase(c, "packages", PACKAGES_PHASE, note=PACKAGES_NOTE)

    phases.run_phase(c, "shell", SHELL_PHASE, note=SHELL_NOTE)

    phases.run_phase(c, "desktop", [fonts.install, fonts.configure], note="Nerd Fonts, monospace font config")

    next_steps.print_next_steps()
