"""Reach this machine's others from any network: Tailscale, then SSH and Herdr over it.

`setup` is the guided way through. It does each step it can, and for the ones only a person can do (a
switch in another app, a browser sign-in, a key on the other machine) it says what to do, waits until
it sees it done, and goes on. `install` and `connect` are its two halves, for running one alone.
`status` shows where things stand, and `doctor` what is wrong and how to fix it.

On Linux, setup.toml's [packages.tailscale] installs it. Windows needs `install` because everything
else here installs for the user alone, and Tailscale is a system service that needs admin.

The written guide, which also covers phones and Syncthing, is docs/remote-access.md.
"""

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import time
import urllib.request
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from http.client import HTTPResponse
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

from invoke import Context, Exit, task

from . import herdr, ssh, tools, ui, util, windows

_PACKAGES = "https://pkgs.tailscale.com/stable"
_ARCHITECTURES = {"AMD64": "amd64", "ARM64": "arm64"}
_MESH_RANGE = "100.64.0.0/10"
_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]*")
_SIGN_IN = re.compile(r"https://login\.tailscale\.com/\S+")
_GUIDE = "docs/remote-access.md"
_WAIT_MINUTES = 10
_POLL_SECONDS = 3
_EXPIRY_WARNING_DAYS = 14

_MANAGED = (
    "An organisation manages this PC. A private network of your own on it may break its rules: "
    "ask its IT department first."
)
_WHY_ADMIN = "install Tailscale, which runs as a Windows service, and turn off its log upload"
_NOT_THEIR_SIGNATURE = 20
# The signature is checked here, by the process that installs, and not only the checksum, which comes
# from the same server as the file. 3010 is Windows Installer's "done, restart to finish".
# TS_NOLAUNCH: the app would otherwise open on the administrator's side of the prompt.
_INSTALL = """
if (-not (Test-Path -LiteralPath {program})) {{
    $signature = Get-AuthenticodeSignature -LiteralPath {installer}
    $signer = $signature.SignerCertificate.Subject
    if ($signature.Status -ne 'Valid' -or $signer -notlike 'CN=Tailscale Inc.,*') {{ exit 20 }}
    $arguments = '/i "' + {installer} + '" /qn /norestart TS_NOLAUNCH=1'
    $setup = Start-Process msiexec.exe -Wait -PassThru -ArgumentList $arguments
    if ($setup.ExitCode -notin 0, 3010) {{ exit $setup.ExitCode }}
}}
$settings = Join-Path $env:ProgramData 'Tailscale\\tailscaled-env.txt'
$wanted = 'TS_NO_LOGS_NO_SUPPORT=true'
$lines = @(if (Test-Path -LiteralPath $settings) {{ Get-Content -LiteralPath $settings }})
if ($lines -notcontains $wanted) {{
    Set-Content -LiteralPath $settings -Value ($lines + $wanted) -Encoding ascii
    Restart-Service Tailscale
}}
"""


def _program() -> Path:
    if util.current_platform() == util.Platform.LINUX:
        return Path(shutil.which("tailscale") or "/usr/bin/tailscale")
    return Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Tailscale" / "tailscale.exe"


def _fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=60) as response:
        return cast(HTTPResponse, response).read()


def _download_installer(folder: Path) -> Path:
    """The current stable installer, checked against the checksum Tailscale publishes beside it."""
    machine = platform.machine().upper()
    if machine not in _ARCHITECTURES:
        raise Exit(f"[tailscale] no installer for a {machine} machine")
    index = cast(dict[str, dict[str, str]], json.loads(_fetch(f"{_PACKAGES}/?mode=json")))
    name = index["MSIs"][_ARCHITECTURES[machine]]
    print(f"[tailscale] downloading {name}")
    content = _fetch(f"{_PACKAGES}/{name}")
    if hashlib.sha256(content).hexdigest() != _fetch(f"{_PACKAGES}/{name}.sha256").decode().split()[0]:
        raise Exit(f"[tailscale] {name} failed its checksum, so it was not installed")
    installer = folder / "tailscale.msi"
    _ = installer.write_bytes(content)
    return installer


def _other_meshes() -> list[str]:
    """Network adapters that hold Tailscale's address range: NordVPN's Meshnet, and some work VPNs."""
    owners = windows.powershell(
        f"Get-NetRoute -AddressFamily IPv4 | Where-Object DestinationPrefix -eq '{_MESH_RANGE}' "
        "| ForEach-Object InterfaceAlias"
    ).split("\n")
    return [name.strip() for name in owners if name.strip() and name.strip() != "Tailscale"]


def _refuse_a_second_mesh() -> None:
    if others := _other_meshes():
        raise Exit(
            f"[tailscale] {', '.join(others)} already uses {_MESH_RANGE}, Tailscale's address range. "
            "NordLynx is NordVPN's Meshnet: turn it off in its app, under Devices in Meshnet, then run this again."
        )


def _set_auto_update(program: Path) -> None:
    error = ""
    for _ in range(10):
        done = subprocess.run([str(program), "set", "--auto-update"], capture_output=True, text=True, check=False)
        if done.returncode == 0:
            print("[tailscale] automatic updates: on")
            return
        error = done.stderr.strip()
        time.sleep(1)  # the service has only just started
    raise Exit(f"[tailscale] could not turn on automatic updates: {error}")


def _json_from(*arguments: str) -> dict[str, object]:
    """What the tailscale command prints as JSON, and empty when it is missing or has nothing to say."""
    program = _program()
    if not program.is_file():
        return {}
    done = subprocess.run([str(program), *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    return cast(dict[str, object], json.loads(done.stdout)) if done.stdout.startswith("{") else {}


_CONNECTED = "Running"
_SWITCHED_OFF = "Stopped"  # signed in, and disconnected by its switch or `tailscale down`


def _state() -> object:
    return _json_from("status", "--json").get("BackendState")


def _signed_in() -> bool:
    return _state() == _CONNECTED


def other_devices(status: dict[str, object]) -> dict[str, dict[str, object]]:
    """The tailnet's other devices, by the short name that ssh and Herdr use."""
    peers = cast(dict[str, dict[str, object]], status.get("Peer") or {})
    return {str(peer.get("DNSName", "")).split(".")[0]: peer for peer in peers.values()}


@task
def install(c: Context):
    """Install Tailscale on native Windows, with log upload off and automatic updates on.

    Windows asks for admin once. Then sign in from the window that opens, with the account your other
    devices use. Safe to run again. On Linux, use `inv tools.enable tailscale`.
    """
    if util.current_platform() != util.Platform.WINDOWS:
        raise Exit("[tailscale] this task is for native Windows; on Linux, run `inv tools.enable tailscale`")
    program = _program()
    _refuse_a_second_mesh()
    if util.DRY_RUN:
        print(f"[tailscale] installed: {util.ok_label(program.is_file())}")
        return
    with TemporaryDirectory(prefix="pulse-tailscale-") as folder:
        installer = Path(folder) / "none" if program.is_file() else _download_installer(Path(folder))
        script = _INSTALL.format(program=windows.quote(program), installer=windows.quote(installer))
        code = windows.run_elevated(script, _WHY_ADMIN)
    if code:
        reason = "the installer is not signed by Tailscale" if code == _NOT_THEIR_SIGNATURE else f"exit {code}"
        raise Exit(f"[tailscale] installing failed: {reason}")
    _set_auto_update(program)
    _ = subprocess.Popen([str(program.with_name("tailscale-ipn.exe"))])
    if _signed_in():
        print("[tailscale] installed and signed in")
    else:
        print("[tailscale] installed. Sign in from its window or tray icon, with the account your other devices use")


def ssh_settings(target: str) -> dict[str, list[str]]:
    """What ssh would use for `target`, from its whole configuration: every value of every setting."""
    done = subprocess.run(["ssh", "-G", target], capture_output=True, text=True, check=False)
    settings: dict[str, list[str]] = {}
    for line in done.stdout.splitlines():
        name, _, value = line.partition(" ")
        settings.setdefault(name, []).append(value)
    return settings


def _existing_key(settings: dict[str, list[str]]) -> str | None:
    return next((key for key in settings.get("identityfile", []) if Path(key).expanduser().is_file()), None)


def host_block(machine: str, user: str, key: str) -> str:
    return f'Host {machine}\n    User {user}\n    IdentityFile "{key}"\n    IdentitiesOnly yes'


def _ensure_ssh_entry(machine: str, user: str, key: str | None) -> None:
    """Names the key too, because `IdentitiesOnly yes` offers only keys a host names, or the default ones."""
    current = ssh_settings(machine)
    if current.get("user") == [user] and _existing_key(current) and key is None:
        print(f"[tailscale] ssh already logs in to {machine} as {user}")
        return
    key = key or _existing_key(ssh_settings("github.com"))
    if key is None:
        raise Exit("[tailscale] no SSH key found; name one with --key, or make one with `inv ssh.create-keys`")
    status = util.ensure_block(ssh.SSH_CONFIG, f"tailnet-{machine}", host_block(machine, user, key))
    print(f"[tailscale] {ssh.SSH_CONFIG}: {status.value}")


def _log_in(machine: str) -> subprocess.CompletedProcess[str]:
    # BatchMode, so that a missing key is an error here and not a password prompt nobody can answer.
    options = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=10", "-o", "StrictHostKeyChecking=accept-new"]
    return subprocess.run(["ssh", *options, machine, "exit"], capture_output=True, text=True, check=False)


def _herdr_machines() -> list[dict[str, object]]:
    listed = subprocess.run(["hc", "machine", "ls"], capture_output=True, text=True, encoding="utf-8", check=True)
    return cast(list[dict[str, object]], json.loads(listed.stdout)["machines"])


def _add_to_herdr(machine: str) -> None:
    if not util.command_exists("hc"):
        print("[tailscale] Herdr is not installed here, so there is nothing to add it to")
        return
    if any(known.get("target") == machine for known in _herdr_machines()):
        print(f"[tailscale] Herdr already has {machine}")
        return
    added = subprocess.run(["hc", "machine", "add", machine], capture_output=True, text=True, check=False)
    if added.returncode:
        raise Exit(f"[tailscale] Herdr could not add {machine}: {added.stderr.strip() or added.stdout.strip()}")
    print(f"[tailscale] added {machine} to Herdr")


def _require_names(*names: str) -> None:
    for name in names:
        if not _NAME.fullmatch(name):
            raise Exit(f"[tailscale] {name!r} is not a machine or user name")


@task
def connect(c: Context, machine: str, user: str, key: str | None = None):
    """Reach another machine on the tailnet: an entry in ~/.ssh/config, a login test, and Herdr.

    `machine` is its Tailscale name and `user` the login there. `--key` names the SSH key, otherwise the
    one GitHub gets. Its public half must already be in `~/.ssh/authorized_keys` on that machine. Safe to
    run again.
    """
    _require_names(machine, user)
    if util.DRY_RUN:
        print(f"[tailscale] would connect to {user}@{machine}")
        return
    _ensure_ssh_entry(machine, user, key)
    login = _log_in(machine)
    if login.returncode:
        raise Exit(
            f"[tailscale] ssh {machine} failed: {login.stderr.strip()}\n"
            f"Is {machine} on in `tailscale status`, and is this machine's public key in its ~/.ssh/authorized_keys?"
        )
    print(f"[tailscale] ssh {machine}: ok")
    _add_to_herdr(machine)


# ---------------------------------------------------------------------------
# The guided way through
# ---------------------------------------------------------------------------


def _wait_until(done: Callable[[], bool], what: str) -> None:
    """Wait for something a person does elsewhere. Watching for it beats asking whether it is done."""
    if done():
        return
    print(f"[tailscale] waiting up to {_WAIT_MINUTES} minutes for {what} (Ctrl+C stops, nothing is lost)")
    deadline = time.monotonic() + _WAIT_MINUTES * 60
    while time.monotonic() < deadline:
        time.sleep(_POLL_SECONDS)
        if done():
            print("[tailscale] done, going on")
            return
    raise Exit(f"[tailscale] still waiting for {what}. Run this again to go on from here")


def _guide_meshnet_off(c: Context) -> None:
    others = _other_meshes()
    if not others:
        return
    ui.block(
        f"{', '.join(others)} already uses the addresses Tailscale needs. NordLynx is NordVPN's Meshnet.",
        "1. In NordVPN, open Devices in Meshnet.",
        "2. Switch Meshnet off. Not Deactivate, below it: that unlinks your devices and clears history.",
        "NordVPN's ordinary VPN is separate and keeps working.",
        label="your turn",
    )
    app = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "NordVPN" / "NordVPN.exe"
    if "NordLynx" in others and app.is_file():
        _ = subprocess.Popen([str(app)])
    _wait_until(lambda: not _other_meshes(), "Meshnet to be off")
    if ui.ask("Stop NordVPN now, and keep it from starting with Windows? It still opens by hand.", default=False):
        windows.disable_nordvpn_autostart(c)


def _guide_install(c: Context) -> None:
    if util.current_platform() == util.Platform.WINDOWS:
        installed = _program().is_file()
        if not installed:
            question = f"Installing Tailscale needs admin once, to {_WHY_ADMIN}. Go on?"
            if windows.managed_by_an_organisation():
                question = f"{_MANAGED}\n{question}"
            if not ui.ask(question, default=False):
                raise Exit("[tailscale] not installed, nothing was changed. To install it: inv tailscale.install")
        _guide_meshnet_off(c)
        if not installed:
            install(c)
    elif not _program().is_file():
        tools.enable(c, "tailscale")


def _guide_sign_in() -> None:
    state = _state()
    if state == _CONNECTED:
        print("[tailscale] signed in and connected")
        return
    command = [str(_program()), "up", f"--timeout={_WAIT_MINUTES}m"]
    if util.current_platform() == util.Platform.LINUX:
        util.ensure_sudo("signing in to Tailscale")
        # --operator: from then on this user runs tailscale without sudo.
        command = [*util.SUDO.split(), *command, f"--operator={util.current_user()}"]
    if state == _SWITCHED_OFF:
        print("[tailscale] signed in, but switched off: connecting")
    else:
        ui.block(
            "Sign in to Tailscale in the browser page that opens.",
            "Use the same account on every device: another account makes a separate network, and the devices "
            "won't see each other.",
            label="your turn",
        )
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as signing_in:
        for line in signing_in.stdout or ():
            if link := _SIGN_IN.search(line):
                print(f"[tailscale] {link.group()}")
                _ = webbrowser.open(link.group())
    _wait_until(_signed_in, "the sign-in")


def _guide_login(machine: str, key: str | None) -> None:
    """Where the other machine refuses this one's key, show the command that lets it in, and wait."""
    login = _log_in(machine)
    if login.returncode == 0:
        return
    if "denied" not in login.stderr:
        raise Exit(f"[tailscale] ssh {machine} failed: {login.stderr.strip()}\nIs it on, with an SSH server running?")
    used = key or _existing_key(ssh_settings(machine))
    public = Path(f"{used}.pub").expanduser()
    if not public.is_file():
        raise Exit(f"[tailscale] {machine} refused the login, and there is no public key at {public} to give it")
    ui.block(f"{machine} doesn't know this computer's key yet. On {machine}, run this:", label="your turn")
    # Printed plain: inside the box a key would be wrapped, and a wrapped key doesn't work.
    print(f"\necho '{public.read_text(encoding='utf-8').strip()}' >> ~/.ssh/authorized_keys\n")
    print("[tailscale] a Windows machine keeps an administrator's keys elsewhere: use the herdr-remote skill for it")
    _wait_until(lambda: _log_in(machine).returncode == 0, f"{machine} to accept the key")


@task
def setup(c: Context, machine: str | None = None, user: str | None = None, key: str | None = None):
    """Guide this computer onto your tailnet, and to another machine on it, step by step.

    It installs Tailscale, helps you sign in, then sets up SSH and Herdr for `--machine`, logging in as
    `--user`. Where a step is yours, it says what to do and waits until it sees it done. Finished steps
    are skipped, so run it again at any time.
    """
    if util.DRY_RUN:
        status(c)
        return
    _guide_install(c)
    _guide_sign_in()
    _set_auto_update(_program())
    devices = other_devices(_json_from("status", "--json"))
    print(f"[tailscale] your other devices: {', '.join(devices) or 'none yet'}")
    if devices and not machine and util.interactive():
        machine = util.prompt_text("Which one do you want to reach from here? (or: none)", default="none")
    if machine and machine != "none":
        if not user and util.interactive():
            user = util.prompt_text(f"Your login name on {machine}?")
        if not user:
            raise Exit("[tailscale] --machine needs --user, your login name there")
        _require_names(machine, user)
        _ensure_ssh_entry(machine, user, key)
        _guide_login(machine, key)
        print(f"[tailscale] ssh {machine}: ok")
        _add_to_herdr(machine)
    if (
        util.current_platform() == util.Platform.LINUX
        and util.command_exists("hc")
        and ui.ask("Start Herdr at boot, so your other devices reach it before anyone logs in?", default=False)
    ):
        herdr.start_at_boot(c)
    ui.note(
        "This computer is on your network. For another machine: inv tailscale.connect <machine> --user <user>",
        f"Phones and Syncthing are in {_GUIDE}. If something stops working: inv tailscale.doctor",
    )


@dataclass(frozen=True)
class Answer:
    """One question the doctor asks, and what to do where the answer is no."""

    question: str
    ok: bool
    fix: str = ""


def _expires_soon(expiry: object, now: datetime) -> bool:
    return isinstance(expiry, str) and datetime.fromisoformat(expiry) - now < timedelta(days=_EXPIRY_WARNING_DAYS)


def diagnose(
    status: dict[str, object],
    prefs: dict[str, object],
    meshes: list[str],
    machines: list[dict[str, object]],
    now: datetime,
) -> list[Answer]:
    """What the doctor says about these findings. Tailscale is installed, or there would be none."""
    state = status.get("BackendState")
    this = cast(dict[str, object], status.get("Self") or {})
    updates = cast(dict[str, object], prefs.get("AutoUpdate") or {})
    answers = [
        Answer(
            "no other program uses Tailscale's addresses",
            not meshes,
            f"{', '.join(meshes)} does. NordLynx is NordVPN's Meshnet: "
            "switch it off in its app, under Devices in Meshnet",
        ),
        Answer(
            "signed in and connected",
            state == _CONNECTED,
            "it is switched off: tailscale up" if state == _SWITCHED_OFF else "inv tailscale.setup",
        ),
        Answer("automatic updates", updates.get("Apply") is True, "tailscale set --auto-update"),
        Answer(
            f"signed in for {_EXPIRY_WARNING_DAYS} days or more",
            not _expires_soon(this.get("KeyExpiry"), now),
            f"the sign-in ends {str(this.get('KeyExpiry'))[:10]}: tailscale up --force-reauth, while at this computer",
        ),
    ]
    reported = cast(list[object], status.get("Health") or [])
    answers += [Answer("Tailscale's own checks", ok=False, fix=str(problem)) for problem in reported]
    answers += [
        Answer(
            f"Herdr reaches {known.get('name')}",
            known.get("state") != "unreachable",
            f"{known.get('why')}. Turn that machine on, or, for an old home-network entry: "
            f"hc machine rm {known.get('name')}",
        )
        for known in machines
    ]
    return answers


def _known_machines() -> list[dict[str, object]]:
    return _herdr_machines() if util.command_exists("hc") else []


def _meshes_here() -> list[str]:
    return _other_meshes() if util.current_platform() == util.Platform.WINDOWS else []


@task
def status(c: Context):
    """Show this computer's place on your tailnet: sign-in, updates, your devices, and Herdr's machines."""
    print(f"[tailscale] installed: {util.ok_label(_program().is_file())}")
    now = _json_from("status", "--json")
    state = now.get("BackendState")
    print(f"[tailscale] signed in: {util.ok_label(state in (_CONNECTED, _SWITCHED_OFF))}")
    print(f"[tailscale] connected: {util.ok_label(state == _CONNECTED)}")
    updates = cast(dict[str, object], _json_from("debug", "prefs").get("AutoUpdate") or {})
    print(f"[tailscale] automatic updates: {util.ok_label(updates.get('Apply') is True)}")
    if expiry := cast(dict[str, object], now.get("Self") or {}).get("KeyExpiry"):
        print(f"[tailscale] this computer signs in again by: {str(expiry)[:10]}")
    for name, device in other_devices(now).items():
        print(f"[tailscale] device {name} ({device.get('OS')}): {'online' if device.get('Online') else 'offline'}")
    for known in _known_machines():
        print(f"[tailscale] Herdr machine {known.get('name')}: {known.get('state')}")


@task
def doctor(c: Context):
    """Find what stops this computer from reaching your others, with a fix beside each problem. Read-only.

    Exits 1 when there is a problem.
    """
    if not _program().is_file():
        raise Exit("[tailscale] problem: not installed\n    fix: inv tailscale.setup")
    answers = diagnose(
        _json_from("status", "--json"),
        _json_from("debug", "prefs"),
        _meshes_here(),
        _known_machines(),
        datetime.now(UTC),
    )
    for answer in answers:
        print(f"[tailscale] {'ok' if answer.ok else 'problem'}: {answer.question}")
        if not answer.ok:
            print(f"    fix: {answer.fix}")
    problems = sum(not answer.ok for answer in answers)
    if problems:
        raise Exit(f"[tailscale] {problems} problem(s)")
    print("[tailscale] no problems found")
