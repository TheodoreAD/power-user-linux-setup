#!/bin/sh
# Start this distro's own keyring already unlocked, with the password that Windows keeps for it, for
# the programs that speak to nothing else. Run in place of the daemon by gnome-keyring-daemon.service.
# `--unlock` works only for the daemon it starts: it does not reach one that runs already.
# The password goes from one program to the next through pipes only: `printf` is part of the shell.

# Written by `inv secrets.use-windows-store`. A service has neither Windows' PATH nor the distro's name.
setting() {
  sed -n "s/^$1=//p" "$HOME/.config/python_keyring/keyringrc.cfg"
}

password=$("$(setting windows-keyring)" get spowse-wsl-keyring "$(setting distro)" | tr -d '\r\n')
if [ -z "$password" ]; then
  echo "Windows gave no password for this keyring, so it starts locked" >&2
  exec gnome-keyring-daemon "$@"
fi
printf '%s' "$password" | gnome-keyring-daemon --unlock "$@"
