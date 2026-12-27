"""Clean virtual machines for testing this repo: Windows 11 as a standard user, and Ubuntu with or without GNOME.

Hyper-V hosts both, on a Windows PC. Why Hyper-V, and what each guest is for, is in
plans/2026-12-23-spowse-on-windows-and-test-vms.md. `vm.create` builds a guest from nothing and
keeps a clean checkpoint, `vm.restore` returns to it, and `vm.run` runs something inside.
`vm.screenshot`, `vm.click`, `vm.type` and `vm.key` use a guest the way a person does.
config/vm/ holds the answers to each installer's questions.

Needs membership of the Hyper-V Administrators group, not an elevated prompt.

Everything lands in one directory outside the repo, several gigabytes of it. `dir` in
~/.config/power-user-linux-setup/vm.toml names it, else ~/.cache/power-user-linux-setup/vm.
"""

import base64
import hashlib
import shlex
import shutil
import struct
import subprocess
import time
import tomllib
import zlib
from enum import StrEnum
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
# Ubuntu publishes no VHDX, so qemu-img converts its image. Only that program is taken from here.
QEMU_SETUP = "qemu-setup.exe"
_QEMU_URL = "https://qemu.weilnetz.de/w64/2026/qemu-w64-setup-20261218.exe"
_QEMU_SHA512 = (
    "ce9e978ccf715a9cb987c7097ce7e99eb60567af771672eb215895943e89e3e0"
    "fa86dafa21394cd4dcfcb9b3f796515c43daa3dd1bef8983917bcc0466a6d2c8"
)

_CLEAN = "clean"
_DESKTOP = "desktop"
# Hyper-V's own is 1024x768, too small for many windows.
_SCREEN = (1600, 900)
# In config/vm/autounattend.xml too. No secret: see there.
_WINDOWS_PASSWORD = "pulse-test"


class Guest(StrEnum):
    LINUX = "linux"
    WINDOWS = "windows"

    @property
    def vm(self) -> str:
        return f"pulse-{self}"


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
    """Download the Ubuntu cloud image, the Windows 11 evaluation ISO and QEMU. Skips what is there."""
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
    qemu = downloads / QEMU_SETUP
    if not qemu.exists():
        _download(_QEMU_URL, qemu)
        with qemu.open("rb") as setup:
            actual = hashlib.file_digest(setup, "sha512").hexdigest()
        if actual != _QEMU_SHA512:
            qemu.unlink()
            raise Exit(f"[vm] {QEMU_SETUP} failed its checksum and was deleted; run this again")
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
    return {"autounattend.xml": (_ANSWERS / "autounattend.xml").read_bytes()}


def _public_key(root: Path) -> str:
    """The key that opens the Ubuntu guest, made on first use."""
    key = root / "id_ed25519"
    if not key.exists():
        # No passphrase, on purpose: it opens a throwaway VM on this PC and nothing else.
        command = ["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "pulse-vm", "-f", str(key)]
        _ = subprocess.run(command, check=True)
    return key.with_name("id_ed25519.pub").read_text(encoding="utf-8")


def _guest(name: str) -> Guest:
    try:
        return Guest(name)
    except ValueError:
        raise Exit(f"[vm] no guest called {name}; choose {' or '.join(Guest)}") from None


def quote(value: object) -> str:
    """A PowerShell string that nothing inside `value` can end."""
    return "'" + str(value).replace("'", "''") + "'"


def _powershell(script: str, *, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run `script` in Windows PowerShell on this PC. Encoded, so that no quoting rule applies."""
    if util.current_platform() != util.Platform.WINDOWS:
        raise Exit("[vm] needs Hyper-V, so it runs on native Windows only")
    prelude = (
        "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; "
        "[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)\n"
    )
    # Errors go to stdout as text: on stderr an encoded command writes them as XML.
    whole = f"{prelude}try {{\n{script}\n}} catch {{ $_ | Out-String; exit 1 }}"
    encoded = base64.b64encode(whole.encode("utf-16-le")).decode()
    command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
    done = subprocess.run(
        command,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        env=util.windows_powershell_env(),
    )
    if check and done.returncode:
        raise Exit(f"[vm] PowerShell failed:\n{done.stdout.strip() or done.stderr.strip()}")
    return done


def _state(guest: Guest) -> str:
    """Hyper-V's word for it, such as Off or Running, and empty when there is no such VM."""
    return _powershell(f"Get-VM | Where-Object Name -eq {quote(guest.vm)} | ForEach-Object State").stdout.strip()


def _wait_until_off(guest: Guest, minutes: int) -> None:
    deadline = time.monotonic() + minutes * 60
    while time.monotonic() < deadline:
        if _state(guest) == "Off":
            return
        time.sleep(5)
    raise Exit(f"[vm] {guest.vm} was not ready after {minutes} minutes; `inv vm.screenshot {guest}` shows why")


def _create_linux(root: Path, folder: Path) -> None:
    qemu = root / "qemu"
    if not (qemu / "qemu-img.exe").exists():
        seven_zip = shutil.which("7z")
        if seven_zip is None:
            raise Exit("[vm] 7z is needed to unpack QEMU")
        command = [seven_zip, "x", "-y", f"-o{qemu}", str(root / "downloads" / QEMU_SETUP)]
        _ = subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
    # cloud-init finds its disc by this label. Windows looks for the file on every disc.
    answers = folder / "answers.iso"
    write_iso(answers, "CIDATA", linux_answers(_public_key(root)))
    disk = folder / "disk.vhdx"
    image = root / "downloads" / UBUNTU_IMAGE
    convert = [str(qemu / "qemu-img.exe"), "convert", "-O", "vhdx", "-o", "subformat=dynamic", str(image), str(disk)]
    _ = subprocess.run(convert, check=True)
    # qemu-img writes a sparse file, and Hyper-V refuses to open one.
    _ = subprocess.run(["fsutil", "sparse", "setflag", str(disk), "0"], check=True)
    _ = _powershell(f"""
        $n = {quote(Guest.LINUX.vm)}
        Resize-VHD {quote(disk)} -SizeBytes 40GB
        $null = New-VM $n -Generation 2 -MemoryStartupBytes 4GB -VHDPath {quote(disk)} `
            -Path {quote(root)} -SwitchName 'Default Switch'
        Set-VM $n -ProcessorCount 4 -StaticMemory -AutomaticCheckpointsEnabled $false -CheckpointType Standard
        Set-VMFirmware $n -SecureBootTemplate MicrosoftUEFICertificateAuthority
        Add-VMDvdDrive $n -Path {quote(answers)}
        Start-VM $n
    """)


def _create_windows(root: Path, folder: Path) -> None:
    iso = root / "downloads" / WINDOWS_ISO
    answers = folder / "answers.iso"
    write_iso(answers, "PULSE", windows_answers())
    # The ISO boots only if a key is pressed within a few seconds. A letter, not Enter: a press too
    # many reaches the installer, where Enter chooses Cancel.
    _ = _powershell(f"""
        $n = {quote(Guest.WINDOWS.vm)}
        $null = New-VM $n -Generation 2 -MemoryStartupBytes 8GB -NewVHDPath {quote(folder / "disk.vhdx")} `
            -NewVHDSizeBytes 100GB -Path {quote(root)} -SwitchName 'Default Switch'
        Set-VM $n -ProcessorCount 6 -StaticMemory -AutomaticCheckpointsEnabled $false -CheckpointType Standard
        Set-VMProcessor $n -ExposeVirtualizationExtensions $true
        Set-VMKeyProtector $n -NewLocalKeyProtector
        Enable-VMTPM $n
        Add-VMDvdDrive $n -Path {quote(iso)}
        Add-VMDvdDrive $n -Path {quote(answers)}
        Set-VMFirmware $n -FirstBootDevice (Get-VMDvdDrive $n | Where-Object Path -eq {quote(iso)})
        Start-VM $n
        $vm = Get-CimInstance -Namespace root/virtualization/v2 Msvm_ComputerSystem -Filter "ElementName='$n'"
        foreach ($i in 1..15) {{
            $keyboard = Get-CimAssociatedInstance $vm -ResultClassName Msvm_Keyboard
            if ($keyboard) {{
                $null = Invoke-CimMethod $keyboard -MethodName TypeKey -Arguments @{{ keyCode = [uint32]0x5A }}
            }}
            Start-Sleep -Milliseconds 700
        }}
    """)


@task(positional=["guest"])
@util.dev_only
def create(c: Context, guest: str, replace: bool = False):
    """Build a test VM from nothing, `linux` or `windows`, and keep a clean checkpoint of it."""
    which = _guest(guest)
    root = vm_dir()
    folder = root / which.vm
    if _state(which):
        if not replace:
            raise Exit(f"[vm] {which.vm} exists; --replace deletes it and builds it again")
        _ = _powershell(f"""
            Stop-VM {quote(which.vm)} -TurnOff -Force -WarningAction SilentlyContinue
            Remove-VM {quote(which.vm)} -Force
        """)
    if folder.exists():
        shutil.rmtree(folder)
    fetch_images(c)
    folder.mkdir()
    print(f"[vm] building {which.vm}")
    if which is Guest.LINUX:
        _create_linux(root, folder)
        _wait_until_off(which, minutes=10)
    else:
        _create_windows(root, folder)
        _wait_until_off(which, minutes=60)
    _ = _powershell(f"Checkpoint-VM {quote(which.vm)} -SnapshotName {quote(_CLEAN)}")
    print(f"[vm] {which.vm} is ready, with a clean checkpoint")


def _ssh(command: str) -> list[str]:
    root = vm_dir()
    # The host key is new with every build, and the VM is reachable from this PC only.
    options = ["StrictHostKeyChecking=no", "UserKnownHostsFile=NUL", "LogLevel=ERROR", "IdentitiesOnly=yes"]
    flags = [part for option in [*options, "ConnectTimeout=10"] for part in ("-o", option)]
    # The switch hands out a new address whenever the PC restarts; the name stays.
    return ["ssh", "-i", str(root / "id_ed25519"), *flags, f"tester@{Guest.LINUX.vm}.mshome.net", command]


_WINDOWS_ADMIN = (
    f"$who = [pscredential]::new('setup', (ConvertTo-SecureString {quote(_WINDOWS_PASSWORD)} -AsPlainText -Force))"
)


def _in_windows(block: str, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run a script block as the admin account, over PowerShell Direct, which needs no network."""
    return _powershell(
        f"""
        {_WINDOWS_ADMIN}
        Invoke-Command -VMName {quote(Guest.WINDOWS.vm)} -Credential $who -ScriptBlock {{ {block} }} `
            -ArgumentList @({", ".join(quote(a) for a in arguments)})
        """,
        check=check,
    )


def _ready(guest: Guest) -> bool:
    if guest is Guest.LINUX:
        return subprocess.run(_ssh("true"), capture_output=True, check=False).returncode == 0
    # The desktop of the test account, not just the machine: that is where commands run.
    probe = "Get-Process explorer -IncludeUserName | Where-Object UserName -like '*\\tester' | ForEach-Object Id"
    found = _in_windows(probe, check=False)
    return found.returncode == 0 and bool(found.stdout.strip())


def _start(guest: Guest) -> None:
    if not _state(guest):
        raise Exit(f"[vm] there is no {guest.vm}; `inv vm.create {guest}` builds it")
    if _state(guest) != "Running":
        # On every start, since a checkpoint brings its own size back.
        width, height = _SCREEN
        size = f"-HorizontalResolution {width} -VerticalResolution {height}"
        _ = _powershell(f"""
            if ((Get-VM {quote(guest.vm)}).State -eq 'Off') {{
                Set-VMVideo {quote(guest.vm)} -ResolutionType Single {size}
            }}
            Start-VM {quote(guest.vm)}
        """)
    deadline = time.monotonic() + 300
    while not _ready(guest):
        if time.monotonic() > deadline:
            raise Exit(f"[vm] {guest.vm} did not come up in 5 minutes; see `inv vm.screenshot {guest}`")
        time.sleep(3)


def _restore(guest: Guest, checkpoint: str) -> None:
    _ = _powershell(f"""
        Stop-VM {quote(guest.vm)} -TurnOff -Force -WarningAction SilentlyContinue
        Restore-VMSnapshot -VMName {quote(guest.vm)} -Name {quote(checkpoint)} -Confirm:$false
    """)
    _start(guest)


def _build_desktop() -> None:
    """A second checkpoint of the Ubuntu VM: the clean one with GNOME."""
    print("[vm] installing a desktop, once; it takes about five minutes")
    _restore(Guest.LINUX, _CLEAN)
    with (_ANSWERS / "desktop.sh").open("rb") as script:
        _ = subprocess.run(_ssh("cat > /tmp/desktop.sh"), stdin=script, check=True)
    _ = subprocess.run(_ssh("sudo systemd-run --quiet --unit=pulse-desktop bash /tmp/desktop.sh"), check=True)
    _wait_until_off(Guest.LINUX, minutes=20)
    _ = _powershell(f"Checkpoint-VM {quote(Guest.LINUX.vm)} -SnapshotName {quote(_DESKTOP)}")


def _wait_for_desktop() -> None:
    deadline = time.monotonic() + 120
    while subprocess.run(_ssh("pgrep gnome-shell"), capture_output=True, check=False).returncode:
        if time.monotonic() > deadline:
            raise Exit("[vm] no desktop after 2 minutes; `inv vm.screenshot linux` shows what there is")
        time.sleep(2)


@task(
    positional=["guest"],
    help={"desktop": "For `linux`: a clean Ubuntu with GNOME, signed in. Built the first time it is asked for"},
)
@util.dev_only
def restore(c: Context, guest: str, desktop: bool = False):
    """Return a test VM to its clean checkpoint, dropping everything since, and start it."""
    which = _guest(guest)
    if desktop and which is not Guest.LINUX:
        raise Exit("[vm] --desktop is for linux; windows always has one")
    if desktop:
        listed = _powershell(f"Get-VMSnapshot {quote(which.vm)} | ForEach-Object Name").stdout.split()
        if _DESKTOP not in listed:
            _build_desktop()
        _restore(which, _DESKTOP)
        _wait_for_desktop()
    else:
        _restore(which, _CLEAN)
    print(f"[vm] {which.vm} is clean and running")


# As a scheduled task in the desktop session of `tester`: a remote session is refused that account's
# junctions, which is how Scoop installs. With no input, since the task has a console and a question
# would wait there for good. The policy is left alone too, since `-ExecutionPolicy`
# would be inherited by every child and hide what a real user runs into.
_DESKTOP_RUN = r"""
    param($code)
    $null = New-Item -ItemType Directory -Force C:\pulse
    Set-Content C:\pulse\run.ps1 $code -Encoding UTF8
    # One file for each run, read while shared: a program left running keeps its output open.
    $out = "C:\pulse\out-$([guid]::NewGuid().ToString('N')).txt"
    $inner = 'Invoke-Expression (Get-Content -Raw C:\pulse\run.ps1)'
    $action = New-ScheduledTaskAction -Execute cmd.exe -WorkingDirectory C:\Users\tester `
        -Argument "/c powershell.exe -NoProfile -Command `"$inner`" < NUL > $out 2>&1"
    $who = New-ScheduledTaskPrincipal -UserId tester -LogonType Interactive -RunLevel Limited
    $always = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    $null = Register-ScheduledTask pulse-run -Action $action -Principal $who -Settings $always -Force
    Start-ScheduledTask pulse-run
    do { Start-Sleep 1 } while ((Get-ScheduledTask pulse-run).State -in 'Running', 'Queued')
    $file = [IO.File]::Open($out, 'Open', 'Read', 'ReadWrite')
    $copy = New-Object IO.MemoryStream
    $file.CopyTo($copy)
    $file.Close()
    [Convert]::ToBase64String($copy.ToArray())
    (Get-ScheduledTaskInfo pulse-run).LastTaskResult
"""


def decode(output: bytes) -> str:
    """Text from a Windows guest: UTF-8 from WSL and many tools, the old console code page from the rest."""
    try:
        text = output.decode("utf-8")
    except UnicodeDecodeError:
        text = output.decode("cp437")
    return text.replace("\r\n", "\n")


@task(positional=["guest", "command"])
@util.dev_only
def run(c: Context, guest: str, command: str):
    """Run a command in a test VM as its standard user: bash in `linux`, PowerShell 5.1 in `windows`.

    `@path` instead of a command runs the contents of that file.
    """
    which = _guest(guest)
    if command.startswith("@"):
        command = Path(command[1:]).read_text(encoding="utf-8")
    _start(which)
    if which is Guest.LINUX:
        # SSH hands it to the login shell, which inv setup makes zsh.
        in_bash = _ssh(f"bash -c {shlex.quote(command)}")
        code = subprocess.run(in_bash, check=False, stdin=subprocess.DEVNULL).returncode
    else:
        output, status = _in_windows(_DESKTOP_RUN, command).stdout.splitlines()
        print(decode(base64.b64decode(output)), end="")
        code = int(status)
    if code:
        raise Exit(f"[vm] exit code {code}", code=1)


@task(positional=["guest", "path"])
@util.dev_only
def copy(c: Context, guest: str, path: str):
    """Copy a file from this PC into the home folder of a test VM's standard user."""
    which = _guest(guest)
    source = Path(path).resolve(strict=True)
    _start(which)
    if which is Guest.LINUX:
        with source.open("rb") as content:
            _ = subprocess.run(_ssh(f"cat > {shlex.quote(source.name)}"), stdin=content, check=True)
    else:
        _ = _powershell(f"""
            {_WINDOWS_ADMIN}
            $session = New-PSSession -VMName {quote(which.vm)} -Credential $who
            Copy-Item {quote(source)} -Destination C:\\Users\\tester -ToSession $session -Force
            Remove-PSSession $session
        """)


def png(pixels: bytes, width: int, height: int) -> bytes:
    """A PNG from Hyper-V's thumbnail: two bytes a pixel, five bits red, six green, five blue."""
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        for (pixel,) in struct.iter_unpack("<H", pixels[y * width * 2 : (y + 1) * width * 2]):
            rows += bytes(((pixel >> 11) * 255 // 31, (pixel >> 5 & 63) * 255 // 63, (pixel & 31) * 255 // 31))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    header = chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
    return b"\x89PNG\r\n\x1a\n" + header + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b"")


def _device(guest: Guest, kind: str, script: str) -> str:
    """Run `script` with one of the VM's own devices as `$device`. Hyper-V drives it, so it needs nothing inside."""
    return _powershell(f"""
        $ns = 'root/virtualization/v2'
        $vm = Get-CimInstance -Namespace $ns Msvm_ComputerSystem -Filter "ElementName='{guest.vm}'"
        $device = Get-CimAssociatedInstance $vm -ResultClassName {kind}
        if (-not $device) {{ throw '{guest.vm} is not running' }}
        function Invoke-Device($method, $values) {{
            $done = Invoke-CimMethod $device -MethodName $method -Arguments $values
            if ($done.ReturnValue -ne 0) {{ throw "$method failed: $($done.ReturnValue)" }}
        }}
        {script}
    """).stdout


def _screen(guest: Guest) -> tuple[int, int]:
    size = "$device.CurrentHorizontalResolution; $device.CurrentVerticalResolution"
    width, height = _device(guest, "Msvm_VideoHead", size).split()
    return int(width), int(height)


@task(positional=["guest"])
@util.dev_only
def screenshot(c: Context, guest: str):
    """Save what a test VM shows on its screen. `vm.click` takes its places from this picture."""
    which = _guest(guest)
    width, height = _screen(which)
    pixels = _powershell(f"""
        $ns = 'root/virtualization/v2'
        $vm = Get-CimInstance -Namespace $ns Msvm_ComputerSystem -Filter "ElementName='{which.vm}'"
        $settings = Get-CimAssociatedInstance $vm -ResultClassName Msvm_VirtualSystemSettingData |
            Where-Object VirtualSystemType -eq 'Microsoft:Hyper-V:System:Realized'
        $service = Get-CimInstance -Namespace $ns Msvm_VirtualSystemManagementService
        $shot = Invoke-CimMethod $service -MethodName GetVirtualSystemThumbnailImage -Arguments @{{
            TargetSystem = $settings; WidthPixels = [uint16]{width}; HeightPixels = [uint16]{height} }}
        if ($shot.ReturnValue -ne 0) {{ throw "no picture: $($shot.ReturnValue)" }}
        [Convert]::ToBase64String([byte[]]$shot.ImageData)
    """).stdout
    dest = vm_dir() / f"{which.vm}.png"
    _ = dest.write_bytes(png(base64.b64decode(pixels), width, height))
    print(f"[vm] {dest}")


# A US keyboard, which both guests have: each row's first scan code, its keys, and the same with Shift.
_ROWS = (
    (0x02, "1234567890-=", "!@#$%^&*()_+"),
    (0x10, "qwertyuiop[]", "QWERTYUIOP{}"),
    (0x1E, "asdfghjkl;'`", 'ASDFGHJKL:"~'),
    (0x2B, "\\zxcvbnm,./", "|ZXCVBNM<>?"),
    (0x39, " ", ""),
)
_SCAN_CODES = {
    letter: (first + place, shifted)
    for first, plain, upper in _ROWS
    for shifted, row in ((False, plain), (True, upper))
    for place, letter in enumerate(row)
}
_SHIFT, _UP = 0x2A, 0x80


def scan_codes(text: str) -> list[list[int]]:
    """What a US keyboard sends for each letter of `text`: every key goes down and comes up again."""
    strokes: list[list[int]] = []
    for letter in text:
        if letter not in _SCAN_CODES:
            raise Exit(f"[vm] a US keyboard has no {letter!r}; press Enter and the like with `inv vm.key`")
        code, shifted = _SCAN_CODES[letter]
        stroke = [code, code | _UP]
        strokes.append([_SHIFT, *stroke, _SHIFT | _UP] if shifted else stroke)
    return strokes


@task(name="type", positional=["guest", "text"])
@util.dev_only
def type_text(c: Context, guest: str, text: str):
    """Type text into whatever has the focus on a test VM's screen. `vm.key` presses Enter and the like."""
    which = _guest(guest)
    strokes = ", ".join(quote(",".join(map(str, stroke))) for stroke in scan_codes(text))
    # Key presses, not Hyper-V's TypeText, of which Notepad makes "ppppp" for "Hyper". It loses some of
    # these too, whatever the pause; a console gets every one.
    _ = _device(
        which,
        "Msvm_Keyboard",
        f"""
        foreach ($stroke in @({strokes})) {{
            Invoke-Device TypeScancodes @{{ scancodes = [byte[]]($stroke -split ',') }}
        }}
        """,
    )


# Windows' virtual key codes, which Hyper-V translates for a Linux guest too.
_KEYS = {
    "ctrl": 0x11,
    "alt": 0x12,
    "shift": 0x10,
    "win": 0x5B,
    "enter": 0x0D,
    "tab": 0x09,
    "esc": 0x1B,
    "space": 0x20,
    "backspace": 0x08,
    "delete": 0x2E,
    "printscreen": 0x2C,
    "home": 0x24,
    "end": 0x23,
    "pageup": 0x21,
    "pagedown": 0x22,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
} | {f"f{n}": 0x6F + n for n in range(1, 13)}


def key_codes(keys: str) -> list[int]:
    """`ctrl+shift+p` as key codes, in the order they go down."""
    codes: list[int] = []
    for key in keys.lower().split("+"):
        if key in _KEYS:
            codes.append(_KEYS[key])
        elif len(key) == 1 and key.isascii() and key.isalnum():
            codes.append(ord(key.upper()))
        else:
            raise Exit(f"[vm] no key called '{key}'; there are letters, digits, {', '.join(_KEYS)}")
    return codes


@task(positional=["guest", "keys"])
@util.dev_only
def key(c: Context, guest: str, keys: str):
    """Press a key or a combination in a test VM, such as `enter`, `alt+f4` or `ctrl+shift+p`."""
    which = _guest(guest)
    codes = key_codes(keys)
    down = [f"Invoke-Device PressKey @{{ keyCode = [uint32]{code} }}" for code in codes]
    up = [f"Invoke-Device ReleaseKey @{{ keyCode = [uint32]{code} }}" for code in reversed(codes)]
    # Let go of them whatever happens: a key that stays down changes everything typed after it.
    _ = _device(which, "Msvm_Keyboard", f"try {{ {'; '.join(down)} }} finally {{ {'; '.join(up)} }}")


_BUTTONS = {"left": 1, "right": 2, "middle": 3}


@task(positional=["guest", "x", "y"])
@util.dev_only
def click(c: Context, guest: str, x: str, y: str, button: str = "left", double: bool = False):
    """Click in a test VM, at a place counted in pixels from the top left of `vm.screenshot`."""
    which = _guest(guest)
    if button not in _BUTTONS:
        raise Exit(f"[vm] no button called {button}; choose {' or '.join(_BUTTONS)}")
    width, height = _screen(which)
    if not (x.isdecimal() and y.isdecimal() and int(x) < width and int(y) < height):
        raise Exit(f"[vm] {x}, {y} is not on the screen, which is {width}x{height}")
    press = f"Invoke-Device ClickButton @{{ buttonIndex = [uint32]{_BUTTONS[button]} }}"
    place = f"@{{ horizontalPosition = [int]{x}; verticalPosition = [int]{y} }}"
    steps = [f"Invoke-Device SetAbsolutePosition {place}", "Start-Sleep -Milliseconds 100", press]
    _ = _device(which, "Msvm_SyntheticMouse", "; ".join([*steps, press] if double else steps))
