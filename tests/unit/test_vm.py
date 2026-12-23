import shutil
import struct
import subprocess
import zlib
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


def test_the_windows_password_is_the_one_the_installer_sets():
    root = ET.fromstring(vm.windows_answers()["autounattend.xml"])
    passwords = {p.findtext("u:Value", "", _NS) for p in root.iterfind(".//u:LocalAccount/u:Password", _NS)}

    assert passwords == {vm._WINDOWS_PASSWORD}


def test_a_quote_inside_a_value_cannot_end_a_powershell_string():
    assert vm.quote("it's $HOME") == "'it''s $HOME'"


@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="needs Windows PowerShell 5.1")
def test_windows_powershell_loads_its_own_modules_when_started_from_powershell_7(monkeypatch, tmp_path: Path):
    module = tmp_path / "Microsoft.PowerShell.Security"
    module.mkdir()
    manifest = "@{ ModuleVersion = '9.0'; PowerShellVersion = '7.0'; CmdletsToExport = 'ConvertTo-SecureString' }"
    _ = (module / "Microsoft.PowerShell.Security.psd1").write_text(manifest, encoding="utf-8")
    monkeypatch.setenv("PSModulePath", str(tmp_path))

    assert vm._powershell("(ConvertTo-SecureString x -AsPlainText -Force).Length").stdout.strip() == "1"


@pytest.mark.skipif(shutil.which("powershell.exe") is None, reason="needs Windows PowerShell 5.1")
def test_a_powershell_error_is_reported_as_text():
    with pytest.raises(Exit, match="no such thing"):
        _ = vm._powershell("throw 'no such thing'")


def test_output_from_windows_is_read_in_whichever_encoding_it_has():
    assert vm.decode("── ok\r\n".encode()) == "── ok\n"
    assert vm.decode("── ok\r\n".encode("cp437")) == "── ok\n"


def test_a_guest_that_does_not_exist_is_refused():
    with pytest.raises(Exit, match="linux or windows"):
        _ = vm._guest("macos")


def test_a_screenshot_keeps_its_colors():
    red, green, blue, white = 0xF800, 0x07E0, 0x001F, 0xFFFF
    image = vm.png(struct.pack("<4H", red, green, blue, white), 2, 2)

    assert image.startswith(b"\x89PNG\r\n\x1a\n")
    size = image.index(b"IDAT")
    (length,) = struct.unpack(">I", image[size - 4 : size])
    rows = zlib.decompress(image[size + 4 : size + 4 + length])
    assert rows == b"\0\xff\0\0\0\xff\0" + b"\0\0\0\xff\xff\xff\xff"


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
