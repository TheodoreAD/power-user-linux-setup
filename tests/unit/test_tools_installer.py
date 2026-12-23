"""Unit tests for the `installer` method in tasks/tools.py: a Windows installer runs only with the right hash."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from invoke import Context, Exit

from tasks import tools, util, windows

_PROGRAM = b"not really a program"
_GOOD = hashlib.sha256(_PROGRAM).hexdigest()
_CFG: util.PackageConfig = {
    "release_url": "https://vendor.example/latest",
    "url_field": "app.0.link",
    "sha256_field": "app.0.sum",
    "installer_args": ["/S"],
}


@pytest.fixture
def ran(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """The installers that were started; one that was counts as installed."""
    started: list[list[str]] = []
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(windows, "user_environment", dict)
    monkeypatch.setattr(tools, "_check_tool", lambda _name, _cfg: bool(started))
    monkeypatch.setattr(subprocess, "run", lambda command, **_: started.append(command[1:]))
    return started


def _vendor(monkeypatch: pytest.MonkeyPatch, published: str) -> None:
    pages = {
        "https://vendor.example/latest": json.dumps(
            {"app": [{"link": "https://vendor.example/setup.exe", "sum": published}]}
        ).encode(),
        "https://vendor.example/setup.exe": _PROGRAM,
        "https://vendor.example/sum": f"{_GOOD.upper()} *setup.exe\n".encode(),
    }

    def download(url: str, target: Path) -> bool:
        _ = target.write_bytes(pages[url])
        return True

    monkeypatch.setattr(tools, "_windows_download", download)


@pytest.mark.parametrize("published", [_GOOD, "https://vendor.example/sum"])
def test_an_installer_with_the_published_hash_runs_once(monkeypatch, ran: list[list[str]], published: str):
    _vendor(monkeypatch, published)
    tools._install_program(Context(), "app", _CFG)
    tools._install_program(Context(), "app", _CFG)
    assert ran == [["/S"]]


@pytest.mark.parametrize("published", ["0" * 64, ""])
def test_any_other_download_is_not_run(monkeypatch, ran: list[list[str]], published: str):
    _vendor(monkeypatch, published)
    with pytest.raises(Exit, match="published hash"):
        tools._install_program(Context(), "app", _CFG)
    assert ran == []
