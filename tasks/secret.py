"""The secrets this machine uses: what should be in the OS credential store, and what a tool left in a file.

Published as `inv secrets.*`; the module can't have that name without hiding the standard library's.
`docs/secrets.md` is the page for people. No value is ever printed, put on a command line or written
to a file here. `secrets.toml` lists names only.
"""

import json
import os
import re
import secrets
import shutil
import subprocess
import time
import tomllib
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import cast

from invoke import Context, Exit, task

from . import deploy, docker, ui, util

LIST_PATH = util.PULSE_CONFIG_DIR / "secrets.toml"
_LIST_HEADER = (
    "# Names of the secrets this machine keeps in its credential store, never their values.\n"
    "# Written by `inv secrets.put` and `inv secrets.remove`.\n"
)
_PROBE = ("spowse-check", "round-trip")


class Verdict(StrEnum):
    ACCEPTED = "accepted"  # the user let this one through
    QUARANTINE = "quarantine"  # has no way into the store, waits for the user's decision
    MOVE = "move it"  # can use the store


@dataclass(frozen=True)
class PlainFile:
    tool: str
    path: Path
    verdict: Verdict
    advice: str
    holds_secret: Callable[[str], bool]


def _matches(pattern: str) -> Callable[[str], bool]:
    return lambda text: re.search(pattern, text, re.MULTILINE) is not None


def _not_empty(text: str) -> bool:
    return bool(text.strip())


def _registry_logins(text: str) -> bool:
    try:
        config = util.parse_json(text)
    except json.JSONDecodeError:
        return False
    return isinstance(config, dict) and docker.plaintext_auth_count(config) > 0


def plain_files() -> list[PlainFile]:
    """Where each tool puts a secret when it doesn't use the store. The tools' own source is the evidence."""
    home = Path.home()
    windows = util.current_platform() == util.Platform.WINDOWS
    config = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
    data = Path(os.environ.get("XDG_DATA_HOME") or home / ".local" / "share")
    roaming = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming") if windows else config
    local = Path(os.environ.get("LOCALAPPDATA") or home / "AppData" / "Local") if windows else config

    accepted, quarantine, move = Verdict.ACCEPTED, Verdict.QUARANTINE, Verdict.MOVE
    no_store = "it can't use the store"
    npm_secret = r"_(authToken|auth|password)\s*=\s*(?!\$\{)\S"
    opencode_secret = r'"(key|access|refresh)"'
    use_helper = "`inv docker.configure-credential-store`, then log in again"
    return [
        PlainFile("Claude Code", home / ".claude" / ".credentials.json", accepted, no_store, _not_empty),
        PlainFile("npm", home / ".npmrc", quarantine, no_store, _matches(npm_secret)),
        PlainFile("gcloud", roaming / "gcloud" / "credentials.db", quarantine, no_store, _not_empty),
        PlainFile(
            "gcloud (for programs)",
            roaming / "gcloud" / "application_default_credentials.json",
            quarantine,
            no_store,
            _not_empty,
        ),
        PlainFile("gmailctl", home / ".gmailctl" / "token.json", quarantine, no_store, _not_empty),
        PlainFile("gmailctl", local / "gmailctl" / "token.json", quarantine, no_store, _not_empty),
        PlainFile("opencode", data / "opencode" / "auth.json", quarantine, no_store, _matches(opencode_secret)),
        PlainFile("atuin", home / ".atuin" / "data" / "key", quarantine, no_store, _not_empty),
        PlainFile("atuin", data / "atuin" / "key", quarantine, no_store, _not_empty),
        PlainFile("Grok Build", home / ".grok" / "auth.json", quarantine, no_store, _not_empty),
        PlainFile("Gemini CLI", home / ".gemini" / "oauth_creds.json", quarantine, "its Google login", _not_empty),
        PlainFile(
            "Terraform",
            (roaming / "terraform.d" if windows else home / ".terraform.d") / "credentials.tfrc.json",
            quarantine,
            "needs a credentials_helper program",
            _matches(r'"token"\s*:\s*"\S'),
        ),
        PlainFile("docker", home / ".docker" / "config.json", move, use_helper, _registry_logins),
        PlainFile("helm", roaming / "helm" / "registry" / "config.json", move, use_helper, _registry_logins),
        PlainFile(
            "gh",
            (roaming / "GitHub CLI" if windows else config / "gh") / "hosts.yml",
            move,
            "`gh auth logout`, then `gh auth login`",
            _matches(r"^\s*oauth_token:\s*\S"),
        ),
        PlainFile(
            "glab",
            local / "glab-cli" / "config.yml",
            move,
            "`glab auth logout`, then log in with GLAB_USE_KEYRING=true",
            _matches(r"^\s*token:[ \t]*(!!null[ \t]+)?[^\s#!\"']"),
        ),
        PlainFile(
            "Codex",
            home / ".codex" / "auth.json",
            move,
            'cli_auth_credentials_store = "keyring" in ~/.codex/config.toml, then log in again',
            _not_empty,
        ),
        PlainFile(
            "Copilot CLI",
            home / ".copilot" / "config.json",
            move,
            "log out, log in, and refuse the plain file",
            _matches(r"\b(gh[opsu]_|github_pat_)\w"),
        ),
        PlainFile(
            "uv",
            (roaming if windows else data) / "uv" / "credentials" / "credentials.toml",
            move,
            "`uv auth logout`, then `inv secrets.put` for the index",
            _not_empty,
        ),
        PlainFile("git", home / ".git-credentials", move, "use an SSH key or `gh auth setup-git`", _not_empty),
        PlainFile("git", config / "git" / "credentials", move, "use an SSH key or `gh auth setup-git`", _not_empty),
        PlainFile(
            "kubectl",
            home / ".kube" / "config",
            move,
            "an `exec` entry that asks a command for it",
            _matches(r"^\s*-?\s*(token|password):\s*\S"),
        ),
    ]


def found_plain_files(files: list[PlainFile]) -> list[PlainFile]:
    found: list[PlainFile] = []
    for file in files:
        try:
            text = file.path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        if file.holds_secret(text):
            found.append(file)
    return found


def _listed() -> list[dict[str, str]]:
    if not LIST_PATH.is_file():
        return []
    parsed = tomllib.loads(LIST_PATH.read_text(encoding="utf-8"))
    return cast(list[dict[str, str]], parsed.get("secrets", []))


def _write_list(entries: list[dict[str, str]]) -> None:
    # A JSON string is a valid TOML one.
    tables = [
        "[[secrets]]\n" + "".join(f"{key} = {json.dumps(value, ensure_ascii=False)}\n" for key, value in entry.items())
        for entry in entries
    ]
    LIST_PATH.parent.mkdir(parents=True, exist_ok=True)
    _ = LIST_PATH.write_text("\n".join([_LIST_HEADER, *tables]), encoding="utf-8", newline="\n")


def _same(entry: dict[str, str], service: str, name: str) -> bool:
    return entry.get("service") == service and entry.get("name") == name


def _store_answers() -> bool:
    service, name = _PROBE
    if util.keyring_entry("set", service, name, "ok") is None:
        return False
    answer = util.keyring_entry("get", service, name)
    _ = util.keyring_entry("del", service, name)
    return answer == "ok"


def _keys_without_passphrase() -> list[str]:
    if shutil.which("ssh-keygen") is None:
        return []
    keys = [public.with_suffix("") for public in sorted((Path.home() / ".ssh").glob("*.pub"))]
    return [
        key.name
        for key in keys
        if key.is_file()
        and subprocess.run(
            ["ssh-keygen", "-y", "-P", "", "-f", str(key)], stdin=subprocess.DEVNULL, capture_output=True, check=False
        ).returncode
        == 0
    ]


def _check_store(c: Context) -> int:
    if not _store_answers():
        windows = util.current_platform() == util.Platform.WINDOWS
        print("[secrets] store: does not answer")
        print(f"  {'is `keyring` installed? `inv python.install-tools`' if windows else util.secret_store_remedy(c)}")
        return 1
    print("[secrets] store: ok")
    missing = 0
    for entry in _listed():
        service, name = entry.get("service", ""), entry.get("name", "")
        there = util.keyring_entry("get", service, name) is not None
        missing += not there
        print(f"[secrets] {service} / {name}: {'ok' if there else f'MISSING, `inv secrets.put {service} {name}`'}")
    return missing


@task
def check(c: Context):
    """Is every listed secret in the credential store, and did a tool leave one in a plain file?

    Prints names and paths, never a value. Changes nothing, except for a throwaway entry it writes,
    reads and deletes to see that the store answers. Exits 1 when something should be done; files in
    quarantine are shown and don't count.
    """
    problems = _check_store(c)
    for file in found_plain_files(plain_files()):
        problems += file.verdict == Verdict.MOVE
        print(f"[secrets] {file.tool}: in a plain file, {file.verdict}: {file.path}\n  {file.advice}")
    for name in _keys_without_passphrase():
        problems += 1
        print(f"[secrets] SSH key {name}: no passphrase\n  `ssh-keygen -p -f` gives it one, or make a new key")
    if problems:
        raise Exit(f"[secrets] {problems} to look at", code=1)
    print("[secrets] nothing to do")


KEYRING_CONFIG = Path.home() / ".config" / "python_keyring" / "keyringrc.cfg"
GH_WRAPPER = deploy.Managed(
    path=Path.home() / ".local" / "bin" / "gh",
    package="gh",
    source="config/wsl/gh.sh",
    mechanism=deploy.Mechanism.WRAPPER_SCRIPT,
)

# The distro's own keyring: its password is an entry in Windows' store, named after the distro.
LINUX_KEYRING = Path.home() / ".local" / "share" / "keyrings" / "login.keyring"
_KEYRING_PASSWORD = "spowse-wsl-keyring"
_KEYRING_SERVICE = "gnome-keyring-daemon.service"
UNLOCK_SCRIPT = deploy.Managed(
    path=Path.home() / ".local" / "bin" / "spowse-unlock-keyring",
    package="gnome-keyring",
    source="config/wsl/unlock-keyring.sh",
    mechanism=deploy.Mechanism.WRAPPER_SCRIPT,
)
UNLOCK_DROP_IN = deploy.Managed(
    path=Path.home() / ".config" / "systemd" / "user" / f"{_KEYRING_SERVICE}.d" / "spowse.conf",
    package="gnome-keyring",
    source="config/wsl/gnome-keyring-daemon.conf",
    mechanism=deploy.Mechanism.MANAGED_FILE,
)
UNLOCK_ACTIVATION = deploy.Managed(
    path=Path.home() / ".local" / "share" / "dbus-1" / "services" / "org.freedesktop.secrets.service",
    package="gnome-keyring",
    source="config/wsl/org.freedesktop.secrets.service",
    mechanism=deploy.Mechanism.MANAGED_FILE,
)
UNLOCK_FILES = (UNLOCK_SCRIPT, UNLOCK_DROP_IN, UNLOCK_ACTIVATION)


def _keyring_config(program: str) -> str:
    folder = Path(__file__).parent.parent / "config" / "wsl" / "keyring"
    return (
        "[backend]\ndefault-keyring=spowse_windows_store.WindowsStore\n"
        f"keyring-path={folder}\n\n[spowse]\nwindows-keyring={program}\ndistro={os.environ['WSL_DISTRO_NAME']}"
    )


def _has_keyring_password() -> bool:
    """Whether Windows keeps the password of this distro's keyring. Makes one for a distro without a keyring."""
    distro = os.environ["WSL_DISTRO_NAME"]
    if util.keyring_entry("get", _KEYRING_PASSWORD, distro):
        return True
    if LINUX_KEYRING.is_file():
        ui.warn(
            f"[secrets] {LINUX_KEYRING} has a password that only you know, so it stays locked until you type it. "
            "If nothing in it is needed, delete it and run this again."
        )
        return False
    # Windows' store answered a moment ago, so no answer means no entry.
    return util.keyring_entry("set", _KEYRING_PASSWORD, distro, secrets.token_urlsafe(32)) is not None


def _linux_keyring_is_open(c: Context, tries: int) -> bool:
    asked = (
        "busctl --user get-property org.freedesktop.secrets /org/freedesktop/secrets/collection/login"
        " org.freedesktop.Secret.Collection Locked"
    )
    for left in reversed(range(tries)):
        if c.run(asked, hide=True, warn=True).stdout.strip() == "b false":
            return True
        time.sleep(1 if left else 0)
    return False


def unlock_linux_keyring(c: Context) -> None:
    """Make this distro's own keyring start unlocked, now and always, for what can't use Windows' store."""
    if not util.command_exists("gnome-keyring-daemon") or not util.has_systemd():
        print("[secrets] this distro's own keyring: needs gnome-keyring and systemd, so it was left alone")
        return
    if not _has_keyring_password():
        return
    for managed in UNLOCK_FILES:
        managed.path.parent.mkdir(parents=True, exist_ok=True)
        _ = deploy.deploy(managed)
    c.run("systemctl --user daemon-reload")
    bus = "org.freedesktop.DBus"
    c.run(f"busctl --user call {bus} /org/freedesktop/DBus {bus} ReloadConfig", hide=True, warn=True)
    if not _linux_keyring_is_open(c, tries=1):
        # A locked one from before this was set up, which may run outside the service.
        c.run(f"pkill -u {os.getuid()} gnome-keyring", hide=True, warn=True)
        c.run(f"systemctl --user restart {_KEYRING_SERVICE}", hide=True, warn=True)
    if _linux_keyring_is_open(c, tries=10):
        print("[secrets] this distro's own keyring: open, and from now on whenever something asks for it")
    else:
        ui.warn(
            "[secrets] this distro's own keyring is still locked. Try `wsl --shutdown` on Windows, then this again; "
            f"`journalctl --user -u {_KEYRING_SERVICE}` says more"
        )


@task
def use_windows_store(c: Context):
    """In WSL: keep secrets in Windows Credential Manager, which needs no unlocking, instead of the Linux keyring.

    It covers whatever is built on `keyring` (uv, Px, SSH passphrases, `secrets.put`), docker, helm and gh.
    glab, Codex and others know only the Linux keyring: that one gets a random password, which Windows
    keeps, and starts unlocked. What is in it already stays there: put it in again, or sign in again.
    Undo it by deleting the PULSE block in ~/.config/python_keyring/keyringrc.cfg, ~/.local/bin/gh,
    ~/.config/systemd/user/gnome-keyring-daemon.service.d/spowse.conf and
    ~/.local/share/dbus-1/services/org.freedesktop.secrets.service.
    """
    if not util.is_wsl():
        raise Exit("[secrets] this is for WSL")
    program = shutil.which("keyring.exe")
    if program is None or not util.windows_store_reachable():
        print("[secrets] Windows' store: not reachable from here, so this distro keeps its own")
        print("  Run `spowse setup` on Windows first. WSL also has to have Windows' PATH, as it does by default.")
        return
    if util.DRY_RUN:
        print(f"[secrets] Windows' store: {util.ok_label(KEYRING_CONFIG.is_file())}")
        return
    text = KEYRING_CONFIG.read_text(encoding="utf-8") if KEYRING_CONFIG.is_file() else ""
    if "default-keyring" in util.remove_block_text(text, "windows-store")[0]:
        ui.warn(f"[secrets] {KEYRING_CONFIG} already chooses a store, so it was left alone")
        return
    status = util.ensure_block(KEYRING_CONFIG, "windows-store", _keyring_config(program))
    if not _store_answers():
        _ = util.remove_block(KEYRING_CONFIG, "windows-store")
        ui.warn("[secrets] Windows' store did not answer, so this distro keeps its own")
        return
    print(f"[secrets] Windows' store: {status.value}, and it answers")
    if util.command_exists("gh.exe") and Path("/usr/bin/gh").is_file():
        _ = deploy.deploy(GH_WRAPPER)
    unlock_linux_keyring(c)
    docker.configure_credential_store(c)


def _from_bitwarden(item: str) -> str:
    bw = shutil.which("bw")
    if bw is None:
        raise Exit("[secrets] Bitwarden's command line is missing: `scoop install main/bitwarden-cli`. Never from npm.")
    # Its question for the master password goes to the terminal; only the answer is captured.
    asked = subprocess.run([bw, "get", "password", item], stdout=subprocess.PIPE, check=False)
    value = asked.stdout.decode("utf-8").rstrip("\r\n")
    if asked.returncode != 0 or not value:
        raise Exit(f"[secrets] Bitwarden gave no password for {item!r}; nothing was stored")
    return value


@task(
    help={
        "service": "The name the tool looks the secret up by, e.g. `Px`",
        "name": "The account, e.g. your login there",
        "bitwarden": "Take it from the password of this Bitwarden item instead of typing it",
        "revoke": "Where it can be revoked, for `secrets.remove` to show later",
    }
)
def put(c: Context, service: str, name: str, bitwarden: str | None = None, revoke: str | None = None):
    """Put one secret into the credential store, and its name on this machine's list.

    Replaces the one that is there. Asks for the value, or takes it from Bitwarden, which asks for the
    master password itself.
    """
    if bitwarden:
        value = _from_bitwarden(bitwarden)
        stored = util.keyring_entry("set", service, name, value) is not None
        if not stored or util.keyring_entry("get", service, name) != value:
            limit = " Windows takes 1280 characters at most." if len(value) > 1280 else ""
            raise Exit(f"[secrets] the store did not keep {service} / {name}.{limit}")
    else:
        _ = util.run_interactive(["keyring", "set", service, name])
    old = next((entry for entry in _listed() if _same(entry, service, name)), {})
    entry = {**old, "service": service, "name": name}
    entry |= {key: value for key, value in (("bitwarden", bitwarden), ("revoke", revoke)) if value}
    _write_list([*(other for other in _listed() if not _same(other, service, name)), entry])
    print(f"[secrets] {service} / {name}: stored")


@task(help={"service": "As given to `secrets.put`", "name": "As given to `secrets.put`", "yes": "Don't ask"})
def remove(c: Context, service: str, name: str, yes: bool = False):
    """Delete one secret from the store and the list, after it was revoked where it came from."""
    entry = next((entry for entry in _listed() if _same(entry, service, name)), {})
    print(f"[secrets] deleting it here does not revoke it. Revoke it first: {entry.get('revoke', 'at the service')}")
    if not yes and not util.confirm(f"Delete {service} / {name} from this machine's store?", default=False):
        print("[secrets] nothing deleted")
        return
    if util.keyring_entry("get", service, name) is not None and util.keyring_entry("del", service, name) is None:
        raise Exit(f"[secrets] the store did not delete {service} / {name}")
    if entry:
        _write_list([other for other in _listed() if not _same(other, service, name)])
    print(f"[secrets] {service} / {name}: gone from this machine")
