---
status: idea
updated: 2026-12-31
---

# Roll out v0 4 0 to the machines

## Context

Release `v0.4.0` pins `repo-tasks` `v0.21.0` and `herdr-tsukimori` `v0.6.0`, then goes onto four
machines. "plans" says when both tags are out. **The release and the installs wait for the user's
yes in the counter's tab.**

Probed read-only on 2026-12-31:

| **Machine**            | **Reached by** | **Checkout `spowse` reads**              | **Follows** |
| ---------------------- | -------------- | ---------------------------------------- | ----------- |
| **This Windows PC**    | local          | the main checkout                        | `develop`   |
| **Its WSL distro**     | `wsl.exe`      | `~/projects/power-user-linux-setup`      | `develop`   |
| **The Linux computer** | SSH            | under `~/projects`, from before `v0.3.0` | `master`    |
| **The old Windows PC** | SSH            | `~/.local/share/power-user-linux-setup`  | `master`    |

The last two have clean fast-forwards to `master`. The old PC has git 2.21.

## Progress

The user said yes to the release and the installs in the counter's tab (2026-12-31). "plans" wants a
report per machine: what was installed, what proved it, what was left out.

- **Released** (2027-01-01): `v0.4.0` = `5b9503a`, `stable` moved, back-merge #30 merged. Both VM
  installs passed; the first Linux one failed on apt's package lock, fixed by `73e654e`.
- [x] GitHub release notes are published.
- [x] **This Windows PC:** `inv sync --yes` (15 tools moved, 11 added, 3 leftover mod files
      removed), skills, `inv herdr.install-mods`. Proof: second sync has nothing to do, `repo-tasks`
      0.21.0, a skill script runs. Left: `venv-shims` (other sessions running); 10 mod files that
      differ from 0.6.0 in line endings only; `ignore`, `wezterm.lua`, two settings files (the
      user's own); `7zip` 26.07 (past the lock).
- [x] **WSL:** `inv sync --yes`, skills (11 updated), `agents-md` and three scripts deployed. Proof:
      `v0.4.0`, `repo-tasks` 0.21.0, sync has nothing to do. Left: Herdr mods (Herdr never started
      there), GUI config files never deployed, `.p10k.zsh` (edited there), 10 tools with no recorded
      version.
- [ ] **The Linux computer:** applied with `PULSE_EXCLUDE_TAGS=desktop inv sync` (no sudo): 13
      tools, 19 skills, Herdr mods to 0.6.0, three deploys. Left: **Obsidian** (a .deb, needs the
      user's sudo password), `research-update` and Herdr's `settings.json` (edited there).
- [x] **The Linux computer, rest:** `PULSE_ASSUME_YES=1 inv herdr.install-mods` brought the mod
      files to 0.6.0 (the six that differed were copies of an unreleased 2026-12-24 commit), and
      `repo-tasks` needed `inv sync --yes`. Proof: `v0.4.0`, `repo-tasks` 0.21.0, sync has only
      Obsidian to add. Not restarted.
- [x] **The old Windows PC:** `spowse sync` (apm, `repo-tasks` 0.21.0), 20 skills, three deploys,
      the hardware-logs task re-registered and run (result 0). Proof: sync has nothing to do, no
      drift. Left: **its default `python` is 3.7.5, so the skills' scripts fail under it** (they run
      under 3.14 by `uv run`); `spowse --version` still says 0.1.0 (not reinstalled while in use,
      code is current); `7zip` 26.07; no tsukimori mods there.

Outputs of each preview: the session scratchpad, `roll/`.

## Recommended direction

One machine at a time, in the table's order. Every step shows before it changes, and the output of
each preview is kept and reported.

### Before the release

1. Pin both tags by pull request; `inv versions.lock-shipped --apply` for what changed; gate and CI.
2. `inv gitflow.release-start --bump minor`, `release-push`.
3. Clean installs from the release branch: `install.sh --ref release/0.4.0` in the Linux VM and
   `install.py --ref release/0.4.0` in the Windows VM, one at a time.
4. Only if both pass: `release-finish`, `release-finalize`; check
   `git ls-remote --tags origin stable`.

### On each machine

1. Get the code: `git pull` in a `develop` checkout;
   `spowse self.update --setup-after=no --upgrade-after=no` elsewhere.
2. `inv python.install-tools --name spowse`.
3. `inv sync --dry-run` and `inv upgrade` (preview), then `inv deploy.status`.
4. `inv sync`, then `inv upgrade --apply` (brings skills and `repo-tasks`), then
   `inv herdr.install-mods` where Herdr is installed.
5. `inv deploy.all --name agents-md`. Files edited on the machine are left and reported.

### Rules for the Linux computer (it cannot be restarted by hand)

No `inv setup`, no `--with-debs`, no `apt`, no `gnome.*`, no `docker.*`, no reboot, no Herdr
restart. A preview that would remove or change a system package stops that machine, and the user
decides.

### Per machine extras

- **Old Windows PC:** `spowse windows.schedule-hardware-logs`, then run the task once. Then the
  private Windows configs repo's counter removes its script.
- **WSL:** an earlier `upgrade` there already moved 15 skills; the preview shows where it stands.

### Proof that a machine works

- `spowse --help` and `inv --version` answer, and the checkout is at `v0.4.0`.
- `repo-tasks` and the Herdr mods report `0.21.0` and `0.6.0`.
- A second `inv sync --dry-run` has nothing to do.
- `inv deploy.status` has no difference that was not there before.
- `inv ai.install-skills` installs nothing new; one skill's script runs.
- Not `inv verify.all` on a desktop in use: it opens windows.

### What needs the user

- The yes for the release and the installs.
- The Linux computer's sudo password, only if a preview shows a system change that they want.
- Nothing to click: the VMs exist and this account may run them.
