"""`spowse-askpass`: hands ssh a key's passphrase out of the operating system's credential store.

ssh, ssh-add and ssh-keygen run the program named in SSH_ASKPASS, with their question as its one
argument, and read the answer from its output. A question about a known key is answered from the
store (service `ssh-key`, user = the key's file name, so that `C:\\...`, `/c/...` and `~/...` all mean
the same key). Every other question goes to a person: an unknown key, a host key to accept, a server
password. So does a passphrase that was just refused, since the stored one is then wrong.

A package of its own, standard library only: ssh runs it on every connection, and importing `tasks`
would load every module of this repo each time. It asks the `keyring` command rather than the
library, under a time limit, because a locked store on Linux blocks forever.
"""

import getpass
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def service() -> str:
    """Each WSL distro has entries of its own: it may share Windows' store, and it always shares the
    computer's name, which is part of a key's name."""
    distro = os.environ.get("WSL_DISTRO_NAME")
    return f"ssh-key-{distro}" if distro else "ssh-key"


# Set by this repo's own tasks while they make or try a key: ssh-keygen asks for its passphrase without
# always saying which key it means. A name only, never the passphrase. Nobody is asked while it is
# set, since the task runs ssh-keygen out of sight and a question would wait there for good.
THIS_KEY = "SPOWSE_ASKPASS_KEY"
_TIMEOUT_SECS = 15

_KNOWN_KEY = re.compile(r"""^Enter passphrase for (?:key )?(['"]?)(?P<path>.+?)\1(?: \([^()]*\))?:\s*$""")
_UNNAMED = re.compile(r"\(empty for no passphrase\):\s*$|^Enter same passphrase again:\s*$|^Enter passphrase:\s*$")


def key_name(question: str, this_key: str | None) -> str | None:
    """The key whose passphrase is asked for, or None when the question is about anything else."""
    if _UNNAMED.search(question):
        return this_key
    asked = _KNOWN_KEY.match(question)
    return re.split(r"[\\/]", asked["path"])[-1] if asked else None


def stored(name: str) -> str | None:
    keyring = shutil.which("keyring")
    if keyring is None:
        return None
    command = [keyring, "get", service(), name]
    try:
        found = subprocess.run(
            command, capture_output=True, text=True, check=False, timeout=_TIMEOUT_SECS, stdin=subprocess.DEVNULL
        )
    except subprocess.TimeoutExpired:
        print("spowse-askpass: the credential store did not answer; it may be locked", file=sys.stderr)
        return None
    return found.stdout.rstrip("\r\n") if found.returncode == 0 else None


def ask_person(question: str) -> str | None:
    """The terminal ssh was started from, or the dialog a Linux desktop has for this."""
    dialog = Path.home() / ".local" / "bin" / "askpass-zenity"
    if sys.platform != "win32" and dialog.is_file():
        answered = subprocess.run([str(dialog), question], stdout=subprocess.PIPE, text=True, check=False)
        return answered.stdout.rstrip("\n") if answered.returncode == 0 else None
    secret = re.search("pass(phrase|word)|PIN", question) is not None
    reading, writing = ("CONIN$", "CONOUT$") if sys.platform == "win32" else ("/dev/tty", "/dev/tty")
    try:
        with Path(reading).open(encoding="utf-8") as keyboard, Path(writing).open("w", encoding="utf-8") as screen:
            if secret:
                return getpass.getpass(question)
            _ = screen.write(question)
            screen.flush()
            return keyboard.readline().rstrip("\r\n")
    except OSError, EOFError:
        return None


def main() -> int:
    question = sys.argv[1] if len(sys.argv) > 1 else ""
    kind = os.environ.get("SSH_ASKPASS_PROMPT")
    if kind == "none":  # a notice, such as "touch your security key"; no answer is expected
        return 0
    this_key = os.environ.get(THIS_KEY)
    name = key_name(question, this_key) if kind is None else None
    answer = stored(name) if name else None
    if answer is None and not this_key:
        answer = ask_person(question)
    if answer is None:
        return 1
    if kind == "confirm":  # answered by the exit code
        return 0 if answer.strip().lower() in ("", "y", "yes") else 1
    # Bytes, so that Windows adds no carriage return, which ssh would take as part of the answer.
    _ = sys.stdout.buffer.write(answer.encode() + b"\n")
    return 0
