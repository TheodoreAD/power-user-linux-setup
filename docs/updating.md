# Updating, reclaiming space, and removing things

What to run after the machine has been set up for a while. Nothing here is part of `inv setup` —
these are the operations that come later, and they were previously scattered across a page per tool.

## Updating

**Most things update themselves through apt.** Everything installed by `apt`, `apt-repo`, `deb-url`
and the repositories PULSE registered is covered by the system's own upgrade:

```shell
sudo -A apt update && sudo -A apt upgrade
```

The rest have their own mechanisms, because their upstreams do:

| What                                     | Command                    | Why it is separate                                                                        |
| ---------------------------------------- | -------------------------- | ----------------------------------------------------------------------------------------- |
| `deb-github` packages (wezterm, dive, …) | `inv apt.upgrade-debs`     | installed from a release artifact, not a repo — apt has nothing to compare against        |
| GNOME Shell extensions                   | `inv gnome.update`         | `gext`-managed, versioned against your GNOME release rather than the distro               |
| Rust toolchain                           | `rustup update`            | rustup owns its own installs under `~/.local/share/rustup`                                |
| Node                                     | `nvm install --lts`        | nvm keeps every version it has ever installed; this adds the current LTS and points at it |
| Python tools (`uv-tool` packages)        | `inv python.install-tools` | idempotent — reinstalls each declared tool at its latest version                          |
| Claude Code                              | nothing                    | the native installer self-updates                                                         |
| Scala tooling                            | `cs update`                | coursier manages its own artifacts — see [scala.md](scala.md)                             |

### Install channel rule

Software with a built-in auto-updater (or in-place self-updater that does not yield to external
package managers) uses the vendor's native installer — **never Scoop** on Windows (and `script`
rather than a package repo on Linux). When an app updates itself outside Scoop, it drifts from
Scoop's version directory (`~/scoop/apps/<pkg>/<ver>`) and manifests, or the package manager
disables its updater and leaves it behind.

Use the package manager (`apt`/`apt-repo` on Linux, Scoop on Windows) for:

- software with **no** built-in self-updater (e.g. `gh`),
- software whose self-updater **explicitly refuses** to run under an external package manager (e.g.
  `uv`),
- software that only notifies about updates or refreshes a data file, never its own binary (e.g.
  `wezterm`, `ludusavi`), or
- software whose built-in auto-updater is explicitly disabled in its config/manifest.

On Windows, everything is installed for the user alone, without admin. That rules out `winget`,
which cannot be relied on where the user is not an admin, and npm's global packages stay out to keep
the setup simple. Where a vendor's own installer needs either, use its plain download with a
checksum instead.

**What cannot work without admin is a separate, opt-in part: `inv setup --admin`.** It is for a PC
of your own. A plain `inv setup` never asks for admin, so it works on a locked-down work PC, and on
a PC that an organisation manages it doesn't mention the extras either. Each extra says what it
changes and asks before Windows does. A new one goes in `WINDOWS_ADMIN_PHASE` in `tasks/setup.py`.

Check a package's updater behavior before choosing its install channel. For tools that update
frequently on their own cadence (such as Copilot CLI), keep them decoupled from non-self-updating
siblings (such as `gh`).

`inv apt.upgrade-debs` re-downloads and reinstalls each `deb-github` package; `dpkg` handles the
version comparison, so reinstalling the same version is harmless, and a package pinned to
`tag = "nightly"` always fetches the current nightly.

**After any of them, `inv verify.all` re-checks that every installed package still works** — the
same functional pass `inv setup` ends with, safe to run at any time, and the quickest health check
after installing or removing something by hand. See
[dev-container.md](dev-container.md#automated-functional-verification-inv-verifyall) for how it
decides what to check. Note that it _invokes_ each package, so a GUI-tagged one may briefly open a
window.

**To pick up changes to this repo itself** — a new package, a changed dotfile:

```shell
spowse self.update      # from anywhere; `inv self.update` inside the checkout does the same
```

It pulls the checkout `spowse` reads its own inputs out of, reports what moved, and then offers
`inv setup` to apply it — pulling alone changes nothing about the machine. You do not need to know
where that checkout is, which is the point: it is wherever `install.sh` put it, and the command
resolves it the same way every other task does.

An installed machine follows releases, so this moves it from one version to the next and says which.
**When the second number goes up**, 0.2.3 to 0.3.0, something may work differently, need you, or be
gone. The command then points to that release's notes; read them before `inv setup`. When only the
third number goes up, it is repairs and asks nothing of you.

It only fast-forwards, and it refuses a checkout with uncommitted changes or with commits its
upstream does not have. That never happens to an installed machine and is routine on one where PULSE
is being developed, where `git pull` in your own checkout is the right command anyway.

Phases that are already complete offer to skip, so the `inv setup` re-run is cheap; and
`inv deploy.status` shows which deployed files have drifted before you change anything, with
`inv deploy.all` to push repo-side changes back out. See
[How it works](configuration.md#install-never-clobbers-redeploy-is-a-separate-deliberate-command).

## Reclaiming space

```shell
inv clean.caches        # apt, uv, npm and cargo download caches — conservative
inv clean.all           # the above plus a conservative Docker prune
inv clean.caches-full   # wipe those caches entirely
inv clean.all-full      # everything, including unused-but-tagged Docker images
```

Each step self-skips when the tool it cleans is not installed, so the umbrella tasks are safe on a
machine that has only some of them. **No Docker volume is ever touched** by any of these — see
`inv --help docker.clean` for why that is a deliberate line.

None of it runs as part of `inv setup`: a persistent workstation usually wants to keep these caches,
since they are what makes the next install fast. The conservative/full split, and exactly which
cache each task covers, is broken down in
[dev-container.md](dev-container.md#cleanup-reclaiming-image-layer-space).

## Removing a package

```shell
inv apt.uninstall <section-name>     # the [packages.<name>] key, not the apt package name
```

It purges every apt package that section declares **and** the `cleanup_paths` it lists — vendor
installers under `/opt`, stale logs, orphaned dconf locks, the things a plain `apt purge` leaves
behind. `PULSE_DRY_RUN=1` reports what it would remove without removing it.

Two caveats worth knowing before you rely on it:

- It covers packages installed **through apt or dpkg**. A tool installed by `archive`, `script` or
  `uv-tool` is not removed by this — those live under `~/.local` and are removed by deleting what
  the package's own entry in [the catalog](packages.md) says it installed.
- Some removals need a **full reboot** rather than a logout, notably Citrix Workspace — see
  [citrix.md](citrix.md).

**To stop installing something in the first place**, set `enabled = false` on its `[packages.*]`
section, or exclude a tag with `PULSE_EXCLUDE_TAGS`. Neither uninstalls what is already there;
`enabled = false` only means future runs skip it — but a `zsh`-method package whose block was
already written **is** taken back out on the next `inv zsh.configure`, since a shell block that no
longer applies would otherwise sit in your dotfile forever.

## See also

- [How it works](configuration.md) — phases, tags, and what `inv setup` does on a re-run.
- [Package catalog](packages.md) — what is installed and by which method, which decides how it
  updates and how it is removed.
- [Task index](tasks.md) — every command, including the read-only ones (`*.status`, `*.check`) worth
  running before any of the above.
