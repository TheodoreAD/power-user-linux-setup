---
status: in-progress
updated: 2026-12-25
---

# Mesh network and vault sync

## Context

Three needs, all currently unmet on the Linux workstation:

1. **Reach the other machines from any network.** Herdr and SSH reach the Windows desktop by its LAN
   hostname, so they stop working the moment the two machines are not on one network. That happened
   on 2026-12-23: a cross-machine task (checking Chrome tabs against the vault notes they were filed
   into) stalled because the Windows desktop was unreachable.
2. **The same vaults on every machine.** The Obsidian vaults (`main`, `archive`, `family`, `work`)
   live on the Windows desktop. The Linux machine has no copy, so anything that needs to read a note
   waits for that one machine to be on.
3. **HTTPS addresses for services on the tailnet.** A personal project needs a phone to reach a dev
   server over HTTPS. That was this repo's earlier Tailscale plan, merged into this one (see
   "Absorbed plan" at the end).

What exists now:

- **Syncthing** was used before, on the Windows desktop and the phones. The vault-restructuring plan
  in a private repo's store folder (2026-11-27) still lists the manual Syncthing steps:
  - remove the old `obsidian` folder
  - add `main`, `archive`, `family` and `work` as separate folders, sharing `family` only with
    family devices
  - turn on staggered versioning on at least one device

  Syncthing is not installed on the Linux machine, and `setup.toml` has no entry for it.
- **Tailscale** has never been installed here. That earlier plan stopped at "idea".
- **NordVPN**: the user has a paid subscription and has used NordVPN's mesh feature (Meshnet)
  successfully. They rarely use the VPN tunnel itself because of the captchas it triggers.

The user asked for a comparison before deciding anything, and for this plan only: no install yet.

## Findings

All of these were read from the projects' own source, cloned into the research library on
2026-12-23: `NordSecurity/nordvpn-linux` at `33d0285` (release 6.2.1), `tailscale/tailscale` at
`71dd0c8`, and `syncthing/syncthing` at `3875bc4`. Only the news coverage of the Meshnet shutdown
and the Syncthing Android situation came from web pages.

### Is NordVPN Meshnet still alive?

Yes. Version 4.1.0's changelog announced "Meshnet is leaving NordVPN on December 1, 2025", and most
news coverage stops there. Version 4.2.0 reversed it: "Meshnet is here to stay! … Meshnet features
will stay live and supported." Version 6.1.0 still fixes Meshnet bugs. Meshnet links up to 10 of
your own devices (changelog 3.14.2).

The daemon's Meshnet code has no subscription check, which matches the user's memory that Meshnet
works without a paid plan.

[UNVERIFIED: that Meshnet works on an account with no active subscription. Read from the absence of
a check in the daemon code. The account-side behaviour was not tested.]

[PITFALL: NordVPN came within weeks of removing Meshnet once, citing low uptake. Treat it as a
feature that could go again. Keep it replaceable, which is the reason Syncthing must not depend on
whichever mesh is chosen.]

### Why the NordVPN tunnel causes captchas, and what helps

Each NordVPN server's address is shared by many users, so Google and others treat its traffic as
suspicious. What helps, best first:

- **Keep the tunnel off by default.** Meshnet runs with the tunnel disconnected, so the machines
  still reach each other. Connect the tunnel only for public Wi-Fi or a site locked to a country.
  This removes the captchas entirely.
- **Route through your own machine.** When away, Meshnet can send traffic out through the home
  machine (`nordvpn mesh peer routing`). Sites then see the home connection, which isn't flagged.
- **A dedicated IP**, a paid add-on: an address nobody else uses. It works on Linux.
- **Turn off Chrome's Secure DNS.** NordVPN's own support page suggests this. Staying signed into
  Google also helps.
- **Per-app split tunnelling does not exist on Linux.** The Linux app can only exclude ports or
  subnets (`allowlist`), so "everything through the VPN except Chrome" is possible on Windows and
  Android but not here.

### What each tool changes in the operating system

The user asked whether any of these would interfere with a work VPN later. They don't use one today.

| **Tool**            | **Routing**                                                                                                                                                                   | **Firewall**                                                                | **DNS**                                                                                                                                                                                                             | **Address range**                                                  |
| ------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| **NordVPN tunnel**  | Policy routing: a fwmark rule to its own table, plus a `suppress_prefixlength 0` rule on `main`. It picks the rule priority and table number at runtime, avoiding ones in use | iptables or nftables; the kill switch blocks all traffic outside the tunnel | Rewrites system DNS to NordVPN's servers while connected, through `resolvectl`/systemd-resolved or `/etc/resolv.conf`                                                                                               | its own tunnel subnet                                              |
| **NordVPN Meshnet** | Routes for its peers                                                                                                                                                          | Rules per peer (fixed in 3.20.3 to clear when Meshnet is off)               | Peer names                                                                                                                                                                                                          | **100.64.0.0/10**                                                  |
| **Tailscale**       | Fixed table **52** and rules at priorities **5210–5270**, using the fwmark bits under mask `0xff0000`                                                                         | Its own iptables/nftables chains (`--netfilter-mode` controls this)         | Registers its interface with systemd-resolved. It takes the default DNS route only when the tailnet pushes global nameservers; otherwise it is split DNS for tailnet names only (`--accept-dns=false` turns it off) | **100.64.0.0/10**, DNS on 100.100.100.100                          |
| **Syncthing**       | none                                                                                                                                                                          | none                                                                        | none                                                                                                                                                                                                                | none; an ordinary program listening on 22000/tcp+udp and 21027/udp |

What that means for a future work VPN:

- **Syncthing never conflicts.** It changes nothing system-wide. A full-tunnel work VPN that blocks
  the local network only stops direct LAN sync, and Syncthing then falls back to its relays or the
  mesh.
- **The NordVPN tunnel and a work VPN cannot be connected at the same time.** Both want the default
  route and DNS, and the kill switch would block the work VPN outright. That's acceptable under
  "tunnel off by default", but it is a rule to state.
- **Meshnet and Tailscale use the same address range**, 100.64.0.0/10. They should not run together
  on one machine, and a work VPN that also uses that range (some do) would collide with either one.
  Tailscale's 4via6 and custom ranges, and whether NordVPN can change its range, were not
  researched.
- **Everything else layers cleanly.** Tailscale's fixed table and rule priorities are documented and
  spaced out so other software can slot in between. NordVPN picks free ones at runtime.

[UNVERIFIED: no work VPN client was tested alongside any of these. The table above comes from
reading code, not from running both.]

### Automatic HTTPS addresses (`tailscale serve`)

With MagicDNS and HTTPS turned on in the tailnet's admin console, every machine gets a name like
`<machine>.<tailnet>.ts.net`. `tailscale serve <port>` then publishes a local port at
`https://<machine>.<tailnet>.ts.net`:

- **The certificate is real.** It comes from Let's Encrypt, so every browser and phone trusts it
  with nothing to install.
- **It renews itself.** `tailscale serve` handles renewal. `tailscale cert` only writes the files
  and leaves the 90-day renewal to you.
- **It stays private.** Only devices on the tailnet can reach the address. `tailscale funnel` is the
  separate, explicit command that makes it public.

Why it matters: browsers allow service workers (offline web apps), installing a web app to the home
screen, camera and microphone access, and clipboard writes only on HTTPS pages or `localhost`, and
`localhost` doesn't help a phone. Without this, testing a web app on a real phone needs a domain and
a certificate set up by hand.

Its costs, from the earlier plan:

- **Machine names become public.** Certificates go into the public Certificate Transparency logs, so
  every machine name is published permanently. Choose names that identify no person.
- **There's a rate limit.** Requesting certificates repeatedly can hit Let's Encrypt's limit, which
  means a wait of up to 34 hours.

**NordVPN Meshnet has no equivalent.** Peers reach each other by address or nickname over plain
HTTP. The options there are a domain of your own with a DNS-validated certificate (for example
Caddy), or a local certificate authority such as mkcert, installed on every device including the
phones, which is awkward on Android and iOS.

### Data leaving the machine by default

Each of these tools sends something to its vendor unless told not to:

- **Syncthing:** global discovery, relays and NAT traversal (UPnP/NAT-PMP asking the router to open
  a port) are on by default, and so is crash reporting (`crashReportingEnabled`, default true).
  Usage reporting asks first.
- **Tailscale:** uploads logs by default. `tailscaled --no-logs-no-support` turns that off, at the
  cost of support.
- **NordVPN:** asks for privacy consent on first run (4.0.0). Declining keeps only what the app
  needs to work.

[DECISION: turn off crash reporting and usage reporting wherever they are configurable, and decline
NordVPN's consent.]

[DECISION: with Tailscale as the mesh, Syncthing runs inside the tailnet. Each device lists its
peers by **short** tailnet name (`tcp://<machine>:22000`), with global discovery, relays and NAT
traversal (UPnP/NAT-PMP) turned off. That publishes nothing to Syncthing's servers, opens no router
port, and keeps all sync traffic in the tailnet. Tailscale already accepts everything on its
interface ahead of ufw, so no firewall rule is needed. It beat the earlier choice (discovery and
relays on), which held only while there was no mesh. Its cost is that sync pauses whenever Tailscale
is down and resumes afterwards, losing nothing, since every device holds a full copy. The user
accepted that on 2026-12-24: Tailscale stays on all the time on every device. Short names, not the
full `<machine>.<tailnet>.ts.net`, because the suffix changes when the tailnet is replaced (see
"Current state"). Local discovery can stay on for same-LAN speed.]

### Syncthing on Android

The official Android app was discontinued in December 2024 and removed from the Play Store. The
community fork, Syncthing-Fork, changed maintainers in late 2025 and now lives at
`researchxxl/syncthing-android`. Forum posts reported it active in February 2026.

The user installs phone apps from Google Play only. Syncthing-Fork is there, published by nel0x
(package `com.github.catfriend1.syncthingandroid`) from the researchxxl source, with about 500K
downloads. A researchxxl issue from April 2026 found the Play build several versions behind
upstream, which does not affect compatibility. BasicSync, the other maintained wrapper, is on
F-Droid only.

[UNVERIFIED: that the Play build is still updated. Check its release date in the Play listing before
relying on it for the `family` vault.]

### Tailscale's own risks

Added 2026-12-24, when the user asked whether Tailscale has risks of its own, after Meshnet's
shutdown scare. Sources: Tailscale's own docs, fetched as markdown (they have no repository), and
news write-ups of its October 2026 security bulletins.

- **Tailscale's servers decide who joins the network.** The coordination server hands every
  machine's public key to the others. A compromised or malicious Tailscale could add a machine of
  its own and talk to yours. The traffic itself is end-to-end encrypted (WireGuard), and Tailscale's
  relays only see ciphertext. The fix is **Tailnet Lock**, which is available on the Personal plan
  and off by default. New machines then need a signature from a machine you trust. It costs some
  care:
  - at least two signing machines
  - ten "disablement secrets", shown once and only once, to store in a password manager. Losing them
    without having given one to Tailscale support makes the tailnet unrecoverable.
  - an Android phone can't sign
- **Logging in goes through a third-party account** (Google, Microsoft, GitHub or Apple). Losing
  that account means losing the admin console. Use an account with strong 2FA, and note which one in
  the docs.
- **Machines drop off after 180 days by default** unless someone logs in again on them. Turn key
  expiry off for machines that run unattended, or a headless machine goes silent.
- **The October 2026 security bulletins** (TS-2026-014 to 017, fixed in client 1.104.4 around 28
  October) hit **Tailscale SSH** and **`tailscale serve` pointed at a Unix socket or with several
  TLS mounts**. A machine allowed to SSH in could reach root-only sockets such as Docker's.
  Mitigations:
  - keep using ordinary OpenSSH (Herdr already does) rather than Tailscale SSH
  - point `serve` at TCP ports only
  - keep the client updated, which the apt repository does through ordinary upgrades

  Earlier bulletins TS-2026-004 and 005 were the same family. Tailscale publishes its bulletins
  openly, which counts in its favour.
- **The company could change the free plan**, as with any venture-funded service. Its record so far
  runs the other way: a free Personal plan from late 2024, raised from 3 to 6 users in April 2026.
  If it ever changed, **Headscale** (a self-hosted coordination server) keeps the same clients
  working, and the clients themselves are open source. Contrast Meshnet, where NordVPN runs both the
  service and the only client.
- **Logs are uploaded by default.** `--no-logs-no-support` turns that off.

[DECISION: if Tailscale is chosen, turn on Tailnet Lock from the start. Signing on the Linux
workstation and the Windows desktop covers the two-signer minimum, and the disablement secrets go
into the password manager. Turn key expiry off for both, and don't use Tailscale SSH.]

[UNVERIFIED: the October 2026 bulletin details come from secondary write-ups, which disagree on
severity. Tailscale's own page, tailscale.com/security-bulletins, was not read.]

### Options weighed

- **NordVPN Meshnet as the mesh.**
  - For: the account already exists, and the mesh and the VPN tunnel come in one client, so they
    can't conflict. Free.
  - Against: it nearly disappeared once, and it has no HTTPS feature.
- **Tailscale as the mesh.**
  - For: the most mature option. The free Personal plan covers 6 users and unlimited devices since
    April 2026. It has `tailscale serve` for HTTPS, and fixed, documented routing numbers.
  - Against: a second client next to NordVPN, and they share an address range with Meshnet. You
    trust Tailscale's servers until Tailnet Lock is on. Its 2026 bulletins centred on Tailscale SSH
    and `serve`. See "Tailscale's own risks".
- **Headscale, NetBird, ZeroTier.**
  - For: self-hosting (Headscale) or open-source alternatives.
  - Against: more to run, and no gain for this setup.
- **For the vaults: Syncthing over a shared drive (SMB/NFS).**
  - A shared drive recreates the single point of failure that caused this plan: when the host is
    off, the vault is gone. Obsidian also behaves poorly on network shares.
  - Obsidian Sync is paid and tied to Obsidian. Nextcloud needs a server.
  - Git doesn't sync live, so it fits as extra history, not as the sync itself.

## Current state

Added 2026-12-24. The user-facing how-to is `docs/remote-access.md`.

- **Tailscale is enrolled on the Linux workstation** through `[packages.tailscale]`, with log upload
  off (`--no-logs-no-support`) and an operator set so `tailscale` needs no sudo. The user needed to
  reach this machine's Herdr from another location the next day, so Tailscale went in before the
  open questions below were settled.
- **The Windows desktop is on the tailnet** (2026-12-25). Tailscale came from winget, by hand, with
  log upload off (`TS_NO_LOGS_NO_SUPPORT=true` in `%ProgramData%\Tailscale\tailscaled-env.txt`). It
  reaches the workstation directly, logs in over SSH with the key already in the workstation's
  `authorized_keys`, and has the workstation as a Herdr machine. Two things had to change first:
  - NordVPN's Meshnet was on and held 100.64.0.0/10. Meshnet is now switched off in its app, NordVPN
    is stopped, and neither its scheduled task nor its service starts with Windows. Meshnet has no
    command, and its state is in none of NordVPN's local settings files, so only its app can switch
    it.
  - The desktop's `~/.ssh/config` sets `IdentitiesOnly yes` for every host and its key has a
    non-default name, so the workstation needed its own `Host` entry naming the key.
- **Tailscale updates itself** on the Windows desktop and the workstation
  (`tailscale set
  --auto-update`, run by hand on both), and on a new Linux install through
  `[packages.tailscale]`'s `post_install`.
- **The steps are tasks now**, in `tasks/tailscale.py`, and ship in `spowse`: `tailscale.setup`
  guides a person through all of them and waits where a step is theirs, `tailscale.status` and
  `tailscale.doctor` report, and `windows.disable-nordvpn-autostart` stops NordVPN. Not yet tried: a
  first install and sign-in through them on a clean Windows, which the test VM in `tasks/vm.py`
  could show, and the Linux half on a machine without Tailscale.
- **The workstation's Herdr has no machines.** Its two entries for the Windows desktop and that
  desktop's WSL used a LAN address, and were removed on 2026-12-25 with their `~/.ssh/config` block.
  The key they used is still in the workstation's `~/.ssh`. Reaching the desktop from the
  workstation means adding it again by its tailnet name.
- **The tailnet was created with a GitHub login**, and the user plans to change their GitHub account
  within two weeks. Tailscale can't move a tailnet to a different login, and its docs don't say
  whether a renamed account can still log in. Connected machines are unaffected until their keys
  expire in June 2027.
- **Startup without a login.** `inv herdr.start-at-boot` installs a user unit that runs
  `hc server start` at boot, and lingering is on. Syncthing 2.2.0 is installed with its user unit
  enabled (`[packages.syncthing]`'s `post_install`). Its options were set by hand with
  `syncthing cli config options`: global discovery, relays, NAT traversal and crash reporting off,
  usage reporting declined, auto-upgrade off (apt updates it). Those options are not declared in
  `setup.toml` yet.
- **The phone is on the tailnet** (Tailscale from Google Play). It has Android's Always-on VPN on,
  and Honor's per-app launch management set to manual (auto-launch, secondary launch, run in
  background) so the system doesn't stop it. With the phone on mobile data, a `tailscale ping` from
  the workstation got a direct reply.
- **The phone is a Syncthing peer of the workstation**, with no folders shared yet. Syncthing-Fork
  from Google Play (nel0x's build) has the same options off, "Respect Android battery saving" off,
  and the same launch management. It connects directly over TCP to the phone's tailnet address. The
  phone lists the workstation by tailnet IP, because Syncthing on Android did not resolve the
  MagicDNS short name, which the workstation side does. So the phone's entry needs updating after
  the tailnet move.
- **Herdr's official phone app** (`dev.herdr.app`; "Herdr Mobile", `dev.herdr.mobile`, is a third
  party's) reaches the workstation's Herdr over ordinary SSH on the tailnet. The user checked the
  workstation's host-key fingerprint, logged in once with the password, and the app then installed
  its own ED25519 key in `authorized_keys`. Its later logins use that key, as sshd's log shows. Not
  Tailscale SSH. The user saw this session's terminal from the phone.
- **Keys in the workstation's `authorized_keys` are added by hand** (the Windows desktop's, from
  GitHub) or by the Herdr app itself. Nothing in this repo manages that file.
- **A personal record** with the real device names, tailnet addresses, Syncthing device IDs and key
  fingerprints is kept outside this repository, because the repository is public.

[DEFERRED: declare Syncthing's options rather than setting them by hand, once peers exist (they need
the daemon running, so a `post_install` races its first start).]

[DEFERRED: unattended recovery from a power cut. Found 2026-12-24: the workstation's boot disk (a
USB SSD) is LUKS-encrypted, so after a power cut it waits at the passphrase prompt, and Tailscale,
SSH, Herdr and Syncthing all stay down until someone types it locally. The BIOS's own
power-on-after-power-loss setting can't be read from Linux on this board. The user is to check it in
setup: AC BACK set to Always On, ErP Disabled, the USB SSD first in the boot order (legacy BIOS
boot, not UEFI). The user chose to decide later between three options:

- a UPS, so short cuts never reboot the machine
- TPM auto-unlock: no TPM is visible to Linux, so Intel PTT is off in the BIOS. Enabling it and
  enrolling it unlocks the disk in this PC only, but someone holding the whole PC gets an unlocked
  disk, and binding is weaker without UEFI measured boot.
- dropbear in the initramfs, which unlocks over the LAN only, because Tailscale is not running
  there. It does not help from another location.]

[DEFERRED: move to a new tailnet when the GitHub account changes. Sign in to the new tailnet (a
Google login avoids repeating this on any later GitHub change). On each machine, `tailscale logout`
then `tailscale up`, done while physically at that machine, since logging out cuts any session that
runs over Tailscale. Then delete the old tailnet while its login still works. Turn on Tailnet Lock
and turn off key expiry in the new tailnet, per the decision above. Afterwards, re-point what names
the old tailnet:

- the phone's Syncthing entry for the workstation, which uses a tailnet IP
- the phone's Herdr app machine entry
- the Windows desktop's Herdr machine entry
- `hc machine ls` on the workstation]

[DEFERRED: declare the Windows desktop's side, which belongs to `win-configs` or to this repo's
native-Windows methods. `[packages.syncthing]` already has a Scoop entry for Windows.
`[packages.tailscale]` is Linux-only, and `inv tailscale.install` installs it on Windows, because it
needs admin and no `setup.toml` method asks for that.]

## Open questions

[DECISION: Tailscale is the mesh, chosen by the user on 2026-12-24 over NordVPN Meshnet, after
weighing Meshnet's near-shutdown record against Tailscale's own risks. A phone on mobile data
reached the workstation directly, not through Tailscale's relays, the same day.]

[NEEDS CLARIFICATION: is a work VPN likely on a machine you own, or only on a machine an employer
issues? On an employer-issued machine none of this would be installed. On your own machine, the rule
would be: NordVPN tunnel off while the work VPN is up, and check whether the work VPN uses
100.64.0.0/10.]

[NEEDS CLARIFICATION: which machine keeps Syncthing's file versioning, given that the Linux
workstation is the one most often on.]

[DECISION: both are `apt-repo` packages in `setup.toml`, off by default and turned on per machine
with `inv tools.enable <name>`. `[packages.syncthing]` was already declared, and
`[packages.tailscale]` was added 2026-12-24. Tailscale's deb enables `tailscaled` itself. Logging in
(`sudo tailscale up --operator=$USER`) stays a human step, because it opens a browser. The Windows
side belongs to `win-configs`.]

## Recommended direction

Done by 2026-12-25: the workstation, the phone and the Windows desktop are on the tailnet, the
desktop's Herdr has the workstation as a machine, Herdr and Syncthing start at boot, the phone
reaches the workstation's Herdr and Syncthing, and `docs/remote-access.md` covers each human step.
What remains, in order:

1. **BIOS on the workstation:** AC BACK set to Always On, ErP Disabled, the USB SSD first in the
   boot order. That gets it powered on after a cut, but not past the disk passphrase.
2. **Decide unattended recovery from a power cut**: a UPS, TPM auto-unlock or dropbear (the DEFERRED
   entry under "Current state"). Until then, a cut while away means waiting for someone at home.
3. **Move to a new tailnet with the GitHub account change**, within about two weeks. Follow the
   DEFERRED entry: a Google login, Tailnet Lock with the workstation and the desktop as signers, key
   expiry off, each device re-logged while physically at it, then re-point the entries it lists.
4. **The vaults in Syncthing**, after the move so peer addresses are set once:
   - Syncthing on the desktop (its Scoop entry)
   - split the old `obsidian` folder into a private repo's four, `main`, `archive`, `family` and
     `work`
   - share each only with the devices that need it, the phone getting `family`
   - versioning on the machine that is on most (an open question)
   - declare the Syncthing options in `setup.toml` instead of setting them by hand
5. **NordVPN stays an occasional VPN only**, with its tunnel off by default for the captcha reason.
   Meshnet is not used, because it shares Tailscale's address range.
6. **Write the work-VPN rule** into `docs/remote-access.md`: NordVPN's tunnel off while a work VPN
   is up, and check the work VPN's address range against 100.64.0.0/10.

## Absorbed plan

Merges `plans/2026-09-01-install-tailscale.md` (status `idea`, deleted in the same commit as this
plan). That plan came from a personal project that needed a phone to load a dev server over HTTPS,
which a service worker requires and `localhost` can't provide on a phone. Its facts are carried
above:

- HTTPS certificates need MagicDNS and HTTPS turned on in the admin console.
- Machine names are published in Certificate Transparency.
- `serve` renews certificates, `cert` doesn't.
- The Let's Encrypt rate limit can mean a 34-hour wait.
- The Personal plan has covered 6 users and unlimited devices since April 2026.

It came from the `ingesta` repo, in session `bf19d40e-bb8f-4341-a396-77194e946991.jsonl` at
2026-09-01T18:30:18Z. Its own source was that project's `plans/2026-09-01-shipping-to-a-phone.md`.
