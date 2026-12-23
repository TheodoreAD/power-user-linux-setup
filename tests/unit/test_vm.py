import shutil
import subprocess
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET

import pycdlib
import pytest
from invoke import Exit

from tasks import vm

_REPO = Path(__file__).parents[2]
_NS = {"u": "urn:schemas-microsoft-com:unattend"}


def _read(iso_path: Path, **where: str) -> bytes:
    iso = pycdlib.PyCdlib()
    iso.open(str(iso_path))
    out = BytesIO()
    iso.get_file_from_iso_fp(out, **where)
    iso.close()
    return out.getvalue()


def test_an_answer_disc_reads_back_under_both_kinds_of_name(tmp_path: Path):
    disc = tmp_path / "answers.iso"
    vm.write_iso(disc, "CIDATA", {"user-data": b"one", "meta-data": b"two"})

    assert _read(disc, rr_path="/user-data") == b"one"
    assert _read(disc, joliet_path="/meta-data") == b"two"
    assert b"CIDATA" in disc.read_bytes()[0x8000:0x8800]


def test_the_ubuntu_answers_carry_the_key_and_stay_a_cloud_config():
    user_data = vm.linux_answers("ssh-ed25519 AAAA pulse-vm\n")["user-data"].decode()

    assert user_data.startswith("#cloud-config\n")
    assert "- ssh-ed25519 AAAA pulse-vm\n" in user_data
    assert "__SSH_PUBLIC_KEY__" not in user_data


def test_windows_tests_run_as_an_account_that_is_not_an_admin():
    root = ET.fromstring(vm.windows_answers()["autounattend.xml"])
    accounts = root.iterfind(".//u:LocalAccount", _NS)
    groups = {a.findtext("u:Name", "", _NS): a.findtext("u:Group", "", _NS) for a in accounts}

    assert groups == {"setup": "Administrators", "tester": "Users"}
    commands = [c.text or "" for c in root.iterfind(".//u:FirstLogonCommands//u:CommandLine", _NS)]
    assert any("DefaultUserName" in c and "/d tester" in c for c in commands)
    assert commands[-1].startswith("shutdown.exe /s")
    assert not any("powershell" in c.lower() for c in commands)


def test_the_checksum_is_the_one_listed_for_that_exact_file():
    sums = "aaa *noble.img.manifest\nbbb *noble.img\n"

    assert vm.expected_sha256(sums, "noble.img") == "bbb"
    with pytest.raises(Exit):
        _ = vm.expected_sha256(sums, "other.img")


def test_the_directory_comes_from_the_config_file_when_there_is_one(tmp_path: Path):
    config = tmp_path / "vm.toml"
    assert vm.vm_dir(config) == vm._DEFAULT_DIR

    _ = config.write_text('dir = "D:/pulse-vm"\n', encoding="utf-8", newline="\n")
    assert vm.vm_dir(config) == Path("D:/pulse-vm")


@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="needs Windows PowerShell 5.1")
def test_every_powershell_file_parses_under_windows_powershell():
    """5.1 is the only PowerShell every Windows has. It reads a file without a BOM in the machine's
    own code page, so anything beyond ASCII would change on the way in."""
    scripts = sorted((_REPO / "config").glob("*.ps1"))
    assert scripts
    for script in scripts:
        assert script.read_bytes().isascii(), f"{script.name} has a character beyond ASCII"
    paths = ",".join(f"'{script}'" for script in scripts)
    check = (
        f"foreach ($f in @({paths})) {{ $t = $null; $e = $null; "
        "[void][System.Management.Automation.Language.Parser]::ParseFile($f, [ref]$t, [ref]$e); "
        'foreach ($x in $e) { "$f $($x.Extent.StartLineNumber): $($x.Message)" } }'
    )
    command = ["powershell.exe", "-NoProfile", "-Command", check]
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=True)
    assert result.stdout.strip() == ""
