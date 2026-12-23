"""spowse_askpass: which questions it answers from the credential store, and which go to a person. The
questions are the ones OpenSSH 9.5 (Windows) and 10 (Git) really asked in the test VM."""

import subprocess
import sys
from pathlib import Path

import pytest
from invoke import Context, Exit

import spowse_askpass
from tasks import ssh, util, windows


@pytest.mark.parametrize(
    "question",
    [
        r"Enter passphrase for key 'C:\Users\me\.ssh\id_me': ",
        "Enter passphrase for key '/c/Users/me/.ssh/id_me': ",
        r"Enter passphrase for C:\Users\me\.ssh\id_me: ",
        "Enter passphrase for /home/me/.ssh/id_me (will confirm each use): ",
        "Enter passphrase for key '/home/o'brien (work)/.ssh/id_me': ",
    ],
)
def test_every_way_to_ask_for_a_key_names_the_same_key(question: str):
    assert spowse_askpass.key_name(question, None) == "id_me"


@pytest.mark.parametrize(
    "question",
    [
        "me@example.com's password: ",
        "Are you sure you want to continue connecting (yes/no/[fingerprint])? ",
        "Bad passphrase, try again for /home/me/.ssh/id_me: ",
        "",
    ],
)
def test_anything_else_is_for_a_person(question: str):
    assert spowse_askpass.key_name(question, "id_new") is None


@pytest.mark.parametrize(
    "question",
    [
        r'Enter passphrase for "C:\Users\me\.ssh\id_new" (empty for no passphrase): ',
        "Enter passphrase (empty for no passphrase): ",
        "Enter same passphrase again: ",
        "Enter passphrase: ",
    ],
)
def test_a_question_that_names_no_key_is_answered_only_for_our_own_tasks(question: str):
    assert spowse_askpass.key_name(question, "id_new") == "id_new"
    assert spowse_askpass.key_name(question, None) is None


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    questions: list[str] = []
    monkeypatch.delenv("SSH_ASKPASS_PROMPT", raising=False)
    monkeypatch.delenv(spowse_askpass.THIS_KEY, raising=False)
    monkeypatch.setattr(sys, "argv", ["spowse-askpass", "Enter passphrase for key '/x/id_me': "])
    monkeypatch.setattr(spowse_askpass, "ask_person", questions.append)
    return questions


def test_a_stored_passphrase_is_printed_as_it_is(asked, monkeypatch, capfdbinary):
    monkeypatch.setattr(spowse_askpass, "stored", {"id_me": "pässphrase"}.get)

    assert spowse_askpass.main() == 0
    assert capfdbinary.readouterr().out == "pässphrase\n".encode()
    assert asked == []


def test_a_key_the_store_does_not_know_is_asked_about_and_nothing_is_printed(asked, monkeypatch, capfdbinary):
    monkeypatch.setattr(spowse_askpass, "stored", lambda _name: None)

    assert spowse_askpass.main() == 1
    assert capfdbinary.readouterr().out == b""
    assert asked == ["Enter passphrase for key '/x/id_me': "]


def test_nobody_is_asked_while_a_task_of_ours_tries_a_key(asked, monkeypatch):
    monkeypatch.setenv(spowse_askpass.THIS_KEY, "id_me")
    monkeypatch.setattr(spowse_askpass, "stored", lambda _name: None)

    assert spowse_askpass.main() == 1
    assert asked == []


def test_a_locked_store_is_given_up_on(monkeypatch, capsys):
    def hangs(command: list[str], **_: object) -> None:
        raise subprocess.TimeoutExpired(command, 15)

    monkeypatch.setattr(spowse_askpass.shutil, "which", lambda _name: "keyring")
    monkeypatch.setattr(subprocess, "run", hangs)

    assert spowse_askpass.stored("id_me") is None
    assert "locked" in capsys.readouterr().err


def test_a_key_that_does_not_open_with_its_stored_passphrase_is_not_left_behind(monkeypatch, tmp_path: Path):
    key = tmp_path / "id_me"
    store: dict[str, str] = {}

    def keyring(verb: str, name: str, value: str | None = None) -> str | None:
        if verb == "set":
            store[name] = value or ""
        return store.pop(name) if verb == "del" else store.get(name)

    def ssh_keygen(command: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        assert not any(passphrase in part for passphrase in store.values() for part in command)
        key.touch()
        Path(f"{key}.pub").touch()
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(ssh, "_keyring", keyring)
    monkeypatch.setattr(ssh, "_askpass", lambda: "spowse-askpass")
    monkeypatch.setattr(ssh, "_opens", lambda _key: False)
    monkeypatch.setattr(subprocess, "run", ssh_keygen)

    with pytest.raises(Exit, match="removed again"):
        ssh._create_with_stored_passphrase(key, "me")
    assert list(tmp_path.iterdir()) == []
    assert store == {}


def test_the_tasks_and_the_helper_mean_the_same_entry(monkeypatch):
    assert spowse_askpass.THIS_KEY == ssh.ASKPASS_KEY
    monkeypatch.delenv("WSL_DISTRO_NAME", raising=False)
    on_windows = ssh.keyring_service()
    assert spowse_askpass.service() == on_windows

    monkeypatch.setenv("WSL_DISTRO_NAME", "Ubuntu-24.04")
    assert spowse_askpass.service() == ssh.keyring_service() != on_windows


def test_windows_is_told_to_ask_the_helper(monkeypatch, tmp_path: Path):
    host = {"user": "git", "alias": "github.com", "hostname": "github.com", "email": "me@example.com"}
    variables: dict[str, str] = {}

    def set_variable(name: str, value: str) -> bool:
        variables[name] = value
        return True

    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "load_identity", lambda: {"ssh_hosts": [host]})
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform.WINDOWS)
    monkeypatch.setattr(windows, "set_user_variable", set_variable)
    monkeypatch.setattr(ssh, "_askpass", lambda: "C:/tools/spowse-askpass.exe")
    monkeypatch.setattr(ssh, "current_node", lambda: "PC")
    monkeypatch.setattr(ssh, "_SSH_DIR", tmp_path / "a user" / ".ssh")
    monkeypatch.setattr(ssh, "SSH_CONFIG", tmp_path / "config")
    (tmp_path / "a user").mkdir()

    ssh.configure.body(Context())

    assert variables == {"SSH_ASKPASS": "C:/tools/spowse-askpass.exe", "SSH_ASKPASS_REQUIRE": "force"}
    written = (tmp_path / "config").read_text(encoding="utf-8")
    assert f'IdentityFile "{(tmp_path / "a user").as_posix()}/.ssh/me@example.com__PC_ed25519"' in written


@pytest.mark.parametrize(("system", "mode"), [("windows", {}), ("linux", {"mode": 0o700})])
def test_the_ssh_folder_gets_a_mode_only_where_ssh_accepts_it(monkeypatch, system: str, mode: dict[str, int]):
    """On Windows Python turns 0700 into an "OWNER RIGHTS" rule, and ssh there refuses the config."""
    made: list[dict[str, object]] = []
    monkeypatch.setattr(util, "current_platform", lambda: util.Platform(system))
    monkeypatch.setattr(Path, "mkdir", lambda _self, **how: made.append(how))

    ssh._ensure_ssh_dir()

    assert made == [{**mode, "exist_ok": True}]
