"""Unit tests for the raw DNS query packet builder (now tasks/netdoctor.py's, still exercised
here alongside tasks/wsl.py's own pure helpers) (builds a raw DNS query packet in memory — no
socket I/O) and _parse_tristate (the --dns/--wslg yes/no override parser — no subprocess/file
I/O). See tests/README.md.
"""

import struct
from dataclasses import replace
from pathlib import Path

import pytest
from invoke import Context

from tasks import deploy, util, wsl
from tasks.netdoctor import dns_query_packet as _dns_query_packet
from tasks.wsl import _parse_tristate


def test_dns_query_packet_header_round_trips_query_id():
    packet = _dns_query_packet("archive.ubuntu.com", query_id=0x1234)
    query_id, flags, qdcount, ancount, nscount, arcount = struct.unpack(">HHHHHH", packet[:12])
    assert query_id == 0x1234
    assert flags == 0x0100
    assert (qdcount, ancount, nscount, arcount) == (1, 0, 0, 0)


def test_dns_query_packet_encodes_qname_labels():
    packet = _dns_query_packet("archive.ubuntu.com", query_id=0)
    question = packet[12:]
    assert question == b"\x07archive\x06ubuntu\x03com\x00" + struct.pack(">HH", 1, 1)


def test_dns_query_packet_single_label_hostname():
    packet = _dns_query_packet("localhost", query_id=0)
    assert packet[12:] == b"\x09localhost\x00" + struct.pack(">HH", 1, 1)


@pytest.mark.parametrize("value", ["yes", "true", "1"])
def test_parse_tristate_truthy_values(value):
    assert _parse_tristate(value, "dns") is True


@pytest.mark.parametrize("value", ["no", "false", "0"])
def test_parse_tristate_falsy_values(value):
    assert _parse_tristate(value, "dns") is False


def test_parse_tristate_rejects_unknown_value_with_flag_name_in_message():
    with pytest.raises(RuntimeError, match=r"--wslg must be auto, yes, or no \(got 'maybe'\)"):
        _parse_tristate("maybe", "wslg")


@pytest.fixture
def distro(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """A WSL home folder under tmp_path, with Windows and xdg-mime in reach. Returns the programs run."""
    ran: list[list[str]] = []
    wrapper = replace(wsl.BROWSER_WRAPPER, path=tmp_path / ".local" / "bin" / "windows-browser")
    monkeypatch.setattr(wsl, "BROWSER_WRAPPER", wrapper)
    monkeypatch.setattr(wsl, "BROWSER_DESKTOP", tmp_path / "windows-browser.desktop")
    monkeypatch.setattr(wsl, "BROWSER_DOTFILES", (tmp_path / ".zshenv", tmp_path / ".bashrc"))
    monkeypatch.setattr(deploy, "_MANIFEST", tmp_path / "manifest.json")
    monkeypatch.setattr(util, "is_wsl", lambda: True)
    monkeypatch.setattr(util, "DRY_RUN", False)
    monkeypatch.setattr(util, "command_exists", lambda _name: True)
    monkeypatch.setattr(wsl.shutil, "which", lambda name: f"/bin/{name}")
    monkeypatch.setattr(wsl.subprocess, "run", lambda args, **_: ran.append(args))
    return ran


def test_windows_browser_is_deployed_and_named_once(distro: list[list[str]], tmp_path: Path):
    _ = (tmp_path / ".bashrc").write_text("alias ll='ls -l'\n", encoding="utf-8")
    wsl.use_windows_browser(Context())
    wsl.use_windows_browser(Context())
    export = f'export BROWSER="{wsl.BROWSER_WRAPPER.path}"'
    assert wsl.BROWSER_WRAPPER.path.read_bytes() == deploy.expected_bytes(wsl.BROWSER_WRAPPER)
    assert (tmp_path / ".zshenv").read_text(encoding="utf-8").count(export) == 1
    bashrc = (tmp_path / ".bashrc").read_text(encoding="utf-8")
    assert bashrc.startswith("alias ll='ls -l'\n")
    assert bashrc.count(export) == 1
    assert f"Exec={wsl.BROWSER_WRAPPER.path} %u" in wsl.BROWSER_DESKTOP.read_text(encoding="utf-8")
    assert distro[0] == ["xdg-mime", "default", "windows-browser.desktop", *wsl._SCHEMES]


def test_windows_browser_changes_nothing_without_windows(
    distro: list[list[str]], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(wsl.shutil, "which", lambda _name: None)
    monkeypatch.setattr(wsl, "_POWERSHELL", tmp_path / "absent")
    wsl.use_windows_browser(Context())
    assert not list(tmp_path.iterdir())
    assert not distro
