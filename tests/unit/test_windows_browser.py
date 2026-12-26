"""config/wsl/windows-browser.py, with a stand-in for the Windows side. See tests/README.md."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).parent.parent.parent / "config" / "wsl" / "windows-browser.py"
_spec = importlib.util.spec_from_file_location("windows_browser", _SCRIPT)
assert _spec is not None
assert _spec.loader is not None
windows_browser = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(windows_browser)


class _Windows:
    """Takes PowerShell's place and remembers what it was started with."""

    def __init__(self, returncode: int = 0, error: Exception | None = None) -> None:
        self.returncode, self.error = returncode, error
        self.arguments: list[str] = []
        self.env: dict[str, str] = {}

    def __call__(self, arguments: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        if self.error:
            raise self.error
        self.arguments, self.env = arguments, options["env"]  # type: ignore[assignment]
        return subprocess.CompletedProcess(arguments, self.returncode)


@pytest.fixture
def windows(monkeypatch: pytest.MonkeyPatch) -> _Windows:
    fake = _Windows()
    monkeypatch.setattr(windows_browser.subprocess, "run", fake)
    return fake


@pytest.mark.parametrize(
    ("given", "arrives"),
    [
        ("https://example.com/?a=1&b=2", "https://example.com/?a=1&b=2"),
        ("https://example.com/a%20b?x=%26", "https://example.com/a%20b?x=%26"),
        ("https://example.com/a b", "https://example.com/a%20b"),
        ('https://example.com/?q="x" --flag', "https://example.com/?q=%22x%22%20--flag"),
        ("https://example.com/?q='x'", "https://example.com/?q='x'"),
        ("https://example.com/??&&$(calc)", "https://example.com/??&&$(calc)"),
        ("HTTP://localhost:5173/callback?code=x", "HTTP://localhost:5173/callback?code=x"),
    ],
)
def test_the_address_arrives_whole_and_outside_the_command(windows: _Windows, given: str, arrives: str):
    assert windows_browser.main([given]) == 0
    assert windows.env["WINDOWS_BROWSER_URL"] == arrives
    assert windows.arguments[-2:] == ["-Command", windows_browser._OPEN]


def test_an_existing_wslenv_is_kept(windows: _Windows, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("WSLENV", "WT_SESSION:")
    _ = windows_browser.main(["https://example.com"])
    assert windows.env["WSLENV"] == "WT_SESSION::WINDOWS_BROWSER_URL/w"


@pytest.mark.parametrize(
    "arguments",
    [
        [],
        ["https://a.example", "https://b.example"],
        ["file:///etc/passwd"],
        ["C:\\Windows\\System32\\calc.exe"],
        ["calc.exe"],
        ["ms-settings:display"],
        ["javascript:alert(1)"],
        [" https://example.com"],
        ["https:example.com"],
        ["https://"],
        ["https://[broken"],
        ["https://example.com/\ncalc"],
        ["--new-window"],
    ],
)
def test_anything_but_one_web_address_is_refused(
    windows: _Windows, capsys: pytest.CaptureFixture[str], arguments: list[str]
):
    assert windows_browser.main(arguments) == 2
    assert not windows.arguments
    assert "one http or https address" in capsys.readouterr().err


@pytest.mark.parametrize(
    "fake",
    [
        _Windows(returncode=1),
        _Windows(error=OSError("Exec format error")),
        _Windows(error=subprocess.TimeoutExpired("powershell.exe", 30)),
    ],
    ids=["refused-by-windows", "interop-off", "no-answer"],
)
def test_without_windows_the_address_is_printed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], fake: _Windows
):
    monkeypatch.setattr(windows_browser.subprocess, "run", fake)
    assert windows_browser.main(["https://example.com/?a=1&b=2"]) == 1
    assert "\nhttps://example.com/?a=1&b=2\n" in capsys.readouterr().err


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in is a shell script")
def test_started_as_a_program(tmp_path: Path):
    seen = tmp_path / "seen"
    stand_in = tmp_path / "powershell.exe"
    _ = stand_in.write_text(f'#!/bin/sh\nprintf %s "$WINDOWS_BROWSER_URL" > "{seen}"\n', encoding="utf-8")
    stand_in.chmod(0o755)
    done = subprocess.run(
        [sys.executable, str(_SCRIPT), "https://example.com/?a=1&b=2"],
        env={**os.environ, "PATH": str(tmp_path)},
        check=False,
        timeout=30,
    )
    assert done.returncode == 0
    assert seen.read_text(encoding="utf-8") == "https://example.com/?a=1&b=2"
