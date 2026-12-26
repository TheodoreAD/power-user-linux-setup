import shutil
import subprocess

from . import git, ssh, ui, util

_BY_HAND = "Other sign-ins and clicks that only you can do, Claude Code's among them: docs/by-hand.md"
_REMOTE_ACCESS = "Optional, to reach your own machines from any network: inv tailscale.setup"


def _git_settings_applied() -> bool:
    for key, want in git.SETTINGS.items():
        result = subprocess.run(["git", "config", "--global", key], capture_output=True, text=True, check=False)
        if result.stdout.strip() != want:
            return False
    return True


def _git_profiles_applied(identity: util.Identity) -> bool:
    profiles = identity.get("git_profiles", [])
    return all(git.resolve_project_dir(p["directory"]).exists() for p in profiles)


def _missing_ssh_keys(identity: util.Identity) -> list[str]:
    node = ssh.current_node()
    emails = sorted({h["email"] for h in identity.get("ssh_hosts", [])})
    return [email for email in emails if not ssh.key_path(email, node).exists()]


def _ssh_config_applied(identity: util.Identity) -> bool:
    if not ssh.SSH_CONFIG.exists():
        return False
    content = ssh.config_block(identity)
    text = ssh.SSH_CONFIG.read_text(encoding="utf-8")
    _, status = util.ensure_block_text(text, "ssh", content)
    return status == util.BlockStatus.OK


def _ssh_keys_loaded() -> bool:
    if not util.command_exists("ssh-add"):
        return True  # nothing to check — don't block the chain on a missing optional tool
    result = subprocess.run(["ssh-add", "-l"], capture_output=True, text=True, check=False)
    return result.returncode == 0


def _gh_authenticated() -> bool | None:
    """None if gh isn't installed — caller should skip this check, not treat None as "no"."""
    if not util.command_exists("gh"):
        return None
    result = subprocess.run(["gh", "auth", "status"], capture_output=True, text=True, check=False)
    return result.returncode == 0


def print_next_steps(extra_note: str | None = None) -> None:
    """Print the single next concrete manual step after setup.setup or wsl.install: shell, then
    identity.toml, then the git/ssh/gh chain once identity.toml exists.

    Checks real state each time rather than a stored "did we already tell you" flag: a flag can
    drift from reality (exactly the bug that made system.configure_dns() unreliable — see git history), a
    fresh check can't. Safe to re-run after doing what it suggests; it just reports whatever's
    still outstanding, one step at a time so it's never ambiguous what to run next.

    In tasks/next_steps.py rather than tasks/util.py because it needs to check git/ssh state —
    both of those import util, so util importing them back would be circular.
    """
    zsh_path = shutil.which("zsh")
    current_shell = util.login_shell()
    if zsh_path and not util.login_shell_is_zsh():
        ui.block(
            f"Your login shell isn't zsh yet (currently: {current_shell or 'unknown'}).",
            "zsh.set_default_shell just tried to set it — if that succeeded, close this "
            "terminal, open a new one, and re-run this command to continue.",
            f"If it's still not zsh after that, run: sudo usermod -s {zsh_path} $USER",
            label="next steps",
        )
        return

    if not util.IDENTITY_PATH.exists():
        ui.block(
            "1. inv identity.init",
            "   — interactive wizard; offers a quick single-identity setup or, for multiple",
            "   directories/accounts, points you at a hand-edited config/identity.toml.example",
            "2. Then re-run this command to continue.",
            label="next steps",
        )
        return

    identity = util.load_identity()

    if not _git_settings_applied() or not _git_profiles_applied(identity):
        ui.block("Run: inv git.configure git.apply-settings", label="next steps")
        return

    missing_keys = _missing_ssh_keys(identity)
    if missing_keys:
        ui.block(
            f"SSH key(s) missing for: {', '.join(missing_keys)}",
            "Run: inv ssh.create-keys   (asks for a passphrase per key, unless Windows' store keeps it)",
            label="next steps",
        )
        return

    if not _ssh_config_applied(identity):
        ui.block("Run: inv ssh.configure", label="next steps")
        return

    if not _ssh_keys_loaded():
        ui.block(
            "SSH keys aren't loaded into the agent yet.",
            "Run: inv ssh.add",
            label="next steps",
        )
        return

    if _gh_authenticated() is False:
        ui.block("gh CLI is installed but not authenticated. Run: gh auth login", label="next steps")
        return

    lines = ["Nothing left that's automatable.", _BY_HAND]
    if "proxy" not in identity and "certs" not in identity:  # on a corporate machine it isn't theirs to add
        lines.append(_REMOTE_ACCESS)
    if extra_note:
        lines.append(f"Reminder: {extra_note}")
    ui.note(*lines)
