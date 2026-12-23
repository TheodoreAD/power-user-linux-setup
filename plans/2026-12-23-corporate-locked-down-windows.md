---
status: idea
updated: 2026-12-23
---

# Spowse on a locked-down corporate Windows

## Context

The user, 2026-12-23: _"this needs to work on corporate locked down environments (not air gapped,
just very secured), and we need to know what everything talks to, especially data exflitration."_
And: _"let's try to be super restrictive at first and see what fails, work through them and so on."_

This plan owns what spowse may do on such a machine, the review of every app, and the stages of
lockdown to test. The VMs and the port itself are in
`plans/2026-12-23-spowse-on-windows-and-test-vms.md`. Proxies and certificates are in
`plans/2026-09-06-corporate-cert-proxy-wsl-gaps.md`.

- [DECISION: **Every installer is read before it is used**, for tracking and any other network
  activity, and judged case by case as a corporate IT security person, a data security person and an
  IT admin would.]
- [DECISION: **Telemetry of agent harnesses is allowed.** _"that is something corps need"_.]
- [DECISION: **Nothing is installed from a GUI or a wizard.**]
- [DECISION: **No PowerShell or bash in what spowse does, only Python.** Shell files stay only where
  they run on the user's machine later, such as the PowerShell profile. _"ideally"_, so an exception
  needs a reason.]
- [DECISION: **As few package managers as possible, and no winget.** _"i want as few package
  maangers as possible to reduce complexity"_.]
- [DECISION: **The development PC is not touched** until spowse is right on the VMs. Moving its
  winget apps elsewhere waits for that.]

## What such a machine does to an installer

From Microsoft's pages, read 2026-12-23, and from the programs themselves:

- **App Control** — a PowerShell script the policy doesn't know runs in Constrained Language Mode.
  Scoop needs Full Language, so **Scoop doesn't install there**. Python isn't covered by script
  rules: if the interpreter may run, so may its scripts.
- **App Control and AppLocker** allow programs by publisher, file hash or folder. A user's own
  folders are normally not allowed. **So what matters most is whether a program is signed.**
- **`DisableMSI`** — value 1 blocks installing an `.msi` for one user without admin, value 2 blocks
  every `.msi`.
- **A Defender rule blocks programs named like a Windows tool** that run from another folder, signed
  or not. That hits Scoop's `curl.exe`, and `bash`, `expand`, `find`, `hostname`, `reset`, `sort`,
  `tar`, `timeout` and `whoami` in Git's `usr\bin`. `win-configs` puts that folder on `PATH`.
- **Another Defender rule blocks programs that are rare or new**, which describes most releases on
  the day they come out.
- **Endpoint security such as CrowdStrike** judges behaviour: an encoded PowerShell command, a
  script that downloads and runs, `certutil` used to download. `antigravity`'s script falls back to
  `certutil` for its checksum, and `irm … | iex`, the usual one-line install, is the textbook case.
  An exclusion is granted for one signed program, not for a folder.
- **Zero trust (Google's BeyondCorp and its like)** ties access to a managed, healthy device. An
  unknown program may cost the machine its access, not just fail to run.

[UNVERIFIED: how CrowdStrike itself reacts. It publishes no list, and there is no licence to test
with. Defender's rules are the stand-in, since they can be switched on in the VM.]

## Signed or not, measured 2026-12-23

- **Signed** — `claude`, `agy`, `copilot`, `uv`, `gh`, `git`, `pwsh`, `oh-my-posh`, Obsidian,
  Syncthing, and **all 33 programs in python.org's embeddable Python**.
- **Not signed** — `rg`, `fd`, `jq`, `fnm`, `go`, `kubectl`, `helm`, `kind`, `tilt`, `docker`,
  `wezterm`, `7z`, and **the Python that uv downloads**.
- **MinGit** (Git's plain zip) — `git.exe` is signed, 119 of its 142 files are not.

## What follows for the design

1. **The way in is Python from python.org**: `curl.exe` downloads its zip and `tar.exe` unpacks it,
   both part of Windows, then Python runs spowse. No script, no execution policy, no unsigned
   program.
2. **Spowse does a vendor's steps itself, in Python**: read the vendor's version file, download,
   check the hash and the signature, put the program in place. The scripts read in full do no more
   than that, except that `claude` and `antigravity` end by running the program's own `install`
   step. Each entry keeps the hash of the script it was written from, so a changed script asks for a
   new review.
3. **Plain archives only.** No `.msi`, no self-extracting `.exe`. Git comes as MinGit instead of
   Scoop's `.7z.exe`; `7zip`, `freelens` and `rust` are `.msi` in Scoop and need another form.
4. **Windows' own `curl`, `tar` and `ssh` are used**, and nothing on `PATH` shares their names.
5. **A report for the IT department**: every program with its publisher and hash, every host with
   the reason for it. An unsigned program can only be allowed by someone else, so spowse makes
   asking easy.

## The review

One model plays the three roles, so this is a structured second look, not three opinions.
**Verdicts:** yes, yes with a setting, ask first, no. "Setting" is what spowse sets.

| **App**             | **Talks to**                                                   | **IT security**                                            | **Data security**                                                        | **IT admin**                        | **Verdict**                                |
| ------------------- | -------------------------------------------------------------- | ---------------------------------------------------------- | ------------------------------------------------------------------------ | ----------------------------------- | ------------------------------------------ |
| **claude**          | `downloads.claude.ai`, `api.anthropic.com` and others it lists | Signed. Script read: hash checked                          | Sends code to the model by design. Survey and `/feedback` can send more  | Needs its host list allowed         | Yes                                        |
| **codex**           | `releases.openai.com`, GitHub                                  | Installer signed and hash checked                          | As above; usage data on, `[analytics] enabled = false`                   | As above                            | Yes                                        |
| **copilot**         | GitHub, `*.githubcopilot.com`                                  | Signed. Its script needs winget: use the zip               | As above                                                                 | Usually already approved            | Yes                                        |
| **antigravity**     | A Google Cloud Run address, `storage.googleapis.com`           | Signed. Script read: hash checked, falls back to certutil  | Its terms let Google use interactions to improve products, off for teams | The download host looks improvised  | Ask first: business account only           |
| **opencode**        | `opencode.ai`, npm, the chosen model                           | Installer is bash only                                     | Has a share feature that publishes a session                             | Has a managed policy                | With a setting: `share` disabled           |
| **herdr**           | `herdr.dev`, GitHub                                            | Hash checked                                               | Can keep what a terminal showed on disk; runs over SSH                   | Small vendor                        | With a setting: `HERDR_TELEMETRY=0`        |
| **uv**              | `releases.astral.sh`, GitHub, PyPI                             | Signed. The Python it downloads is not                     | No telemetry found                                                       | Mirrors can be set                  | Yes, with python.org's Python              |
| **git, ssh**        | The Git server                                                 | MinGit, and Windows' own `ssh`                             | A push is how code leaves: the company's own controls apply              | SSH out may be blocked              | Yes                                        |
| **gh**              | `github.com`                                                   | Signed                                                     | Usage data on by default                                                 | Common                              | With a setting: `GH_TELEMETRY=0`           |
| **glab**            | The GitLab server in use                                       | Not checked                                                | Usage data goes to that same server                                      | Common                              | With a setting: `GLAB_SEND_TELEMETRY=0`    |
| **rg, fd, jq, fzf** | Nothing                                                        | Unsigned                                                   | Nothing leaves                                                           | Needs a hash rule for every version | Ask first where signing is enforced        |
| **kubectl, helm**   | The cluster, chart servers                                     | Unsigned                                                   | Only what the user sends                                                 | Same                                | Ask first where signing is enforced        |
| **tilt**            | `events.windmill.build`                                        | Unsigned                                                   | Sends unsalted hashes of the repo's address                              | Same                                | With a setting: `TILT_DISABLE_ANALYTICS=1` |
| **terraform**       | `checkpoint.hashicorp.com`                                     | Not checked                                                | A lasting random ID on every run                                         | Common                              | With a setting: `CHECKPOINT_DISABLE=1`     |
| **go**              | `proxy.golang.org`, `sum.golang.org`                           | Unsigned                                                   | **Sends the names of private modules**                                   | Common                              | With a setting: `GOPRIVATE`, asked for     |
| **fnm, node, npm**  | `nodejs.org`, npm                                              | `fnm` unsigned; packages run code on install               | Nothing by design                                                        | npm often goes through a mirror     | Ask first                                  |
| **pwsh**            | Microsoft                                                      | Signed                                                     | Usage data on by default                                                 | Welcome                             | With `POWERSHELL_TELEMETRY_OPTOUT=1`       |
| **oh-my-posh**      | `cdn.ohmyposh.dev`                                             | Signed. Its script installs an MSIX: use the plain program | Nothing found; update check off by default                               | A cosmetic extra                    | Yes, optional                              |
| **dprint**          | GitHub, `plugins.dprint.dev`                                   | **Its script checks no hash**                              | Nothing leaves                                                           | Fine                                | Yes, from PyPI as today                    |
| **wezterm**         | GitHub, once a day                                             | Unsigned                                                   | Nothing leaves                                                           | Windows Terminal is already there   | Not by default                             |
| **atuin**           | Its sync server, once signed in                                | Not checked                                                | **Shell history holds secrets**                                          | Hard to justify                     | No sync, not by default                    |
| **flameshot**       | Imgur, when asked to upload                                    | Not checked                                                | **One click publishes a screenshot**                                     | Windows has its own                 | No                                         |
| **syncthing**       | Public discovery and relay servers, crash reports, GitHub      | Signed. Opens ports                                        | **Moves files past every control**                                       | Often banned outright               | No                                         |
| **obsidian**        | Its update server, community plugins                           | Signed. Plugins run any code                               | Sync puts notes in another company's cloud                               | Ask                                 | Ask first, no sync or plugins              |
| **vscode**          | Microsoft, the marketplace                                     | Signed. Extensions run any code                            | Usage data on; settings sync                                             | Usually provided already            | Leave to IT; `telemetryLevel` off          |
| **PyCharm**         | JetBrains                                                      | Not checked                                                | Error reports on by default                                              | Licensed by the company             | Leave to IT                                |

**Which installers were read, 2026-12-23:** `claude`, `antigravity`, `oh-my-posh` and `dprint` in
full. No tracking in any of the four. `codex`, `herdr`, `uv`, `scoop`, `copilot` and `opencode` were
only searched for addresses, hash checks and system changes, so each still needs a full read before
spowse uses it.

[UNVERIFIED: what `opencode`, `atuin`, `flameshot`, `fnm`, `obsidian` and `dprint` send comes from
general knowledge or from only part of their documentation. Two of the pages looked for were gone.
`herdr`'s own documentation doesn't mention telemetry, though `setup.toml` already switches it off.]

The table is what vendors say. **The VM shows what happens**: Windows can log each program's DNS
lookups, so every app is run there and its hosts compared with this table. A host that isn't in it
is a finding.

`plans/2026-11-08-do-not-track.md` decided on 2026-11-27 against switching more telemetry off,
because _"none of these are problematic"_. That was about a personal machine. The settings here are
for the `corporate` tag and leave that decision as it is.

## Stages of lockdown to test

Each is a checkpoint in the Windows VM. Start at the strictest, write down what fails, then step
down.

1. **Signed programs only**, by App Control, with `DisableMSI` at 2, scripts restricted, every
   Defender rule on, and only the hosts in the table reachable.
2. **As 1, with the unsigned programs from the IT report allowed** by hash.
3. **A standard user with Defender's rules on**, programs in user folders allowed. Probably the most
   common corporate machine.
4. **A standard user on plain Windows.**

## Open questions

- [NEEDS CLARIFICATION: Does spowse still use Scoop? On 2026-12-21 the user said _"i love scoop"_
  and that ordinary packages stay on it. Since then: only Python, few package managers, locked-down
  machines. Scoop is PowerShell and doesn't install under App Control. Recommended: spowse reads
  Scoop's package files, which are plain JSON with the address and hash of every version, and does
  the download itself. That keeps Scoop's catalogue and its updates without running Scoop.]

## Recommended direction

1. The way in: python.org's Python, `curl.exe` and `tar.exe`, then spowse.
2. A Windows install method in Python: archive or single program, hash and signature checked, one
   folder per version, removable. Try it with `rg`, `gh`, MinGit and `claude`.
3. The IT report, from the same data.
4. The four stages in the VM, strictest first, with the DNS log on.
5. Shell files that are part of installing — `install.sh`, `bootstrap.sh`,
   `bootstrap-devcontainer.sh` and `.github/ci-bootstrap.sh` — looked at one by one. On Linux a
   Python version is possible, since Ubuntu ships Python; a bare container may not.
6. Close out: the review and the rules move to `docs/`, this plan retires.
