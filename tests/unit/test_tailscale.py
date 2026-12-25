"""Unit tests for tasks/tailscale.py: what it refuses, what it writes to ~/.ssh/config, and that a
second run changes nothing. Installing for real needs an admin prompt, and is tested by hand. See
tests/README.md.
"""

import hashlib
import json
import platform
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest
from invoke import Exit, MockContext

from tasks import ssh, tailscale, util, windows


@pytest.fixture
def config(monkeypatch, tmp_path) -> Path:
    path = tmp_path / "config"
    _ = path.write_text("Host *\n    IdentitiesOnly yes\n", encoding="utf-8")
    monkeypatch.setattr(ssh, "SSH_CONFIG", path)
    monkeypatch.setattr(util, "DRY_RUN", False)
    return path


def _commands(monkeypatch, *, machines: list[str], login: int = 0) -> list[list[str]]:
    ran: list[list[str]] = []

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        ran.append(command)
        if command[0] == "ssh":
            return subprocess.CompletedProcess(command, login, "", "Permission denied")
        listed = json.dumps({"machines": [{"target": name} for name in machines]})
        return subprocess.CompletedProcess(command, 0, listed, "")

    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(util, "command_exists", lambda _name: True)
    return ran


def _ssh_uses(monkeypatch, settings: dict[str, dict[str, list[str]]]) -> None:
    monkeypatch.setattr(tailscale, "ssh_settings", lambda target: settings.get(target, {}))


def test_connecting_names_the_key_github_gets_and_adds_the_machine(monkeypatch, tmp_path, config):
    key = tmp_path / "id_mine"
    _ = key.write_text("", encoding="utf-8")
    _ssh_uses(monkeypatch, {"github.com": {"identityfile": [str(tmp_path / "missing"), str(key)]}})
    ran = _commands(monkeypatch, machines=["other"])

    tailscale.connect.body(MockContext(), "my-pc", "me")

    assert tailscale.host_block("my-pc", "me", str(key)) in config.read_text(encoding="utf-8")
    assert ran[-1] == ["hc", "machine", "add", "my-pc"]


def test_a_machine_that_is_already_set_up_is_left_alone(monkeypatch, tmp_path, config):
    key = tmp_path / "id_mine"
    _ = key.write_text("", encoding="utf-8")
    _ssh_uses(monkeypatch, {"my-pc": {"user": ["me"], "identityfile": [str(key)]}})
    before = config.read_text(encoding="utf-8")
    ran = _commands(monkeypatch, machines=["my-pc"])

    tailscale.connect.body(MockContext(), "my-pc", "me")

    assert config.read_text(encoding="utf-8") == before
    assert ["hc", "machine", "add", "my-pc"] not in ran


def test_a_refused_login_is_an_error_and_reaches_no_herdr(monkeypatch, config):
    _ssh_uses(monkeypatch, {})
    ran = _commands(monkeypatch, machines=[], login=255)

    with pytest.raises(Exit, match="authorized_keys"):
        tailscale.connect.body(MockContext(), "my-pc", "me", key="~/.ssh/id_mine")

    assert all(command[0] == "ssh" for command in ran)


@pytest.mark.parametrize(("machine", "user"), [("-oProxyCommand=x", "me"), ("my-pc", "me\nHost *"), ("a b", "me")])
def test_a_name_that_ssh_would_read_as_something_else_is_refused(config, machine: str, user: str):
    with pytest.raises(Exit, match="not a machine or user name"):
        tailscale.connect.body(MockContext(), machine, user)


@pytest.mark.parametrize(("owners", "refused"), [("NordLynx\n", True), ("Tailscale\n", False), ("", False)])
def test_another_mesh_on_the_same_addresses_stops_the_install(monkeypatch, owners: str, refused: bool):
    monkeypatch.setattr(windows, "powershell", lambda _script: owners)
    if refused:
        with pytest.raises(Exit, match="Meshnet"):
            tailscale._refuse_a_second_mesh()
    else:
        tailscale._refuse_a_second_mesh()


@pytest.mark.parametrize("intact", [True, False])
def test_an_installer_that_fails_its_checksum_is_not_kept(monkeypatch, tmp_path, intact: bool):
    content = b"installer"
    digest = hashlib.sha256(content if intact else b"something else").hexdigest()
    replies = {
        "?mode=json": json.dumps({"MSIs": {"amd64": "setup.msi"}}).encode(),
        "setup.msi": content,
        "setup.msi.sha256": digest.encode(),
    }
    monkeypatch.setattr(tailscale, "_fetch", lambda url: replies[url.rsplit("/", 1)[1]])
    monkeypatch.setattr(platform, "machine", lambda: "AMD64")
    if intact:
        assert tailscale._download_installer(tmp_path).read_bytes() == content
    else:
        with pytest.raises(Exit, match="checksum"):
            _ = tailscale._download_installer(tmp_path)
        assert list(tmp_path.iterdir()) == []


def test_install_points_linux_at_its_own_command(monkeypatch):
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.LINUX)
    with pytest.raises(Exit, match=r"tools\.enable tailscale"):
        tailscale.install.body(MockContext())


def test_waiting_goes_on_once_it_sees_the_step_done(monkeypatch):
    answers = iter([False, False, True])
    monkeypatch.setattr(tailscale, "_POLL_SECONDS", 0)
    tailscale._wait_until(lambda: next(answers), "a switch")
    assert list(answers) == []


def test_waiting_gives_up_and_says_how_to_go_on(monkeypatch):
    monkeypatch.setattr(tailscale, "_POLL_SECONDS", 0)
    monkeypatch.setattr(tailscale, "_WAIT_MINUTES", 0)
    with pytest.raises(Exit, match="Run this again"):
        tailscale._wait_until(lambda: False, "a switch")


def test_a_refused_key_is_shown_whole_in_the_command_that_adds_it(monkeypatch, tmp_path, capsys):
    key = tmp_path / "id_mine"
    public = "ssh-ed25519 " + "A" * 300 + " me@here"
    _ = key.write_text("", encoding="utf-8")
    _ = Path(f"{key}.pub").write_text(public + "\n", encoding="utf-8")
    logins = iter([(255, "Permission denied (publickey)."), (255, "Permission denied (publickey)."), (0, "")])

    def log_in(_machine: str) -> subprocess.CompletedProcess[str]:
        code, error = next(logins)
        return subprocess.CompletedProcess([], code, "", error)

    monkeypatch.setattr(tailscale, "_log_in", log_in)
    monkeypatch.setattr(tailscale, "_POLL_SECONDS", 0)

    tailscale._guide_login("my-pc", str(key))

    assert f"echo '{public}' >> ~/.ssh/authorized_keys\n" in capsys.readouterr().out


def test_an_unreachable_machine_is_not_mistaken_for_a_refused_key(monkeypatch):
    failed = subprocess.CompletedProcess([], 255, "", "ssh: connect to host my-pc port 22: Connection refused")
    monkeypatch.setattr(tailscale, "_log_in", lambda _machine: failed)
    with pytest.raises(Exit, match="Is it on"):
        tailscale._guide_login("my-pc", None)


def test_devices_go_by_their_short_name():
    status: dict[str, object] = {"Peer": {"key": {"DNSName": "my-pc.tail1234.ts.net.", "HostName": "My PC"}}}
    assert list(tailscale.other_devices(status)) == ["my-pc"]
    assert tailscale.other_devices({"Peer": None}) == {}


_NOW = datetime(2026, 12, 25, tzinfo=UTC)
_HEALTHY: dict[str, object] = {"BackendState": "Running", "Self": {"KeyExpiry": "2027-06-23T11:06:03Z"}, "Health": []}
_UPDATING: dict[str, object] = {"AutoUpdate": {"Apply": True}}
_REACHED: dict[str, object] = {"name": "my-pc", "state": "connected"}


def test_the_doctor_finds_nothing_wrong_with_a_working_setup():
    answers = tailscale.diagnose(_HEALTHY, _UPDATING, [], [_REACHED], _NOW)
    assert [answer.question for answer in answers if not answer.ok] == []


@pytest.mark.parametrize(
    ("status", "prefs", "meshes", "machines", "fix"),
    [
        (_HEALTHY, _UPDATING, ["NordLynx"], [], "Meshnet"),
        ({**_HEALTHY, "BackendState": "NeedsLogin"}, _UPDATING, [], [], "inv tailscale.setup"),
        ({**_HEALTHY, "BackendState": "Stopped"}, _UPDATING, [], [], "tailscale up"),
        (_HEALTHY, {"AutoUpdate": {"Apply": None}}, [], [], "tailscale set --auto-update"),
        ({**_HEALTHY, "Self": {"KeyExpiry": "2027-01-02T00:00:00Z"}}, _UPDATING, [], [], "2027-01-02"),
        ({**_HEALTHY, "Health": ["DNS is broken"]}, _UPDATING, [], [], "DNS is broken"),
        (_HEALTHY, _UPDATING, [], [{"name": "old", "state": "unreachable", "why": "No route"}], "hc machine rm old"),
    ],
    ids=["another-mesh", "signed-out", "switched-off", "no-updates", "expires-soon", "tailscale-says", "herdr"],
)
def test_the_doctor_puts_a_fix_beside_each_problem(status, prefs, meshes, machines, fix: str):
    wrong = [answer for answer in tailscale.diagnose(status, prefs, meshes, machines, _NOW) if not answer.ok]
    assert len(wrong) == 1
    assert fix in wrong[0].fix


def test_the_guide_installs_nothing_on_windows_without_a_yes(monkeypatch, tmp_path):
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    monkeypatch.setattr(util, "interactive", lambda: False)
    monkeypatch.setattr(tailscale, "_other_meshes", list)
    monkeypatch.setattr(windows, "managed_by_an_organisation", lambda: False)
    monkeypatch.setattr(tailscale, "_program", lambda: tmp_path / "tailscale.exe")
    monkeypatch.setattr(windows, "run_elevated", lambda *_: pytest.fail("asked for admin"))
    with pytest.raises(Exit, match="nothing was changed"):
        tailscale._guide_install(MockContext())


@pytest.mark.parametrize(("state", "asks"), [("Stopped", False), ("NeedsLogin", True)])
def test_only_a_signed_out_computer_is_asked_to_sign_in(monkeypatch, capsys, state: str, asks: bool):
    states = iter([state, "Running"])
    monkeypatch.setattr(tailscale, "_state", lambda: next(states))
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)

    class Up:
        stdout: tuple[str, ...] = ()

        def __enter__(self):
            return self

        def __exit__(self, *_: object) -> None:
            pass

    monkeypatch.setattr(subprocess, "Popen", lambda *_args, **_kwargs: Up())
    tailscale._guide_sign_in()
    assert ("Sign in to Tailscale" in capsys.readouterr().out) is asks
