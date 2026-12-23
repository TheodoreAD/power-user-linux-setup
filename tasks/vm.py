"""Clean virtual machines for testing this repo: Windows 11 as a standard user, and Ubuntu.

Hyper-V hosts both, on a Windows PC. Why Hyper-V, and what each guest is for, is in
plans/2026-12-23-spowse-on-windows-and-test-vms.md. This module gets the installation images and
writes the small disc that answers each installer's questions; config/vm/ holds the answers.

Everything lands in one directory outside the repo, several gigabytes of it. `dir` in
~/.config/power-user-linux-setup/vm.toml names it, else ~/.cache/power-user-linux-setup/vm.
"""

import hashlib
import subprocess
import tomllib
from io import BytesIO
from pathlib import Path
from typing import cast

from invoke import Context, Exit, task

from . import util

_CONFIG = util.PULSE_CONFIG_DIR / "vm.toml"
_DEFAULT_DIR = Path.home() / ".cache" / "power-user-linux-setup" / "vm"
_ANSWERS = Path(__file__).parent.parent / "config" / "vm"

UBUNTU_IMAGE = "noble-server-cloudimg-amd64.img"
_UBUNTU_BASE = "https://cloud-images.ubuntu.com/noble/current"
# Windows 11 Enterprise evaluation, en-US x64, from Microsoft's evaluation center. The link follows
# the current release; Microsoft publishes no checksum beside it, so HTTPS is what vouches for it.
WINDOWS_ISO = "windows-11-enterprise-eval.iso"
_WINDOWS_URL = "https://go.microsoft.com/fwlink/?linkid=2382600&clcid=0x409&culture=en-us&country=us"


def vm_dir(config: Path = _CONFIG) -> Path:
    if not config.is_file():
        return _DEFAULT_DIR
    configured = cast(object, tomllib.loads(config.read_text(encoding="utf-8")).get("dir"))
    if not isinstance(configured, str):
        raise Exit(f'[vm] {config} needs a line such as dir = "D:/pulse-vm"')
    return Path(configured).expanduser()


def _download(url: str, dest: Path) -> None:
    """To a `.part` file first, so an interrupted download never looks like a finished one."""
    part = dest.with_name(dest.name + ".part")
    print(f"[vm] downloading {dest.name}")
    done = subprocess.run(["curl", "-fsSL", "--retry", "5", "-C", "-", "-o", str(part), url], check=False)
    if done.returncode:
        raise Exit(f"[vm] downloading {url} failed (curl exit {done.returncode}); run it again to resume")
    _ = part.replace(dest)


def expected_sha256(sums: str, name: str) -> str:
    """The digest for `name` in a SHA256SUMS file, whose lines read `<digest> *<name>`."""
    for line in sums.splitlines():
        digest, _, listed = line.partition(" ")
        if listed.strip().lstrip("*") == name:
            return digest
    raise Exit(f"[vm] {name} is not in SHA256SUMS")


@task
@util.dev_only
def fetch_images(c: Context):
    """Download the Ubuntu cloud image and the Windows 11 evaluation ISO. Skips what is there."""
    downloads = vm_dir() / "downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    ubuntu, windows = downloads / UBUNTU_IMAGE, downloads / WINDOWS_ISO
    if not ubuntu.exists():
        _download(f"{_UBUNTU_BASE}/{UBUNTU_IMAGE}", ubuntu)
        sums = downloads / "SHA256SUMS"
        _download(f"{_UBUNTU_BASE}/SHA256SUMS", sums)
        with ubuntu.open("rb") as image:
            actual = hashlib.file_digest(image, "sha256").hexdigest()
        if actual != expected_sha256(sums.read_text(encoding="utf-8"), UBUNTU_IMAGE):
            ubuntu.unlink()
            raise Exit(f"[vm] {UBUNTU_IMAGE} failed its checksum and was deleted; run this again")
    if not windows.exists():
        _download(_WINDOWS_URL, windows)
    print(f"[vm] images ready in {downloads}")


def write_iso(dest: Path, label: str, files: dict[str, bytes]) -> None:
    """A disc holding `files` in its root. Joliet names for Windows, Rock Ridge names for Linux."""
    # Imported here: a dev dependency, and this package must import without the dev group.
    import pycdlib  # noqa: PLC0415

    iso = pycdlib.PyCdlib()
    iso.new(interchange_level=3, joliet=3, rock_ridge="1.09", vol_ident=label)
    for number, (name, content) in enumerate(files.items()):
        # The plain ISO 9660 name allows neither lower case nor a hyphen, and nothing reads it here.
        iso.add_fp(BytesIO(content), len(content), f"/FILE{number}.;1", rr_name=name, joliet_path=f"/{name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    iso.write(str(dest))
    iso.close()


def linux_answers(public_key: str) -> dict[str, bytes]:
    user_data = (_ANSWERS / "user-data.yaml").read_text(encoding="utf-8")
    return {
        "user-data": user_data.replace("__SSH_PUBLIC_KEY__", public_key.strip()).encode(),
        "meta-data": b"instance-id: pulse-linux\nlocal-hostname: pulse-linux\n",
    }


def windows_answers() -> dict[str, bytes]:
    return {name: (_ANSWERS / name).read_bytes() for name in ("autounattend.xml", "finish-setup.ps1")}


@task
@util.dev_only
def render_media(c: Context):
    """Write the two discs that answer the installers' questions, and the key that opens Ubuntu."""
    root = vm_dir()
    root.mkdir(parents=True, exist_ok=True)
    key = root / "id_ed25519"
    if not key.exists():
        # No passphrase, on purpose: it opens a throwaway VM on this PC and nothing else.
        command = ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "pulse-vm", "-f", str(key)]
        _ = subprocess.run(command, check=True)
    public_key = key.with_name("id_ed25519.pub").read_text(encoding="utf-8")
    # cloud-init finds its answers by this label, finish-setup.ps1 is found by the other.
    write_iso(root / "linux-answers.iso", "CIDATA", linux_answers(public_key))
    write_iso(root / "windows-answers.iso", "PULSE", windows_answers())
    print(f"[vm] answer discs written to {root}")
