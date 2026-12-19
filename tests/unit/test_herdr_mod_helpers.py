"""The Python helpers inside the Herdr mods, config/herdr-app/mods/*/*.py, as a set.

A mod runs its helper through `uv run --python '>=3.11'`, and a person or a checklist runs it with
whatever `python3` the machine has. This repo and its test run are on 3.14, so nothing else here
would notice syntax an older interpreter rejects.
"""

import ast
from pathlib import Path

import pytest

_HELPERS = sorted((Path(__file__).parents[2] / "config" / "herdr-app" / "mods").glob("*/*.py"))


@pytest.mark.parametrize("helper", _HELPERS, ids=[p.name for p in _HELPERS])
def test_mod_helper_parses_on_the_oldest_python_it_accepts(helper: Path):
    ast.parse(helper.read_text(encoding="utf-8"), filename=str(helper), feature_version=(3, 11))
