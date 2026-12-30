import subprocess
from pathlib import Path

from invoke import Context, task

from . import ui, util

PROJECTS_ROOT = Path.home() / "projects"


def resolve_project_dir(directory: str) -> Path:
    """A profile's `directory` is either a bare relative name — joined under PROJECTS_ROOT, the
    multi-account convention in identity.toml.example (e.g. "github.com-personal") — or an
    absolute path, optionally starting with `~` (expanded), used as-is for a custom location.
    This is what lets the simple wizard default straight to ~/projects/ itself instead of forcing
    an extra subdirectory under it.
    """
    expanded = Path(directory).expanduser()
    if expanded.is_absolute():
        return expanded
    return PROJECTS_ROOT / directory


def include_scopes(profile: util.GitProfile) -> list[Path]:
    """Every directory whose repos take this profile's identity: its own `directory`, then each
    `extra_directories` entry, resolved the same way.

    An extra directory gets an `includeIf` pointing at the profile's own `.gitconfig`, so it needs no
    file of its own. That is what it is for: a repo that lives outside the projects tree (the plans
    stores at ~/plans) takes an identity without a `.gitconfig` appearing in its working tree.
    """
    return [resolve_project_dir(d) for d in [profile["directory"], *profile.get("extra_directories", [])]]


def _local_email(repo: Path) -> str | None:
    """A repo-local user.email, which wins over any includeIf and so silently defeats one."""
    result = subprocess.run(
        ["git", "-C", str(repo), "config", "--local", "--get", "user.email"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or None


SETTINGS = {
    "core.autocrlf": "input",
    "core.fileMode": "true",
    "core.ignorecase": "false",
    "core.preloadindex": "true",
    "core.editor": "code --wait",
    "push.default": "current",
    "push.autoSetupRemote": "true",
    "pull.rebase": "false",
    "rebase.autoStash": "true",
    "log.decorate": "auto",
}


# [packages.git-push-ssh] and [packages.git-no-login], both off unless a machine turns them on.
_PUSH_SSH = "git-push-ssh"
_NO_LOGIN = "git-no-login"
_PUSH_SSH_SETTINGS = {"url.git@github.com:.pushInsteadOf": "https://github.com/"}


def settings() -> dict[str, str]:
    """SETTINGS as this platform needs them."""
    if util.current_platform() != util.Platform.WINDOWS:
        return SETTINGS
    # Git finds out by itself, for each repo, whether the disk keeps the executable bit and tells
    # upper from lower case. NTFS does neither, and the Linux answers make every file look changed.
    wanted = {k: v for k, v in SETTINGS.items() if k not in ("core.fileMode", "core.ignorecase")}
    if not util.command_exists("code"):
        del wanted["core.editor"]
    # Git for Windows stops at 260 characters otherwise. This needs no admin, unlike Windows' own switch.
    return {**wanted, "core.longpaths": "true"}


def _config(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "config", *args], capture_output=True, text=True, check=False)


def _push_over_ssh() -> None:
    if not util.command_exists("gh"):
        return
    if util.DRY_RUN:
        current = subprocess.run(["gh", "config", "get", "git_protocol"], capture_output=True, text=True, check=False)
        print(f"[git] gh git_protocol ssh: {util.ok_label(current.stdout.strip() == 'ssh')}")
        return
    _ = subprocess.run(["gh", "config", "set", "git_protocol", "ssh"], check=True)


def _remove_credential_helpers() -> None:
    """Take `credential.helper` out of the global and system config files. Git for Windows' system file sets
    one that opens a window on every request. A program already running has no GIT_CONFIG_* variables yet,
    so the files are what reach it, and an update of git brings the system one back."""
    for scope in ("--global", "--system"):
        found = _config(scope, "--get-all", "credential.helper").returncode == 0
        if util.DRY_RUN:
            print(f"[git] no {scope} credential.helper: {util.ok_label(not found)}")
            continue
        if not found:
            continue
        done = _config(scope, "--unset-all", "credential.helper")
        if done.returncode:
            ui.warn(f"[git] could not remove the {scope} credential.helper: {done.stderr.strip()}")
        else:
            print(f"[git] removed the {scope} credential.helper")


@task
def apply_settings(c: Context):
    """Apply global git configuration (idempotent, no identity data required).

    With [packages.git-push-ssh] on, GitHub pushes and `gh` use SSH. With [packages.git-no-login] on, on
    native Windows, git is left no credential helper and may not prompt.
    """
    enabled = util.enabled_packages()
    push_ssh, no_login = _PUSH_SSH in enabled, _NO_LOGIN in enabled
    wanted = {**settings(), **(_PUSH_SSH_SETTINGS if push_ssh else {})}
    if no_login:
        wanted["credential.interactive"] = "false"
    if util.DRY_RUN:
        for key, want in wanted.items():
            current = _config("--global", key).stdout.strip()
            status = util.ok_label(True) if current == want else f"{util.ok_label(False)} (current: {current!r})"
            print(f"[git] {key}: {status}")
    else:
        for key, val in wanted.items():
            _ = subprocess.run(["git", "config", "--global", key, val], check=True)
        print("[git] global settings applied")
    if push_ssh:
        _push_over_ssh()
    if no_login:
        _remove_credential_helpers()


@task
def configure(c: Context):
    """Set up per-directory git identities from ~/.config/power-user-linux-setup/identity.toml."""
    identity = util.load_identity()
    profiles = identity.get("git_profiles", [])
    if not profiles:
        print("[git] no git_profiles in identity.toml — skipping")
        return

    if util.DRY_RUN:
        for p in profiles:
            for scope in include_scopes(p):
                exists = util.ok_label(scope.exists())
                print(f"[git] {scope} ({exists}) → {p['name']} <{p['email']}>")
        return

    c.run("git config --global --unset user.name", warn=True, hide=True)
    c.run("git config --global --unset user.email", warn=True, hide=True)

    for p in profiles:
        project_dir, *extras = include_scopes(p)
        project_dir.mkdir(parents=True, exist_ok=True)
        gitconfig = project_dir / ".gitconfig"
        c.run(f'git config --file "{gitconfig}" user.name "{p["name"]}"', hide=True)
        c.run(f'git config --file "{gitconfig}" user.email "{p["email"]}"', hide=True)
        # Extras are someone's existing repos, never created here.
        for scope in [project_dir, *extras]:
            c.run(f'git config --global includeIf.gitdir:"{scope}/".path "{gitconfig}"', hide=True)
            print(f"[git] {scope} → {p['name']} <{p['email']}>")
            local = _local_email(scope) if (scope / ".git").exists() else None
            if local and local != p["email"]:
                print(
                    f"[git] WARNING: {scope} sets user.email = {local} in its own .git/config, which wins "
                    f"over this includeIf. Remove it: git -C {scope} config --local --unset user.email"
                )
