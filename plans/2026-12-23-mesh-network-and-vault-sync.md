---
status: idea
updated: 2026-12-23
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
  in the nexus store folder (2026-11-27) still lists the manual Syncthing steps:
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
NordVPN's consent. Keep discovery and relays on, because those are how Syncthing finds peers off the
LAN. Without a mesh they are the only way.]

### Syncthing on Android

The official Android app was discontinued in December 2024 and removed from the Play Store. The
community fork, Syncthing-Fork, changed maintainers in late 2025 and now lives at
`researchxxl/syncthing-android`. Forum posts reported it active in February 2026.

[UNVERIFIED: that Syncthing-Fork is still maintained as of today. Check F-Droid before relying on it
for the `family` vault on phones.]

### Options weighed

- **NordVPN Meshnet as the mesh.**
  - For: the account already exists, and the mesh and the VPN tunnel come in one client, so they
    can't conflict. Free.
  - Against: it nearly disappeared once, and it has no HTTPS feature.
- **Tailscale as the mesh.**
  - For: the most mature option. The free Personal plan covers 6 users and unlimited devices since
    April 2026. It has `tailscale serve` for HTTPS, and fixed, documented routing numbers.
  - Against: a second client next to NordVPN, and they share an address range with Meshnet.
- **Headscale, NetBird, ZeroTier.**
  - For: self-hosting (Headscale) or open-source alternatives.
  - Against: more to run, and no gain for this setup.
- **For the vaults: Syncthing over a shared drive (SMB/NFS).**
  - A shared drive recreates the single point of failure that caused this plan: when the host is
    off, the vault is gone. Obsidian also behaves poorly on network shares.
  - Obsidian Sync is paid and tied to Obsidian. Nextcloud needs a server.
  - Git doesn't sync live, so it fits as extra history, not as the sync itself.

## Open questions

[NEEDS CLARIFICATION: Meshnet or Tailscale as the mesh. Meshnet costs nothing new and keeps a single
client. Tailscale is the only option with automatic HTTPS, which the phone-app project needs, and it
is less likely to disappear. One route is Meshnet now, and moving to Tailscale when the HTTPS need
becomes real. Syncthing doesn't care which.]

[NEEDS CLARIFICATION: is a work VPN likely on a machine you own, or only on a machine an employer
issues? On an employer-issued machine none of this would be installed. On your own machine, the rule
would be: NordVPN tunnel off while the work VPN is up, and check whether the work VPN uses
100.64.0.0/10.]

[NEEDS CLARIFICATION: which machine keeps Syncthing's file versioning, given that the Linux
workstation is the one most often on.]

[NEEDS CLARIFICATION: how each package gets installed. Syncthing and NordVPN both ship apt
repositories with signing keys, the same shape as Tailscale's. Whether `setup.toml` already has an
"apt repository plus key" method is answered by reading `setup.toml`. The same question covers the
Windows side, which belongs to the `win-configs` repo, not this one.]

[NEEDS CLARIFICATION: whether the install task should enable the daemons. Enabling `tailscaled` or
`nordvpnd` before anyone has logged in does nothing harmful. Logging in (`tailscale up`,
`nordvpn login`) opens a browser and waits for a person, so it stays a printed instruction, never a
task step.]

## Recommended direction

1. **Syncthing on every machine** for the vaults, whichever mesh wins. Use nexus's folder layout:
   four separate folders, `family` shared only with family devices, versioning on the machine that
   is on most. Turn off crash reporting.
2. **NordVPN Meshnet as the first mesh**, with the VPN tunnel off by default. That fixes both the
   unreachable machine and the captchas, with no new account.
3. **Tailscale when the HTTPS need arrives**, replacing Meshnet rather than running beside it,
   because they share an address range. Step 1 is unaffected.
4. **Declare each one in `setup.toml`** (Syncthing, then the chosen mesh client), installed and
   enabled but not logged in. One line in the docs tells the human how to log in, and that machine
   names become public once HTTPS certificates are turned on.
5. **Write the work-VPN rule** into the docs alongside: tunnel off while a work VPN is up, and check
   its address range against 100.64.0.0/10.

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
