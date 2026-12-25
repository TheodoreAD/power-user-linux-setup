# Remote access: Tailscale, Herdr and Syncthing

How to reach a Linux workstation, and the Herdr terminals running on it, from another network and
from a phone, and how to keep folders in sync across those devices without anything leaving the
private network. The design, the alternatives weighed and the open work are in
`plans/2026-12-23-mesh-network-and-vault-sync.md`.

Values in angle brackets are per machine: `<machine>` is the workstation's Tailscale name, `<user>`
its login, `<tailnet-ip>` its `100.x.y.z` Tailscale address.

## What you end up with

- **Every device on one private network** (a tailnet), reachable from any internet connection, with
  no port opened on the router.
- **The workstation's Herdr** reachable from another computer's Herdr, and from Herdr's phone app.
- **Herdr, Syncthing and Tailscale starting at boot**, without anyone logging in.
- **Syncthing syncing only inside the tailnet.** Syncthing's public discovery servers, relays and
  router port mapping are all off.

## The guided way

On each computer, Linux or Windows, run:

```shell
spowse tailscale.setup
```

It does what it can. Where a step is yours (switching off NordVPN's Meshnet, approving Windows'
admin prompt, signing in, adding a key on the other machine), it says what to do, waits until it
sees it done, and goes on. Finished steps are skipped, so run it again at any time.

**On Windows it needs admin once**, because Tailscale runs as a Windows service. It says so and asks
before Windows' own prompt appears, which names "Windows PowerShell". `inv setup --admin` leads here
too. On a PC an organisation manages, it warns first: a private network there may break its rules.
Stopping NordVPN from starting with Windows is a second prompt, and only if you say yes to it.
`inv setup` never asks for admin, and so never installs Tailscale.

- **`spowse tailscale.status`** shows where things stand.
- **`spowse tailscale.doctor`** finds what is wrong, with a fix beside each problem.

Neither changes anything. Inside the checkout, `inv` runs all three too.

The sections below are the same steps one by one, plus what the guide leaves to you: Syncthing and
phones.

## On the Linux workstation

1. **Tailscale.** `inv tools.enable tailscale` installs it from Tailscale's apt repository, with log
   upload off (`--no-logs-no-support`) and automatic updates on. Then log in once, which opens a
   browser:

   ```shell
   sudo tailscale up --operator=$USER
   ```

   `--operator` lets your user run `tailscale` without sudo afterwards.
2. **SSH.** The SSH server must be running (it is, wherever `openssh-server` is installed), and the
   other computer's public key belongs in `~/.ssh/authorized_keys`. Tailscale's firewall rules
   accept everything arriving over the tailnet ahead of ufw, so no firewall rule is needed.
3. **Herdr at boot.** `inv herdr.start-at-boot`. See [Herdr: Starting at boot](herdr.md).
4. **Syncthing.** `inv tools.enable syncthing` installs it and enables its user service. Then turn
   off everything that reaches Syncthing's public servers:

   ```shell
   syncthing cli config options global-ann-enabled set false
   syncthing cli config options relays-enabled set false
   syncthing cli config options natenabled set false
   syncthing cli config options crenabled set false
   syncthing cli config options uraccepted set -- -1
   syncthing cli config options auto-upgrade-intervalh set 0
   ```

   Add each peer by its Tailscale short name, which survives replacing the tailnet:

   ```shell
   syncthing cli config devices add --device-id <their ID> --name <their name> --addresses tcp://<their machine>:22000
   ```

   The web interface is at `http://127.0.0.1:8384`, on the workstation only. **Actions → Show ID**
   shows the workstation's ID as a QR code for a phone to scan.

## On another computer

1. **NordVPN, if it's there.** Its Meshnet uses the same addresses as Tailscale, so only one can be
   on. In its app, open **Devices in Meshnet** and switch **Meshnet** off. There is no command for
   it, and **Deactivate**, below the switch, does more: it unlinks your devices and clears the file
   transfer history. On Windows, `inv windows.disable-nordvpn-autostart` then stops NordVPN and
   keeps it from starting with Windows. NordVPN's updater still runs, and an update may turn that
   back on.
2. **Tailscale.** On Windows, `inv tailscale.install` downloads Tailscale's own installer, checks
   it, and turns log upload off and automatic updates on. Windows asks for admin once. On Linux,
   follow step 1 above.
3. **Sign in with the same account** as the workstation. A different account creates a separate
   tailnet, and the devices won't see each other.
4. **SSH and Herdr.** `inv tailscale.connect <machine> --user <user>` adds the workstation to
   `~/.ssh/config`, tests the login and adds it to Herdr. This computer's public key must already be
   in the workstation's `~/.ssh/authorized_keys`.

   The entry names the SSH key, because a config with `IdentitiesOnly yes` never offers a key with a
   name of its own to a host that doesn't name it. The first login accepts the workstation's host
   key without asking. To check it, compare `ssh-keygen -lF <machine>` here with
   `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` there.

By hand, without this repo: install Tailscale from its website, run `tailscale set --auto-update`,
then `ssh <user>@<machine>` and `hc machine add <user>@<machine>`. An update briefly drops
connections over the tailnet.

**Dark mode:** Tailscale's Windows app follows Windows' own setting and has none of its own. The
welcome window after the first sign-in is light either way.

**Old entries for a home-network address** stop working away from home. `hc machine ls` shows them
as unreachable, `hc machine rm <name>` removes one, and its `Host` entry in `~/.ssh/config` goes
too.

## On an Android phone

All three apps come from Google Play.

1. **Tailscale.** Sign in with the same account. Keep it running:
   - Android's **Always-on VPN**: Settings → VPN → the **⚙** beside Tailscale. Tapping the name
     itself offers to uninstall the app instead.
   - On Honor phones, also Settings → Apps → Manage apps → Tailscale → **Launch**: manage manually,
     with Auto-launch, Secondary launch and Run in background on.
2. **Syncthing-Fork** (developer nel0x). It is the maintained Android app, since the official one
   was discontinued in 2024.
   - In its Syncthing Options: Global Discovery off, Local Discovery on, NAT Traversal off, Relaying
     off.
   - Turn off **Respect Android battery saving**, and allow it on mobile data.
   - Give it the same Launch settings as Tailscale.
   - Add the workstation (scan its QR code) with the address `tcp://<tailnet-ip>:22000`. **Use the
     IP, not the name**: Syncthing on Android did not resolve Tailscale names.
   - The workstation then shows the phone as a pending device, to add with the command above.
3. **Herdr**, the official phone app (package `dev.herdr.app`, linked from
   [herdr.dev/mobile](https://herdr.dev/mobile/)), to use Herdr from the phone. **Not "Herdr Mobile"
   (`dev.herdr.mobile`)**, which is a third-party product.
   - It talks to herdr-core on each machine over SSH, with no account and no Herdr server between.
     It shows an inbox of agents by what they need, their real terminals, and the Herdr app's
     spaces.
   - Add the workstation from its list of Tailscale devices, or as `<user>@<tailnet-ip>`.
   - Authorize with an SSH key whose public half goes in `~/.ssh/authorized_keys`, rather than
     Tailscale SSH, which this setup doesn't use.
   - Fallback: any SSH app, such as ConnectBot. Log in, then run `hc` to pick a terminal and attach;
     **Ctrl+\\** detaches and leaves it running.

## Checking it works

- **From outside the home network:** put the phone on mobile data and run `tailscale ping <phone>`
  on the workstation. A reply from an address other than your home's public one proves outside
  access. `via DERP` means it went through Tailscale's relays, which still works, just slower. A
  reply from your home's own public address means the phone was still on home Wi-Fi.
- **Syncthing:** `syncthing cli show connections` lists each connected peer and the address it used.

## Known gaps

- **Power cuts.** An encrypted boot disk waits at its passphrase prompt after a power cut, so
  nothing remote-facing starts until someone types it locally. Set the BIOS to power on after a
  power loss (on Gigabyte boards: Settings → Platform Power → AC BACK → Always On, with ErP
  Disabled). That alone does not get past the prompt. The plan weighs a UPS, TPM auto-unlock and
  unlocking over SSH before the system starts.
- **A tailnet can't change its login provider.** One created with a GitHub login stays tied to it.
  Moving to a new tailnet means logging each device out and back in while you are at it, because
  logging out cuts any session that runs over Tailscale.

## How we got here

The plan has the full reasoning. In short:

- **Why Tailscale and not NordVPN's Meshnet:** NordVPN announced Meshnet's shutdown for December
  2025 and reversed it in its next release (its Linux app's own changelog), so it is a feature that
  could go again, from a vendor that runs both the service and the only client. Tailscale's risks
  are ones you control:
  - trusting its coordination server, which Tailnet Lock removes
  - keys expiring, which can be turned off per device
  - its October 2026 security bulletins, which concerned Tailscale SSH and `serve`, neither used
    here

  Its clients are open source, and Headscale can replace its server. Meshnet and Tailscale use the
  same address range, so they don't run side by side.
- **Why NordVPN's tunnel stays off by default:** its shared server addresses trigger captchas.
  Meshnet would have run with the tunnel off, but Tailscale replaced it.
- **Why Syncthing and not a shared network drive:** a drive on one machine is unreachable whenever
  that machine is off, which is the problem that started this. Syncthing keeps a full copy on every
  device.
- **Why Syncthing runs only inside the tailnet:** once the devices share a private network,
  Syncthing's public discovery and relays only publish your devices' presence. The cost, that sync
  pauses while Tailscale is down, is accepted by keeping Tailscale always on.
- **Why the Herdr boot unit runs `hc server start`:** hc starts the core as its own short-lived user
  service, which doesn't survive a reboot. A unit running the core directly would bypass hc's own
  startup and conflict with `hc server restart`. `hc server start` leaves a running core alone.
- **Why Google Play apps on the phone:** a preference for the official store. Syncthing-Fork is
  published there by a community maintainer. Its Play build can trail the F-Droid one, which doesn't
  matter for compatibility.
