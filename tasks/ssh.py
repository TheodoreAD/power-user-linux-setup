import os
import platform
import re
import secrets
import shutil
import subprocess
from pathlib import Path

from invoke import Context, Exit, task

from . import util, windows

_SSH_DIR = Path.home() / ".ssh"
SSH_CONFIG = _SSH_DIR / "config"
_KNOWN_HOSTS = Path(__file__).parent.parent / "config" / "ssh-known-hosts"


# Both are spowse_askpass's too, and tests/unit/test_askpass.py keeps them the same. Not imported: a bare
# `inv` on a new machine finds this package by its path and no other package of this repo.
def keyring_service() -> str:
    """WSL has Windows' computer name, so a key made there is called the same as the one on Windows, and
    both may be in Windows' store. One must not replace the other's passphrase."""
    distro = os.environ.get("WSL_DISTRO_NAME")
    return f"ssh-key-{distro}" if distro else "ssh-key"


ASKPASS_KEY = "SPOWSE_ASKPASS_KEY"

# `ssh-add -l` exit codes. 1 and 2 look alike from a failed command but mean opposite things:
# 1 is a healthy agent holding nothing, 2 is no agent reachable at all. Telling them apart is the
# whole point of ssh.check — a shell on a live-but-empty agent is the failure this module exists
# to diagnose, and it presents as "Permission denied (publickey)" rather than as a missing agent.
AGENT_HAS_KEYS = 0
AGENT_EMPTY = 1
AGENT_UNREACHABLE = 2

_AGENT_LABELS = {
    AGENT_HAS_KEYS: "holds keys",
    AGENT_EMPTY: "alive, no keys",
    AGENT_UNREACHABLE: "not reachable",
}


def agent_label(code: int) -> str:
    """Human label for an `ssh-add -l` exit code."""
    return _AGENT_LABELS.get(code, f"unknown (exit {code})")


def desktop_sockets(runtime_dir: str | None) -> list[Path]:
    """The well-known desktop agent sockets, in the order ~/.zprofile tries them.

    Kept in step with `[packages.ssh]`'s zprofile and zshenv snippets in setup.toml, which
    tests/unit/test_ssh.py pins: gnome-keyring first, gcr second. Both are usually the same agent
    reached by two paths, but only one of them exists on some sessions.
    """
    if not runtime_dir:
        return []
    base = Path(runtime_dir)
    return [base / "keyring" / "ssh", base / "gcr" / "ssh"]


def parse_identity_files(config_text: str) -> list[Path]:
    """Every `IdentityFile` path declared in an ssh_config, in order, deduplicated.

    This is what `ssh` itself consults, which makes it the only correct source for "which keys
    does this machine use" — a glob over ~/.ssh guesses at a naming convention instead, and gets
    it wrong on any machine whose keys `inv ssh.create-keys` did not mint (see docs/ssh.md).
    """
    found: list[Path] = []
    for line in config_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#"):
            continue
        m = re.match(r"(?i)^identityfile\s+(.+?)\s*$", stripped)
        if not m:
            continue
        raw = m.group(1).strip().strip('"')
        path = Path(raw.replace("${HOME}", "~")).expanduser()
        if path not in found:
            found.append(path)
    return found


def parse_fingerprints(ssh_add_output: str) -> set[str]:
    """The SHA256 fingerprints in `ssh-add -l` output.

    Fingerprints rather than filenames because that is all an agent knows — a loaded key has no
    path, so comparing by name would re-add a key the agent already holds under a different one.
    """
    return {m.group(1) for m in re.finditer(r"\b(SHA256:[A-Za-z0-9+/=]+)", ssh_add_output)}


HOST_STAR = """\
Host *
  IgnoreUnknown AddKeysToAgent
  AddKeysToAgent yes
  PreferredAuthentications publickey,keyboard-interactive,password,hostbased,gssapi-with-mic
  IdentitiesOnly yes
  ServerAliveInterval 300
  ServerAliveCountMax 3"""


def current_node() -> str:
    return platform.node()  # what `uname -n` prints, on Windows too


# Preference order. A key this repo mints is always the first; the others are adopted, never made.
KEY_TYPES = ("ed25519", "ecdsa", "rsa")


def key_path(email: str, node: str) -> Path:
    """`<email>__<node>_<type>` for an existing key of any type in KEY_TYPES, else the ed25519 path
    `create_keys` will mint.

    Adopting matters on a machine whose keys predate this repo but follow its naming: an
    ed25519-only lookup sent `create_keys` off to mint a second key, which then needs registering
    on every host, while the working key it already had went unused.
    """
    for kind in KEY_TYPES:
        candidate = _SSH_DIR / f"{email}__{node}_{kind}"
        if candidate.exists():
            return candidate
    return _SSH_DIR / f"{email}__{node}_{KEY_TYPES[0]}"


def uses_stored_passphrases() -> bool:
    """Where ssh gets passphrases from the OS store by itself. A Linux desktop's keyring does its own."""
    return util.current_platform() == util.Platform.WINDOWS or util.windows_store_reachable()


def _ensure_ssh_dir() -> None:
    if util.current_platform() == util.Platform.WINDOWS:
        # Without a mode: Python turns 0700 into a rule for "OWNER RIGHTS", every file in the folder
        # inherits it, and Windows' ssh then refuses them. The profile folder is private already.
        _SSH_DIR.mkdir(exist_ok=True)
    else:
        _SSH_DIR.mkdir(mode=0o700, exist_ok=True)


def config_block(identity: util.Identity) -> str:
    """What `configure` writes to ~/.ssh/config, one Host for each ssh_hosts entry and the defaults."""
    node = current_node()
    blocks: list[str] = []
    for h in identity.get("ssh_hosts", []):
        # Forward slashes, which every ssh on Windows reads; quotes, for a user name with a space.
        key = key_path(h["email"], node).as_posix()
        spelled = f'"{key}"' if " " in key else key
        blocks.append(f"Host {h['alias']}\n  HostName {h['hostname']}\n  IdentityFile {spelled}\n  User {h['user']}")
    return "\n\n".join([*blocks, HOST_STAR])


def missing_host_keys(known: str, hosts: set[str]) -> list[str]:
    """The lines of config/ssh-known-hosts for `hosts` that `known`, a known_hosts file, lacks.

    A host already in it with other keys is left alone: that is either the user's choice or the very
    warning ssh is there to give.
    """
    listed = {name for line in known.splitlines() if line.split() for name in line.split()[0].split(",")}
    ours = [line for line in _KNOWN_HOSTS.read_text(encoding="utf-8").splitlines() if not line.startswith("#")]
    return [line for line in ours if line and line.split()[0] in hosts - listed]


def _add_host_keys(identity: util.Identity) -> None:
    """So that the first connection to GitHub or GitLab doesn't stop to ask, which nobody answers when an
    agent or a script makes it."""
    target = _SSH_DIR / "known_hosts"
    known = target.read_text(encoding="utf-8") if target.is_file() else ""
    lines = missing_host_keys(known, {h["hostname"] for h in identity.get("ssh_hosts", [])})
    if lines:
        separator = "" if not known or known.endswith("\n") else "\n"
        _ = target.write_text(known + separator + "\n".join(lines) + "\n", encoding="utf-8", newline="\n")
        added = ", ".join(sorted({line.split()[0] for line in lines}))
        print(f"[ssh] known_hosts: added the published keys of {added}")


def _askpass() -> str:
    found = shutil.which("spowse-askpass")
    if found is None:
        raise Exit("[ssh] spowse-askpass is not installed; run `inv python.install-tools` first")
    return found


def _askpass_env(key: Path) -> dict[str, str]:
    """For an ssh-keygen that gets this one key's passphrase from the store, and asks nobody."""
    asked = {"SSH_ASKPASS": _askpass(), "SSH_ASKPASS_REQUIRE": "force", ASKPASS_KEY: key.name}
    return {**os.environ, **asked}


def _opens(key: Path) -> bool:
    """Whether the store's passphrase opens this key, asked the way ssh will."""
    command = ["ssh-keygen", "-y", "-f", str(key)]
    return (
        _keyring("get", key.name) is not None
        and subprocess.run(command, capture_output=True, check=False, env=_askpass_env(key)).returncode == 0
    )


def _keyring(verb: str, name: str, value: str | None = None) -> str | None:
    return util.keyring_entry(verb, keyring_service(), name, value)


def _create_with_stored_passphrase(key: Path, comment: str) -> None:
    """A key whose passphrase is random and only in the OS store. Nobody has to know it: on another
    PC another key is made. The key file alone, in a backup or on a lost disk, opens nothing."""
    passphrase = secrets.token_urlsafe(32)
    if _keyring("set", key.name, passphrase) is None or _keyring("get", key.name) != passphrase:
        raise Exit("[ssh] the credential store did not keep the passphrase, so no key was made")
    command = ["ssh-keygen", "-q", "-t", "ed25519", "-C", comment, "-f", str(key)]
    made = subprocess.run(command, check=False, env=_askpass_env(key), stdin=subprocess.DEVNULL).returncode == 0
    if not (made and _opens(key)):
        for leftover in (key, Path(f"{key}.pub")):
            leftover.unlink(missing_ok=True)
        _ = _keyring("del", key.name)
        raise Exit("[ssh] ssh-keygen did not take the passphrase from the store, so the key was removed again")
    print(f"[ssh] created {key.name}; its passphrase is in the OS credential store")


@task(help={"key": "The private key's file name in ~/.ssh, or its path"})
def store_passphrase(c: Context, key: str):
    """Put an existing key's passphrase into the OS credential store. Asks for it once, and tries it."""
    path = Path(key).expanduser() if re.search(r"[\\/]", key) else _SSH_DIR / key
    if not path.is_file():
        raise Exit(f"[ssh] there is no key at {path}")
    util.run_interactive(["keyring", "set", keyring_service(), path.name])
    if util.DRY_RUN:
        return
    if not _opens(path):
        _ = _keyring("del", path.name)
        raise Exit("[ssh] that passphrase does not open the key, so it was not kept")
    print(f"[ssh] {path.name}: passphrase stored, and it opens the key")


@task
def create_keys(c: Context):
    """Create ed25519 SSH keys for each unique email in identity.toml (skips existing, of any type).

    On native Windows, and in WSL beside it, each gets a random passphrase, kept in Windows Credential
    Manager, where `spowse-askpass` finds it for ssh. Elsewhere ssh-keygen asks for one.
    """
    identity = util.load_identity()
    hosts = identity.get("ssh_hosts", [])
    emails = sorted({h["email"] for h in hosts})
    node = current_node()

    if util.DRY_RUN:
        for email in emails:
            key = key_path(email, node)
            status = util.ok_label(key.exists())
            print(f"[ssh] key {key.name}: {status}")
        return

    _ensure_ssh_dir()
    for email in emails:
        key = key_path(email, node)
        if key.exists():
            print(f"[ssh] key exists: {key.name}")
            continue
        if uses_stored_passphrases():
            _create_with_stored_passphrase(key, f"{email}__{node}")
            continue
        print(f"[ssh] creating key for {email}:")
        util.run_interactive(["ssh-keygen", "-t", "ed25519", "-C", f"{email}__{node}", "-f", str(key)])


@task
def configure(c: Context):
    """Write ~/.ssh/config from identity.toml (idempotent PULSE block). On native Windows, also have ssh
    ask `spowse-askpass` for passphrases."""
    identity = util.load_identity()
    hosts = identity.get("ssh_hosts", [])
    node = current_node()

    if util.DRY_RUN:
        for h in hosts:
            key = key_path(h["email"], node)
            print(f"[ssh] Host {h['alias']} → {h['hostname']} key={key.name}")
        return

    _ensure_ssh_dir()

    status = util.ensure_block(SSH_CONFIG, "ssh", config_block(identity))
    SSH_CONFIG.chmod(0o600)
    print(f"[ssh] config: {status.value}")
    _add_host_keys(identity)
    if util.current_platform() == util.Platform.WINDOWS:
        # `force`, not `prefer`: that one still needs a DISPLAY, which Windows never has.
        variables = {"SSH_ASKPASS": _askpass(), "SSH_ASKPASS_REQUIRE": "force"}
        changed = [name for name, value in variables.items() if windows.set_user_variable(name, value)]
        print(f"[ssh] passphrases from the credential store: {'set, restart programs' if changed else 'ok'}")


@task
def forward(c: Context):
    """Copy public keys to remote (non-git) server hosts from identity.toml."""
    identity = util.load_identity()
    server_hosts = [h for h in identity.get("ssh_hosts", []) if h["user"] != "git"]
    node = current_node()

    if not server_hosts:
        print("[ssh] no server hosts to forward keys to")
        return

    for h in server_hosts:
        pub = Path(str(key_path(h["email"], node)) + ".pub")
        if not pub.exists():
            print(f"[ssh] missing public key for {h['email']} — run inv ssh.create-keys first")
            continue
        util.run_interactive(["ssh-copy-id", "-f", "-i", str(pub), f"{h['user']}@{h['alias']}"], check=False)


def _probe_agent(sock: str | None) -> int:
    """`ssh-add -l` against one socket, returning its exit code. `None` uses the ambient one."""
    env = dict(os.environ)
    if sock is not None:
        env["SSH_AUTH_SOCK"] = sock
    return subprocess.run(["ssh-add", "-l"], capture_output=True, text=True, check=False, env=env).returncode


def _agent_identities(sock: str | None) -> str:
    env = dict(os.environ)
    if sock is not None:
        env["SSH_AUTH_SOCK"] = sock
    return subprocess.run(["ssh-add", "-l"], capture_output=True, text=True, check=False, env=env).stdout


def _declared_keys() -> list[Path]:
    """Private keys this machine actually uses, from ~/.ssh/config, newest source of truth first."""
    if not SSH_CONFIG.exists():
        return []
    return parse_identity_files(SSH_CONFIG.read_text(encoding="utf-8"))


def _pub_fingerprint(key: Path) -> str | None:
    """Fingerprint from the key's .pub sibling — never the private key, which can prompt."""
    pub = Path(f"{key}.pub")
    if not pub.exists():
        return None
    out = subprocess.run(["ssh-keygen", "-lf", str(pub)], capture_output=True, text=True, check=False)
    fingerprints = parse_fingerprints(out.stdout)
    return next(iter(fingerprints), None)


@task
def check(c: Context):
    """Diagnose which ssh-agent this shell talks to and whether it holds the declared keys.

    Read-only — never starts an agent, never loads a key, never prompts. This is the command to
    run when git says `Permission denied (publickey)`: a desktop session has more than one agent,
    and a shell pinned to the empty one fails exactly that way while the keys sit unlocked in the
    other. See docs/ssh.md "Which agent a shell talks to".
    """
    ambient = os.environ.get("SSH_AUTH_SOCK")
    ambient_code = _probe_agent(None)
    print(f"[ssh] this shell: {ambient or '(SSH_AUTH_SOCK unset)'} — {agent_label(ambient_code)}")

    better: Path | None = None
    for sock in desktop_sockets(os.environ.get("XDG_RUNTIME_DIR")):
        if not sock.is_socket():
            print(f"[ssh] {sock}: absent")
            continue
        code = _probe_agent(str(sock))
        print(f"[ssh] {sock}: {agent_label(code)}")
        if code == AGENT_HAS_KEYS and str(sock) != ambient:
            better = better or sock

    keys = _declared_keys()
    if not keys:
        print(f"[ssh] no IdentityFile entries in {SSH_CONFIG} — run inv ssh.configure")
    else:
        loaded = parse_fingerprints(_agent_identities(ambient))
        print(f"[ssh] declared keys ({SSH_CONFIG}): {len(keys)}")
        for key in keys:
            if not key.exists():
                print(f"[ssh]   MISSING     {key.name}")
                continue
            fp = _pub_fingerprint(key)
            if fp is None:
                print(f"[ssh]   no .pub     {key.name}")
            else:
                print(f"[ssh]   {'loaded     ' if fp in loaded else 'NOT LOADED '} {key.name}")

    if ambient_code == AGENT_HAS_KEYS:
        print("[ssh] verdict: this shell's agent holds keys — nothing to do")
    elif better is not None:
        print(
            f"[ssh] verdict: this shell's agent has no keys but {better} does. A new login shell "
            "picks the right one (see [packages.ssh]'s zprofile snippet); to fix this shell only, "
            f"export SSH_AUTH_SOCK={better}"
        )
    else:
        print("[ssh] verdict: no agent here holds keys — inv ssh.add loads them")


@task
def add(c: Context):
    """Add this machine's SSH keys to the agent, skipping any it already holds."""
    keys = _declared_keys()
    source = str(SSH_CONFIG)
    if not keys:
        # No config to read: fall back to a glob, and cover both algorithms rather than assuming
        # ssh.create-keys minted these. A machine adopting PULSE onto an existing home directory
        # usually has neither this repo's naming nor its key type.
        node = current_node()
        keys = sorted(p for kind in KEY_TYPES for p in _SSH_DIR.glob(f"*{node}_{kind}"))
        source = f"{_SSH_DIR}/*{node}_{{{','.join(KEY_TYPES)}}}"

    if not keys:
        print(
            f"[ssh] no keys found via {source}. `inv ssh.configure` writes the IdentityFile "
            "entries this reads; `inv ssh.create-keys` mints ed25519 keys. A machine whose keys "
            "predate this repo may simply need them named in ~/.ssh/config."
        )
        return

    if _probe_agent(None) == AGENT_UNREACHABLE:
        print("[ssh] no agent reachable — open a new login shell first, or start one with `keychain`")
        return

    loaded = parse_fingerprints(_agent_identities(None))
    present = [k for k in keys if k.exists()]
    # A key with no .pub sibling cannot be fingerprinted without its passphrase, so whether the
    # agent already holds it is undecidable — it stays pending and costs one prompt per run.
    # Naming it beats leaving the user wondering why one key keeps asking.
    unknown = [k for k in present if _pub_fingerprint(k) is None]
    pending = [k for k in present if _pub_fingerprint(k) not in loaded]
    skipped = len(present) - len(pending)
    if skipped:
        print(f"[ssh] already loaded: {skipped} key(s)")
    for key in unknown:
        print(f"[ssh] {key.name}: no .pub sibling — cannot tell if it is loaded, will try")
    if not pending:
        print("[ssh] every declared key is already in the agent — nothing to do")
        return

    if util.DRY_RUN:
        for key in pending:
            print(f"[ssh] would add {key.name}")
        return

    # One passphrase prompt per key, and ssh-add retries three times per key before giving up —
    # so this is deliberately not run by any composite task. See docs/ssh.md.
    for key in pending:
        util.run_interactive(["ssh-add", str(key)], check=False)
