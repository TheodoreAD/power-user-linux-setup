import re
from pathlib import Path

_ROOT = Path(__file__).parents[2]


def test_the_by_hand_page_names_every_command_next_steps_prints():
    source = (_ROOT / "tasks" / "next_steps.py").read_text(encoding="utf-8")
    page = (_ROOT / "docs" / "by-hand.md").read_text(encoding="utf-8")
    runs: list[str] = re.findall(r"\binv ((?:[a-z]+\.[a-z-]+ ?)+)", source)
    names = {name for run in runs for name in run.split()} | {"gh auth login"}

    assert "ssh.add" in names
    assert sorted(name for name in names if name not in page) == []
