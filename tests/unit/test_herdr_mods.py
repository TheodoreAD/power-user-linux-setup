"""The Node tests of the Herdr mods' pure modules, run as part of the suite: `node --test tests/herdr_mods/`.

They are JavaScript checked against golden files the Python helpers wrote (`tests/herdr_mods/*/golden/`), so
the gate that already runs pytest runs them too, and a machine without Node skips them.
"""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_node_tests_of_the_herdr_mods_pass():
    done = subprocess.run(
        ["node", "--test", "tests/herdr_mods/"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        timeout=300,
    )

    assert done.returncode == 0, done.stdout + done.stderr
