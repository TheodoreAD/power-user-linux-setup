"""No unit test reads this machine's overrides.toml, its lock or its receipts, or writes any of them.

All of them change what an installer does: a machine that asks for `latest` would otherwise send the
suite to the network, and leave entries in the real record. The shipped lock is out too, or every
version it moves to would break a test; test_lock.py reads the real one."""

import pytest

from tasks import lock, util, versions


@pytest.fixture(autouse=True)
def _no_machine_versions(monkeypatch, tmp_path_factory):
    folder = tmp_path_factory.mktemp("versions")
    monkeypatch.setattr(util, "OVERRIDES_PATH", folder / "overrides.toml")
    monkeypatch.setattr(util, "LOCK_PATH", folder / "setup.lock")
    monkeypatch.setattr(util, "RECEIPTS_PATH", folder / "receipts.json")
    monkeypatch.setattr(util, "OWN_FILES", folder / "home")
    monkeypatch.setattr(lock, "SHIPPED", folder / "shipped.lock")
    monkeypatch.setattr(versions, "_record_path", lambda: folder / versions.INSTALLED_NAME)
    # Taken now: a test may stub a loader with a plain function, which has no cache to clear.
    clear = (util.load_overrides.cache_clear, util.load_version_overrides.cache_clear)
    for forget in clear:
        forget()
    yield
    for forget in clear:
        forget()
