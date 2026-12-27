"""Unit tests for tasks/docker.py's pure helpers _is_subset/_merge — the only part of that module
that doesn't shell out to docker/systemctl or touch /etc/docker/daemon.json. See tests/README.md.

Plus the credential-store task, which is testable without a keyring because the two things that can
go wrong are both observable at this level: the config merge must not lose the credentials and
settings docker owns in the same file, and the round-trip probe must treat a store that answers
wrongly exactly like one that fails. DOCKER_CONFIG is redirected under tmp_path throughout, because
the real one is the developer's own registry auth and a test has no business writing to it.
"""

import json
import re
from typing import cast

import pytest
from invoke import CommandTimedOut, Exit, MockContext, Result

from tasks import docker, util
from tasks.docker import _is_subset, _merge
from tests.platforms import posix_only


def test_is_subset_true_when_all_default_keys_match():
    assert _is_subset({"log-driver": "json-file"}, {"log-driver": "json-file", "extra": "x"}) is True


def test_is_subset_false_when_a_key_differs():
    assert _is_subset({"log-driver": "json-file"}, {"log-driver": "journald"}) is False


def test_is_subset_false_when_a_key_is_missing():
    assert _is_subset({"log-driver": "json-file"}, {}) is False


def test_is_subset_recurses_into_nested_dicts():
    defaults: util.JsonObject = {"log-opts": {"max-size": "50m", "max-file": "3"}}
    existing: util.JsonObject = {"log-opts": {"max-size": "50m", "max-file": "3", "extra": "x"}}
    assert _is_subset(defaults, existing) is True


def test_is_subset_false_when_nested_value_differs():
    defaults: util.JsonObject = {"log-opts": {"max-size": "50m"}}
    existing: util.JsonObject = {"log-opts": {"max-size": "10m"}}
    assert _is_subset(defaults, existing) is False


def test_merge_adds_new_keys():
    assert _merge({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}


def test_merge_overwrites_scalar_values():
    assert _merge({"a": 1}, {"a": 2}) == {"a": 2}


def test_merge_recursively_merges_nested_dicts():
    base: util.JsonObject = {"log-opts": {"max-size": "50m"}}
    updates: util.JsonObject = {"log-opts": {"max-file": "3"}}
    assert _merge(base, updates) == {"log-opts": {"max-size": "50m", "max-file": "3"}}


def test_merge_does_not_mutate_inputs():
    base: util.JsonObject = {"a": {"x": 1}}
    updates: util.JsonObject = {"a": {"y": 2}}
    _merge(base, updates)
    assert base == {"a": {"x": 1}}
    assert updates == {"a": {"y": 2}}


@pytest.fixture
def docker_config(tmp_path, monkeypatch):
    """Never the real ~/.docker/config.json — it is the developer's own registry auth, and one of
    these tests exercises a purge."""
    path = tmp_path / "config.json"
    monkeypatch.setattr(docker, "DOCKER_CONFIG", path)
    monkeypatch.setattr(util, "DRY_RUN", False)
    return path


def _round_trip_context(
    *, secret: str = docker._PROBE_SECRET, store_ok: bool = True, get_ok: bool = True, secrets_owned: bool = False
):
    """A context answering the helper's three verbs. Matched on the trailing verb rather than on
    the whole command, since each one is a pipeline carrying a JSON payload nobody should have to
    spell twice — and MockContext's dict keys are either exact strings or compiled patterns."""
    return MockContext(
        run={
            re.compile(rf".*{docker.CREDENTIAL_HELPER} store$"): Result(
                exited=0 if store_ok else 1, stderr="store refused"
            ),
            re.compile(rf".*{docker.CREDENTIAL_HELPER} get$"): Result(
                stdout=json.dumps({"Secret": secret}), exited=0 if get_ok else 1, stderr="get refused"
            ),
            re.compile(rf".*{docker.CREDENTIAL_HELPER} erase$"): Result(exited=0),
            # util.secret_store_remedy asks the bus which failure this is, so the failure paths
            # below reach dbus-send too. Answering "nobody owns the name" keeps the remedy on its
            # install-or-start branch, which is what a store that refused a write looks like.
            re.compile(r"^dbus-send .*org\.freedesktop\.secrets$"): Result(
                stdout=f"   boolean {'true' if secrets_owned else 'false'}\n", exited=0
            ),
        },
        repeat=True,
    )


def test_write_creds_store_keeps_every_other_key(docker_config):
    """The whole risk of this write: the same file holds docker's own `auths` and settings, so a
    replace rather than a merge silently destroys a credential."""
    docker_config.write_text(
        json.dumps({"auths": {"registry.example": {"auth": "x"}}, "HttpHeaders": {"a": "b"}}),
        encoding="utf-8",
        newline="\n",
    )

    assert docker._write_creds_store() is True

    written = cast(util.JsonObject, json.loads(docker_config.read_text(encoding="utf-8")))
    assert written["credsStore"] == docker.CREDS_STORE
    assert written["auths"] == {"registry.example": {"auth": "x"}}
    assert written["HttpHeaders"] == {"a": "b"}


@posix_only("checks POSIX mode 0600, which Windows does not keep")
def test_write_creds_store_creates_the_file_unreadable_by_anyone_else(docker_config):
    assert docker._write_creds_store() is True
    assert docker_config.stat().st_mode & 0o777 == 0o600


def test_write_creds_store_reports_no_change_when_already_set(docker_config):
    docker_config.write_text(json.dumps({"credsStore": docker.CREDS_STORE}), encoding="utf-8", newline="\n")
    assert docker._write_creds_store() is False


def test_plaintext_auth_count_counts_only_entries_that_carry_a_secret():
    """An empty `auths` entry is what docker leaves after a logout under a credsStore, so counting
    the whole mapping would report a credential that is not there — and would go on reporting one
    forever after a successful migration, which is how a warning stops being read."""
    config: util.JsonObject = {
        "auths": {"a.example": {"auth": "eA=="}, "b.example": {}, "c.example": {"identitytoken": "t"}}
    }
    assert docker.plaintext_auth_count(config) == 2
    assert docker.plaintext_auth_count({}) == 0


def test_purge_keeps_an_email_entry_and_drops_an_empty_one(docker_config):
    """Both halves are read from docker/cli rather than assumed. `nativeStore.Store` blanks the
    secret and saves the remainder to keep the email, so a secretless entry with an email is a live
    helper-backed login's own bookkeeping. An entry holding nothing is residue with no secret, no
    email and no purpose."""
    docker_config.write_text(
        json.dumps(
            {
                "credsStore": docker.CREDS_STORE,
                "auths": {"a.example": {"auth": "eA==", "email": "x@y"}, "b.example": {}},
                "HttpHeaders": {"a": "b"},
            }
        ),
        encoding="utf-8",
        newline="\n",
    )

    assert docker._purge_plaintext_auths() == (1, 1)

    written = cast(util.JsonObject, json.loads(docker_config.read_text(encoding="utf-8")))
    auths = cast(util.JsonObject, written["auths"])
    assert auths["a.example"] == {"email": "x@y"}
    assert "b.example" not in auths
    assert written["credsStore"] == docker.CREDS_STORE
    assert written["HttpHeaders"] == {"a": "b"}


def test_purge_removes_an_entry_it_emptied_itself(docker_config):
    """`docker logout` deletes the entry — `nativeStore.Erase` erases from the helper and then
    delegates to `fileStore.Erase`, which is a `delete()` on the map. An entry stripped of its secret
    and left in place is a state docker never produces."""
    docker_config.write_text(json.dumps({"auths": {"a.example": {"auth": "eA=="}}}), encoding="utf-8", newline="\n")

    assert docker._purge_plaintext_auths() == (1, 1)

    assert cast(util.JsonObject, json.loads(docker_config.read_text(encoding="utf-8")))["auths"] == {}


def test_purge_is_a_no_op_when_there_is_nothing_to_remove(docker_config):
    docker_config.write_text(json.dumps({"auths": {"a.example": {"email": "x@y"}}}), encoding="utf-8", newline="\n")
    assert docker._purge_plaintext_auths() == (0, 0)


def test_configure_credential_store_leaves_plaintext_alone_by_default(docker_config, monkeypatch):
    """Removing a credential takes away access the user may not be able to get back, so the default
    reports and stops. `~/.agents/AGENTS.md` reserves the opt-in flag shape for exactly this case."""
    monkeypatch.setattr(util, "command_exists", lambda _cmd: True)
    docker_config.write_text(json.dumps({"auths": {"a.example": {"auth": "eA=="}}}), encoding="utf-8", newline="\n")

    docker.configure_credential_store(_round_trip_context())

    assert (
        docker.plaintext_auth_count(cast(util.JsonObject, json.loads(docker_config.read_text(encoding="utf-8")))) == 1
    )


def test_configure_credential_store_purges_only_when_asked(docker_config, monkeypatch):
    monkeypatch.setattr(util, "command_exists", lambda _cmd: True)
    docker_config.write_text(json.dumps({"auths": {"a.example": {"auth": "eA=="}}}), encoding="utf-8", newline="\n")

    docker.configure_credential_store(_round_trip_context(), purge_plaintext=True)

    assert (
        docker.plaintext_auth_count(cast(util.JsonObject, json.loads(docker_config.read_text(encoding="utf-8")))) == 0
    )


def test_purge_cannot_run_when_the_store_did_not_answer(docker_config, monkeypatch):
    """The ordering that matters: a machine whose keyring is locked must not lose the one copy of a
    credential to a flag that was meant to tidy up after a working migration."""
    monkeypatch.setattr(util, "command_exists", lambda _cmd: True)
    docker_config.write_text(json.dumps({"auths": {"a.example": {"auth": "eA=="}}}), encoding="utf-8", newline="\n")

    with pytest.raises(Exit):
        docker.configure_credential_store(_round_trip_context(store_ok=False), purge_plaintext=True)

    assert (
        docker.plaintext_auth_count(cast(util.JsonObject, json.loads(docker_config.read_text(encoding="utf-8")))) == 1
    )


def test_round_trip_passes_when_the_store_returns_what_was_stored():
    assert docker._credential_round_trip(_round_trip_context()) is None


def test_round_trip_fails_when_the_store_returns_a_different_secret():
    """The failure a `which` check cannot see: the helper runs, the store answers, and what comes
    back is not what went in."""
    reason = docker._credential_round_trip(_round_trip_context(secret="something-else"))
    assert reason is not None
    assert "different secret" in reason


def test_round_trip_fails_when_the_store_refuses():
    assert "store" in str(docker._credential_round_trip(_round_trip_context(store_ok=False)))
    assert "get" in str(docker._credential_round_trip(_round_trip_context(get_ok=False)))


def test_configure_credential_store_writes_nothing_when_the_helper_is_missing(docker_config, monkeypatch):
    """A headless machine legitimately has no helper — the `workstation` tag excludes the package.
    Saying so is the requirement; silently leaving credentials in a file is what this task ends."""
    monkeypatch.setattr(util, "command_exists", lambda _cmd: False)

    docker.configure_credential_store(MockContext())

    assert not docker_config.exists()


def test_configure_credential_store_refuses_to_write_when_the_store_does_not_answer(docker_config, monkeypatch):
    """Fails loudly rather than degrading: oras selects a secretservice store without checking that
    it works, so a half-configured machine fails every registry push as though the password were
    wrong."""
    monkeypatch.setattr(util, "command_exists", lambda _cmd: True)

    with pytest.raises(Exit):
        docker.configure_credential_store(_round_trip_context(store_ok=False))

    assert not docker_config.exists()


def test_configure_credential_store_sets_the_key_when_the_store_answers(docker_config, monkeypatch):
    monkeypatch.setattr(util, "command_exists", lambda _cmd: True)

    docker.configure_credential_store(_round_trip_context())

    assert json.loads(docker_config.read_text(encoding="utf-8"))["credsStore"] == docker.CREDS_STORE


def test_proxy_dropin_sets_both_schemes():
    dropin = docker._proxy_dropin("http://127.0.0.1:3128", None)
    assert 'Environment="HTTP_PROXY=http://127.0.0.1:3128"' in dropin
    assert 'Environment="HTTPS_PROXY=http://127.0.0.1:3128"' in dropin
    assert "NO_PROXY" not in dropin


def test_proxy_dropin_carries_the_bypass_list_when_there_is_one():
    assert 'Environment="NO_PROXY=registry.internal"' in docker._proxy_dropin("http://p:3128", "registry.internal")


def test_container_proxy_leaves_credentials_in_place():
    # The merge writes into a file that can hold every registry credential on the machine, so
    # replacing rather than merging would log the user out of everything.
    existing = cast(util.JsonObject, {"credsStore": "secretservice", "auths": {"registry.example": {}}})
    updated = docker._with_container_proxy(existing, "http://172.17.0.1:3128", None)
    assert updated["credsStore"] == "secretservice"
    assert updated["auths"] == {"registry.example": {}}
    assert cast(util.JsonObject, cast(util.JsonObject, updated["proxies"])["default"])["httpProxy"] == (
        "http://172.17.0.1:3128"
    )


def test_container_proxy_keeps_a_sibling_proxy_entry():
    existing = cast(util.JsonObject, {"proxies": {"registry.example": {"httpProxy": "http://other:8080"}}})
    updated = docker._with_container_proxy(existing, "http://172.17.0.1:3128", "localhost")
    proxies = cast(util.JsonObject, updated["proxies"])
    assert "registry.example" in proxies
    assert cast(util.JsonObject, proxies["default"])["noProxy"] == "localhost"


def test_registry_names_that_may_become_a_path():
    assert docker._REGISTRY_RE.match("registry.example.com")
    assert docker._REGISTRY_RE.match("registry.example.com:5000")
    # These reach a shell as a path under /etc/docker/certs.d, so a value that is not a host is a
    # refusal rather than a directory.
    assert not docker._REGISTRY_RE.match("../../etc/ssl")
    assert not docker._REGISTRY_RE.match("registry.example.com:5000; rm -rf /")
    assert not docker._REGISTRY_RE.match("")


@posix_only("the Secret Service answers over a D-Bus session bus, which Windows does not have")
def test_store_failure_names_the_state_the_bus_reports_rather_than_guessing(docker_config, monkeypatch):
    # The message used to say the keyring is "usually" locked or not running. On a machine where a
    # Secret Service is answering, "not running" is wrong and unlocking is the whole fix; the same
    # message was the mirror of proxy.py's, which used to name only the opposite case.
    monkeypatch.setattr(util, "command_exists", lambda _cmd: True)

    with pytest.raises(Exit) as excinfo:
        docker.configure_credential_store(_round_trip_context(store_ok=False, secrets_owned=True))

    message = str(excinfo.value)
    assert "not missing" in message
    assert "--unlock" in message


def test_a_store_that_never_answers_is_given_up_on(monkeypatch):
    """A window asking for a new keyring's password held up a whole unattended installation."""

    def run(command: str, **options: object) -> Result:
        assert options["timeout"] == docker._STORE_SECONDS
        raise CommandTimedOut(Result(command=command), timeout=docker._STORE_SECONDS)

    context = MockContext()
    monkeypatch.setattr(context, "run", run)
    assert "no answer in" in str(docker._credential_round_trip(context))


def test_setup_goes_on_without_a_store(monkeypatch, capsys):
    def fails(_c: object) -> None:
        raise Exit("the store did not answer")

    monkeypatch.setattr(docker, "configure_credential_store", fails)
    docker.configure_credential_store_in_setup(MockContext())
    assert "did not answer" in capsys.readouterr().out
