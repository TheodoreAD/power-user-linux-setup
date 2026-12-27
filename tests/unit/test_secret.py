"""Unit tests for tasks/secret.py. Every secret here is made up, and the store is a dictionary."""

import subprocess
from pathlib import Path

import pytest
from invoke import Context, Exit

from tasks import secret, util

_VALUE = "made-up-value"


@pytest.fixture
def store(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> dict[tuple[str, str], str]:
    entries: dict[tuple[str, str], str] = {}

    def keyring(verb: str, service: str, name: str, value: str | None = None) -> str | None:
        if verb == "set":
            entries[service, name] = value or ""
        return entries.pop((service, name), None) if verb == "del" else entries.get((service, name))

    monkeypatch.setattr(util, "keyring_entry", keyring)
    monkeypatch.setattr(secret, "LIST_PATH", tmp_path / "config" / "secrets.toml")
    monkeypatch.setattr(secret, "plain_files", list)
    monkeypatch.setattr(secret, "_keys_without_passphrase", list)
    return entries


def _bitwarden(monkeypatch: pytest.MonkeyPatch, answer: bytes, code: int = 0) -> None:
    monkeypatch.setattr(secret.shutil, "which", lambda _name: "bw")
    monkeypatch.setattr(subprocess, "run", lambda command, **_: subprocess.CompletedProcess(command, code, answer))


@pytest.mark.parametrize(
    ("tool", "text"),
    [
        ("npm", "//registry.npmjs.org/:_authToken=made-up\n"),
        ("gh", "github.com:\n    user: me\n    oauth_token: made-up\n"),
        ("glab", "hosts:\n    gitlab.com:\n        token: !!null made-up\n"),
        ("docker", '{"auths": {"a.example": {"auth": "eA=="}}}'),
        ("Copilot CLI", '{"tokens": {"me": "gho_madeup"}}'),
        ("kubectl", "users:\n- name: a\n  user:\n    token: made-up\n"),
        ("Terraform", '{"credentials": {"a.example": {"token": "made-up"}}}'),
        ("Claude Code", "{}"),
    ],
)
def test_a_secret_in_a_plain_file_is_seen(tool: str, text: str):
    assert next(file for file in secret.plain_files() if file.tool == tool).holds_secret(text)


@pytest.mark.parametrize(
    ("tool", "text"),
    [
        ("npm", "prefix=/x\n//registry.npmjs.org/:_authToken=${NPM_TOKEN}\n"),
        ("gh", "github.com:\n    user: me\n    git_protocol: ssh\n"),
        ("glab", "hosts:\n    gitlab.com:\n        token:\n        use_keyring: true\n"),
        ("docker", '{"credsStore": "wincred", "auths": {"a.example": {}}}'),
        ("docker", "not json"),
        ("Copilot CLI", '{"theme": "dark"}'),
        ("kubectl", "users:\n- name: kind-a\n  user:\n    client-key-data: eA==\n"),
    ],
)
def test_a_file_without_one_is_left_alone(tool: str, text: str):
    assert not next(file for file in secret.plain_files() if file.tool == tool).holds_secret(text)


def test_only_a_file_that_could_use_the_store_makes_the_check_fail(store, monkeypatch, tmp_path: Path, capsys):
    path = tmp_path / "token"
    _ = path.write_text(_VALUE, encoding="utf-8")

    def left(verdict: secret.Verdict) -> list[secret.PlainFile]:
        return [secret.PlainFile("tool", path, verdict, "advice", bool)]

    monkeypatch.setattr(secret, "plain_files", lambda: left(secret.Verdict.QUARANTINE))
    secret.check.body(Context())
    monkeypatch.setattr(secret, "plain_files", lambda: left(secret.Verdict.MOVE))
    with pytest.raises(Exit):
        secret.check.body(Context())

    shown = capsys.readouterr().out
    assert str(path) in shown
    assert _VALUE not in shown
    assert store == {}, "the entry used to try the store stays behind"


def test_a_listed_secret_that_is_gone_makes_the_check_fail(store, monkeypatch):
    _bitwarden(monkeypatch, _VALUE.encode())
    secret.put.body(Context(), "Px", "me", bitwarden="proxy")
    secret.check.body(Context())

    store.clear()
    with pytest.raises(Exit):
        secret.check.body(Context())


def test_a_secret_goes_from_bitwarden_to_the_store_and_only_its_name_to_the_list(store, monkeypatch, capsys):
    _bitwarden(monkeypatch, f"{_VALUE}\r\n".encode())
    secret.put.body(Context(), "Px", 'DOMAIN\\"me"', bitwarden="proxy", revoke="https://example.com")
    secret.put.body(Context(), "Px", 'DOMAIN\\"me"', bitwarden="proxy")

    assert store == {("Px", 'DOMAIN\\"me"'): _VALUE}
    assert secret._listed() == [
        {"service": "Px", "name": 'DOMAIN\\"me"', "bitwarden": "proxy", "revoke": "https://example.com"}
    ]
    assert _VALUE not in secret.LIST_PATH.read_text(encoding="utf-8") + capsys.readouterr().out


@pytest.mark.parametrize(("answer", "code"), [(b"", 0), (b"", 1)])
def test_nothing_is_stored_when_bitwarden_has_no_answer(store, monkeypatch, answer: bytes, code: int):
    _bitwarden(monkeypatch, answer, code)
    with pytest.raises(Exit, match="nothing was stored"):
        secret.put.body(Context(), "Px", "me", bitwarden="proxy")
    assert store == {}


def test_a_secret_is_deleted_only_after_a_yes(store, monkeypatch, capsys):
    _bitwarden(monkeypatch, _VALUE.encode())
    secret.put.body(Context(), "Px", "me", bitwarden="proxy", revoke="https://example.com")

    monkeypatch.setattr(util, "confirm", lambda _question, default: default)
    secret.remove.body(Context(), "Px", "me")
    assert store
    assert "https://example.com" in capsys.readouterr().out

    secret.remove.body(Context(), "Px", "me", yes=True)
    assert store == {}
    assert secret._listed() == []


@pytest.fixture
def distro(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """A distro without a keyring of its own yet; the path is where that would be."""
    keyring = tmp_path / "login.keyring"
    monkeypatch.setenv("WSL_DISTRO_NAME", "my-distro")
    monkeypatch.setattr(secret, "LINUX_KEYRING", keyring)
    return keyring


def test_a_new_distro_gets_a_random_keyring_password_and_keeps_it(store: dict[tuple[str, str], str], distro: Path):
    assert secret._has_keyring_password()
    first = dict(store)
    assert list(first) == [("spowse-wsl-keyring", "my-distro")]
    assert all(len(password) > 40 for password in first.values())
    distro.touch()
    assert secret._has_keyring_password()
    assert store == first


def test_a_keyring_with_a_password_of_its_own_is_left_alone(store: dict[tuple[str, str], str], distro: Path):
    distro.touch()
    assert not secret._has_keyring_password()
    assert store == {}


def test_the_unlock_script_reads_what_the_task_writes(monkeypatch, distro: Path):
    settings = secret._keyring_config("/mnt/c/a folder/keyring.exe").splitlines()
    script = secret.UNLOCK_SCRIPT.src.read_text(encoding="utf-8")
    for name, value in (("windows-keyring", "/mnt/c/a folder/keyring.exe"), ("distro", "my-distro")):
        assert f"{name}={value}" in settings
        assert f"setting {name})" in script
    assert f"get {secret._KEYRING_PASSWORD} " in script
    assert secret.UNLOCK_SCRIPT.path.name in secret.UNLOCK_DROP_IN.src.read_text(encoding="utf-8")
