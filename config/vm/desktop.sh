#!/bin/bash
# Turn the clean Ubuntu test VM into one with a GNOME desktop (tasks/vm.py, `vm.restore linux
# --desktop`). Runs as root, as a service: installing the desktop can drop the SSH connection. The VM
# powers itself off when this is done; after a failure it stays on, with the reason in the log.
set -euo pipefail
exec > /var/log/pulse-desktop.log 2>&1

# The desktop hands the network over to NetworkManager, which never brought it up here.
printf 'network:\n  version: 2\n  renderer: networkd\n' > /etc/netplan/99-pulse.yaml
chmod 600 /etc/netplan/99-pulse.yaml

apt-get update -q
# The cloud image's kernel comes without the driver for Hyper-V's display; linux-generic has it.
DEBIAN_FRONTEND=noninteractive apt-get install -y -q ubuntu-desktop-minimal linux-generic

# Signed in at every start, without GNOME's welcome. A password for the lock screen; no secret, as in
# autounattend.xml: SSH refuses passwords, and the VM is reachable from this PC only.
echo 'tester:pulse-test' | chpasswd
printf '[daemon]\nAutomaticLoginEnable=true\nAutomaticLogin=tester\n' > /etc/gdm3/custom.conf
install -d -o tester -g tester /home/tester/.config
echo yes > /home/tester/.config/gnome-initial-setup-done
chown tester: /home/tester/.config/gnome-initial-setup-done

# No lock screen after a few minutes, and no update window over the program under test.
install -d /etc/dconf/profile /etc/dconf/db/local.d
printf 'user-db:user\nsystem-db:local\n' > /etc/dconf/profile/user
cat > /etc/dconf/db/local.d/00-pulse << 'EOF'
[org/gnome/desktop/session]
idle-delay=uint32 0
[org/gnome/desktop/screensaver]
lock-enabled=false
EOF
dconf update
rm -f /etc/xdg/autostart/update-notifier.desktop

# A keyring that is open, as after signing in with a password. Automatic sign-in makes none, and the
# first program that needs one would open a window. This is the file of a keyring without a password.
keyrings=/home/tester/.local/share/keyrings
install -d -o tester -g tester -m 700 /home/tester/.local /home/tester/.local/share "$keyrings"
printf '[keyring]\ndisplay-name=login\nctime=0\nmtime=0\nlock-on-idle=false\nlock-after=false\n' > "$keyrings/login.keyring"
printf login > "$keyrings/default"
chown tester: "$keyrings"/*
chmod 600 "$keyrings"/*

systemctl poweroff
