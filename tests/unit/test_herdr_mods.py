"""The JavaScript tests of the Herdr mods (`tests/herdr_mods/`), run under `node --test`.

They are the tests of code that has no Python left, and they have to be part of the same
`inv quality.precommit` run as everything else: a green gate must not be a gate that skipped them.
Node reports each file's results itself, so this runs them as one command and shows its output when
anything fails. Skipped where node is absent.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

_TESTS = Path(__file__).parent.parent / "herdr_mods"


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_node_tests_of_the_herdr_mods_pass():
    files = sorted(str(path) for path in _TESTS.rglob("*.test.js"))
    assert files, "no *.test.js under tests/herdr_mods"

    # `--test-timeout` is what bounds a test that waits on something that never answers.
    done = subprocess.run(
        ["node", "--test", "--test-timeout=60000", *files],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=600,
    )

    assert done.returncode == 0, done.stdout + done.stderr
