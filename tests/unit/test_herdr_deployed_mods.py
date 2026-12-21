"""This repo's own Herdr mods, deployed the way `inv herdr.install_mods` deploys them, then checked by
the real `herdr-app check`.

`test_herdr.py` records the `herdr-app check` command instead of running it, because most of what
`install_mods` does needs the network. The deploy of this repo's own files does not, and what it
produces is what the app loads: the synced `shared/` copies, the spirit copied in beside the views,
the `mod.json`. A mod that passes the Node tests can still fail here (a module the engine cannot
resolve, a file the deploy left out), so this is the one test that loads the deployed folder in
Herdr's own engine. Skipped where `herdr-app` is not installed.
"""

import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

from tasks import deploy, herdr

pytestmark = pytest.mark.skipif(shutil.which("herdr-app") is None, reason="herdr-app is not installed")


@pytest.fixture(scope="module")
def deployed(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Path]:
    """A scratch app home with this repo's files deployed into it; the real one is never touched."""
    home = tmp_path_factory.mktemp("herdr-app")
    (home / "mods").mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(herdr, "APP_HOME", home)
        patch.setattr(herdr, "MODS_DIR", home / "mods")
        patch.setattr(deploy, "_MANIFEST", home / "state" / "deployed.json")
        for managed in herdr.managed_files():
            managed.path.parent.mkdir(parents=True, exist_ok=True)
            deploy.deploy(managed)
        yield home


@pytest.mark.parametrize("mod", herdr.own_mod_names())
def test_a_deployed_own_mod_passes_herdr_apps_own_check(deployed: Path, mod: str) -> None:
    done = subprocess.run(
        ["herdr-app", "check", str(deployed / "mods" / mod)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=120,
    )

    assert done.returncode == 0, done.stdout + done.stderr
    assert "error" not in (done.stdout + done.stderr).lower()
