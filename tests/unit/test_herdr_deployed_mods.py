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

ANSWER_SECONDS = 30
ATTEMPTS = 3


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


def _app_check(mod: Path, output: Path) -> tuple[int, str]:
    """The exit code and the words of `herdr-app check`, which answers in about a second.

    On Windows a check now and then says nothing and does not end, whichever mod it was given (seen three
    times on 2026-12-22, with other work running on the machine; the cause was not found, and the same check
    passes when started again). Even killed, such a process can take minutes to go. So a check that gives
    no answer is started again, and nothing waits for the dead one: its output goes to a file, because a
    pipe would be held open until it is gone.

    One answer is asked for again too: `interrupted`, a render cut off at about 50 ms of wall clock, which
    a starved machine does to any mod. A mod that is too slow by itself is cut off every time."""
    for attempt in range(ATTEMPTS):
        said = output / f"check-{mod.name}-{attempt}.txt"
        with said.open("wb") as sink:
            process = subprocess.Popen(["herdr-app", "check", str(mod)], stdout=sink, stderr=sink)
        try:
            code = process.wait(timeout=ANSWER_SECONDS)
        except subprocess.TimeoutExpired:
            process.kill()
            continue
        words = said.read_text(encoding="utf-8")
        if not words.startswith("interrupted") or attempt == ATTEMPTS - 1:
            return code, words
    pytest.fail(f"herdr-app check gave no answer in {ANSWER_SECONDS} s, {ATTEMPTS} times")


@pytest.mark.parametrize("mod", herdr.own_mod_names())
def test_a_deployed_own_mod_passes_herdr_apps_own_check(deployed: Path, tmp_path: Path, mod: str) -> None:
    code, said = _app_check(deployed / "mods" / mod, tmp_path)

    assert code == 0, said
    assert "error" not in said.lower()
