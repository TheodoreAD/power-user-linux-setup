"""No unit test reads this machine's overrides.toml or writes its install record.

Both change what an installer does: a machine that asks for `latest` would otherwise send the suite
to the network, and leave entries in the real record."""

import pytest

from tasks import util, versions


@pytest.fixture(autouse=True)
def _no_machine_versions(monkeypatch, tmp_path_factory):
    folder = tmp_path_factory.mktemp("versions")
    monkeypatch.setattr(util, "OVERRIDES_PATH", folder / "overrides.toml")
    monkeypatch.setattr(versions, "_record_path", lambda: folder / versions.INSTALLED_NAME)
    # Taken now: a test may stub a loader with a plain function, which has no cache to clear.
    clear = (util.load_overrides.cache_clear, util.load_version_overrides.cache_clear)
    for forget in clear:
        forget()
    yield
    for forget in clear:
        forget()
