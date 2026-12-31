"""No shell script pipes a download into a shell: the pipeline reports the shell's status, and a
server's error page runs as the script."""

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SCRIPTS = sorted([*_ROOT.glob("*.sh"), *_ROOT.glob("config/**/*.sh"), *_ROOT.glob(".github/*.sh")])
_PIPED = re.compile(r"\b(curl|wget)\b[^|#]*\|\s*(sudo\s+)?(ba)?sh\b")


@pytest.mark.parametrize("script", _SCRIPTS, ids=[script.name for script in _SCRIPTS])
def test_no_download_is_piped_into_a_shell(script: Path):
    lines = script.read_text(encoding="utf-8").splitlines()

    assert [line for line in lines if not line.lstrip().startswith("#") and _PIPED.search(line)] == []
