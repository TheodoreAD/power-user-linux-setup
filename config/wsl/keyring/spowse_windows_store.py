"""A `keyring` backend for WSL that keeps every secret in Windows Credential Manager.

It asks the `keyring.exe` that spowse installs on Windows. `inv secrets.use-windows-store` names this
folder in ~/.config/python_keyring/keyringrc.cfg, so every program built on `keyring` finds it: the
`keyring` command, uv, Px, and this repo's own tasks. Nothing has to be unlocked.
"""

import configparser
import os
import subprocess
from pathlib import Path

from keyring.backend import KeyringBackend
from keyring.errors import KeyringError, PasswordDeleteError, PasswordSetError
from keyring.util import platform_

TIME_LIMIT = 20


def program() -> str:
    """keyring.exe by its full path: a service started by systemd has no Windows folder on its PATH."""
    config = configparser.RawConfigParser()
    _ = config.read(Path(platform_.config_root()) / "keyringrc.cfg", encoding="utf-8")
    return config.get("spowse", "windows-keyring", fallback="keyring.exe")


class WindowsStore(KeyringBackend):
    priority = 9

    def _ask(self, verb: str, service: str, username: str, value: str = "") -> subprocess.CompletedProcess[str]:
        # WSLENV hands the variable over to the Windows side: both ends then speak UTF-8.
        env = {**os.environ, "PYTHONUTF8": "1", "WSLENV": f"{os.environ.get('WSLENV', '')}:PYTHONUTF8".lstrip(":")}
        command = [program(), verb, service, username]
        try:
            return subprocess.run(
                command, input=value, capture_output=True, encoding="utf-8", timeout=TIME_LIMIT, env=env, check=False
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise KeyringError(f"the Windows credential store can't be reached from WSL: {error}") from error

    def get_password(self, service: str, username: str) -> str | None:
        asked = self._ask("get", service, username)
        return asked.stdout.rstrip("\r\n") if asked.returncode == 0 else None

    def set_password(self, service: str, username: str, password: str) -> None:
        if self._ask("set", service, username, password).returncode != 0:
            raise PasswordSetError("Windows did not keep it; it takes 1280 characters at most")

    def delete_password(self, service: str, username: str) -> None:
        if self._ask("del", service, username).returncode != 0:
            raise PasswordDeleteError("Windows has no such entry")
