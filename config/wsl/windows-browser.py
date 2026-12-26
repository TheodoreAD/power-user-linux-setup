#!/usr/bin/python3
"""In WSL: open an http or https address in the default browser of Windows.

Deployed as ~/.local/bin/windows-browser by `inv wsl.use-windows-browser`, and named by BROWSER. Only
web addresses are taken, so that nothing in WSL can have Windows open a file or a program through it.

The address goes to PowerShell in an environment variable and the command it runs is fixed, so no
shell reads the address as syntax. Runs on the distro's own Python: standard library only.
"""

import os
import shutil
import subprocess
import sys
from urllib.parse import quote, urlsplit

# For a program whose PATH lacks Windows' folders, and for `appendWindowsPath = false`.
_POWERSHELL = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
_VARIABLE = "WINDOWS_BROWSER_URL"
_OPEN = (
    "$ErrorActionPreference = 'Stop'; "
    f"try {{ Start-Process -FilePath $env:{_VARIABLE} }} "
    "catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }"
)
# No valid address holds these raw, and Windows puts the address inside a quoted command line of the
# browser, where a quote would end it and add arguments.
_ENCODE = ' "<>\\^`{|}'


def address(text: str) -> str | None:
    """`text` as it is handed to Windows, or None when it is not a web address."""
    if not text.lower().startswith(("http://", "https://")) or not text.isprintable():
        return None
    try:
        if not urlsplit(text).netloc:
            return None
    except ValueError:
        return None
    return "".join(quote(char) if char in _ENCODE else char for char in text)


def open_on_windows(url: str) -> bool:
    program = shutil.which("powershell.exe") or _POWERSHELL
    shared = [name for name in (os.environ.get("WSLENV"), f"{_VARIABLE}/w") if name]
    try:
        done = subprocess.run(
            [program, "-NoProfile", "-NonInteractive", "-Command", _OPEN],
            env={**os.environ, _VARIABLE: url, "WSLENV": ":".join(shared)},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"windows-browser: {error}", file=sys.stderr)
        return False
    return done.returncode == 0


def main(arguments: list[str]) -> int:
    url = address(arguments[0]) if len(arguments) == 1 else None
    if url is None:
        print(f"windows-browser: takes one http or https address, not {arguments!r}", file=sys.stderr)
        return 2
    if open_on_windows(url):
        return 0
    print(f"windows-browser: Windows could not be asked. Open this address there yourself:\n{url}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
