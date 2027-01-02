---
status: in-progress
updated: 2026-12-27
---

# Counter: pins, other agents, release

## Context

Orders from the session "plans", done by the repo's counter.

## Done

- herdr-tsukimori pinned at v0.5.0, deployed, all 13 mods pass `herdr-app check`. `decide.js` in the
  running mods is a newer develop build another session put there; it was kept.
- `docs/by-hand.md` links win-configs' by-hand list.
- Codex: `config/codex.toml` seeds `omit_skill_descriptions = false`; this machine's config set with
  `codex features disable`.
- Copilot: its instructions are written on Windows too; seen in `copilot instruction list`.

- Antigravity: `rules_overflow` (`tasks/deploy.py`) puts what `GEMINI.md` loses into a plugin;
  deployed here, and `agy` in an empty repo quotes the last heading of the rules.
- power-meter's branch merged (`1a4db0d`), pushed to `develop`, CI green.

## Next

- repo-tasks is at v0.18.0 (`55dd8fb`), in `uv.lock` and as this PC's uv tool. A reinstall of that
  tool needs `--with-executables-from invoke`, or `inv` and `invoke` are dropped.
- The hidden-browser profile rule is in `config/agents-md/collaboration.md` and deployed here.
- Release v0.3.0. The user decided (card 27, through "plans"): one real WSL install while no other
  heavy run is going; green with CI, release; on a failure, fix it and run what the failure calls
  for. The rule is now in `CONTRIBUTING.md`; the smoke test is planned in
  `plans/2026-12-27-minimal-install-smoke-test.md`, to be built later. Report to "plans" what the
  WSL install covered and how long it took.
- The WSL install uses a throwaway distro, `pulse-release-test`, made with `wsl --install` by hand
  (`wsl-distro.install` shuts all of WSL down if it resizes a disk). Remove it afterwards
  (`wsl --unregister pulse-release-test`). The user's own distro, `Ubuntu-24.04`, is never touched.

### The release: done

- `v0.3.0` is released (#19, back-merge #20, GitHub release written) and `stable` points at it
  (`84771ad`). `develop` is at `0.4.0.dev0`; the main folder is on `develop`.
- **WSL install passed** (2026-12-27): `install.sh --ref release/0.3.0 --yes` in a new Ubuntu 24.04
  distro, exit 0, 277 s, then `inv wsl.install` again after a restart, exit 0, 17 s; about 5 minutes
  in all. It covered the clone, bootstrap, the WSL and system config, all packages (75 verified,
  from apt, GitHub debs, scripts), agent skills, the agents' instruction file and the shell phase.
  It did not cover `inv identity.init`, the Windows secret store (not reachable there) or any GUI.
  Test distro removed.
- #19's first container smoke test failed: `tasks/node.py` piped nvm's installer into bash, and a
  server's error page ran as the script. Fixed in `d3339fd`.
- Skills re-installed on this PC (`inv ai.install-skills --skill …`): `herdr-mods-taudelta`,
  `herdr-remote`, `research-library`, `session-harvest`, `pr-scribe`, `release-herald`,
  `plan-conveyor`. The audit refused none. From a shell without fnm's folder on `PATH`, the task
  finds no `npx` and skips: put `%APPDATA%\fnm\aliases\default` on `PATH` for that command.

### The status sweep, 2026-12-28, asked by "plans"

- Done: 13 filed plans absorbed (pushed), statuses made true, seven plans retired, the rest ordered
  in `plans/2026-12-28-roadmap.md`. Four landed plans still owe their retirement; the roadmap names
  them.
- Pushed 2026-12-28 up to `48f1cd8`, past three scan hits on two private repo names already public:
  the user's answer on the desk (card 32, "Push, then clean"). The names are then out of the current
  files; history keeps them, and no rewrite. Scan hits after that are new ones.

### Since, 2026-12-28

- Merged into local `develop`, gate green: the APM trial's plan (`0303e1f`) and APM as the installer
  of skills (`e31c4cf`); `agents-md` redeployed here. This PC's skills are switched to APM, and the
  takeover's fix is merged too (`c0957bf`); `inv ai.install-skills` is safe here again.
- `repo-tasks` pinned at v0.19.0 (`d989e03`).
- Skills updates, asked by "plans": check CI on the `agent-skills` commit first and don't update
  past one whose run is still going. `inv ai.update-skills` restarts Crowley's listener itself.
- Edge, asked by "plans", quoting the user ("we should only use chrome/chromium for agentic work"):
  plans filed for the other repos. The user said yes on the desk (card 33): the rule is in
  `config/agents-md/collaboration.md` and deployed. No skill or script of this repo drives Edge;
  `[packages.edge]` installs it for a person and stays.
- Card 18, this repo's part, done (`6d2b521`): `pyrefly-lsp` replaces `basedpyright-lsp`, proven by
  an LSP call on Windows and in WSL (that checkout is now on `develop`); basedpyright removed. No
  editor PULSE sets up had it. repo-tasks still ships `pyrightconfig.json` to `configs.pull`, and
  `[pyright] unchecked` in `repo-tasks.toml` is its table name. `basedpyright-langserver.exe` could
  not be removed from `.venv` while sessions ran it; `uv sync` after they restart.
- Still to do: `inv deploy.all --name venv-shims` once the other sessions are done, then retire
  `plans/2026-12-20-venv-shim-drops-piped-input.md`.

### 2026-12-29

- This PC's `repo-tasks` uv tool had no `inv` or `invoke` (its receipt listed none), so a new
  worktree's setup failed. Reinstalled at v0.19.0 with `--with-executables-from invoke`.
  `bootstrap.sh` installs it with that flag already. On native Windows nothing of PULSE's installs
  the tool: `install.py` only fetches invoke for its own run.

- `worktree-setup-versions` merged into `develop` as #21 (`7a21d88`), CI green: per-machine
  versions, `inv versions.status`, `inv windows.set-refresh-rate`, and `[packages.repo-tasks]` now
  installs the tool on Windows. No release: it waits for the user. Its own plan,
  `plans/2026-12-29-versions-from-config-and-the-win-configs-move.md`, has what is unproven.

- pyrefly-only job (card 18's rest, asked by "plans"): merged as #22 (`473ff5c`), gates green on
  Windows and in WSL. basedpyright is out of `.venv` and of the repo's current text outside evidence
  records; repo-tasks is at v0.20.0 here.

## 2026-12-29: lock file, and what is in hand

- Ordered by "plans": the lock file, `inv sync`, an `inv upgrade` that shows first, and the user's
  own files from a git repo. Landed in `develop` as #23 (`c050c3d`), no release; checked on Windows
  and, dry runs only, in WSL. Open questions for the user are in
  `plans/2026-12-29-lock-file-upgrade-and-sync.md`: where to try the first real `inv sync --yes`
  (before a release), whether a newer shipped version wins over a machine's own, the config repo's
  folder name and `identity.toml`.
- The first real run, ordered by "plans", was in a throwaway WSL distro (`pulse-sync-test`, made and
  removed the same day): install from `develop`, `sync --yes` back, `upgrade --apply`, removals, the
  config repo option. Three faults, fixed in #24 (`dbf5d20`): Node read from `PATH`, a
  branch-installed git tool read as its version number, global npm packages not rechecked under a
  new Node. Not run for real: native Windows. "plans" decided: the folder name stays, no
  `identity.toml` for now, and which lock wins is asked later.
- From win-configs: `overrides.absorb` judges config files by the incoming `overrides.toml`, and the
  docs list every seeded file (#25, `6d11026`).
- The WSL checkout fetches `develop` only: fetch a branch by name and check out `FETCH_HEAD`, and
  chain with `&&`. A failed checkout once let the old `inv upgrade` apply skill updates there.
- Sessions: Opus only where something is still undecided that Sonnet cannot settle; building a
  direction already written is Sonnet work (the user, through "plans", 2026-12-29).
- The stage-hunks rule is in the global git rules and deployed (the user's yes, 2026-12-30).

## 2026-12-30: the move out of the private Windows configs repo

- The UTF-8 rule is deployed (`168dc27`), on the user's yes; its measurement is due a week later.
- "plans" asked for the rest of the move. `win-move` built it, it is merged (#26) and the session is
  closed. This PC's daily hardware-logs task runs from this repo, and "plans" was told.
- **Waiting on the user:** release `v0.4.0` (asked in the tab; last tag `v0.3.0`). It needs clean
  installs on Linux and Windows first.
- After the release: the second PC runs `spowse self.update` and
  `spowse windows.schedule-hardware-logs`, then the other repo's counter removes its script.
- Five open questions are in `plans/2026-12-29-versions-from-config-and-the-win-configs-move.md`, to
  ask one at a time.
- That repo's name is private since 2026-12-29: the outgoing scan stops new lines that carry it.

## 2026-12-31: the night's tooling job from "plans"

- `deploy.status` now checks the run-time files (#27, plan retired). No release was cut.
- On this PC it shows 24 Herdr mod files that differ from the pinned checkout. Not redeployed.
- The venv-shim redeploy (`plans/2026-12-20-venv-shim-drops-piped-input.md`) waits for a moment with
  no other session on this PC.

## Where things stand (2027-01-01)

- `v0.4.0` is released and on all four machines; what each got and what was left is in
  `plans/2026-12-31-roll-out-v0-4-0-to-the-machines.md`. The "waiting on the user: release" line
  above is done.
- Two global rules the user agreed to ("yes to both", 2027-01-02) are in `config/agents-md` and
  deployed on this PC only: the failure rule (`d87f215`) and the keyring naming rule (`fad54c5`,
  which also holds both evidence notes). Other machines get them at a release.
- Atkinson Hyperlegible Next is in the setup (#31, not released) and installed on this PC, asked by
  "plans". Geist is the user's fallback and is not installed. The Linux install is unit-tested only.
- **Sent to "plans", waiting on the user there:** which rules may move into skills
  (`plans/2026-12-26-halve-the-global-instructions-file.md`).
- Later: Obsidian on the Linux computer (sudo password), the old Windows PC's default Python 3.7,
  private names in pushed history (the user decides), the venv-shim redeploy on this PC.

## The orders of 2027-01-02

Given by the user in the win-configs tab; their words are in the plans store,
`win-configs/2027-01-02-monitoring-pc-cleanup-and-open-threads.md`.

- **Git settings (`git-push-ssh`, `git-no-login`), asked by "win-configs"** (report back to it).
  This PC is done: `overrides.absorb` from win-configs, `deploy.all --name git-no-login`,
  `git.apply-settings`, all checked. The old PC (reached over SSH from this one) has nothing applied
  yet: it has no SSH key, `gh` is not logged in, its push goes over HTTPS with the stored login of
  the system-wide git. Its stale GitHub host key is replaced. Waiting on the user: may I make a key
  there without a passphrase, add it to their GitHub account with this PC's `gh`, then turn both on
  (its own overrides.toml with the two sections, `spowse git.apply-settings`, `deploy.all`,
  `windows.configure-environment`).
- **Hardware monitor by configuration, asked by "plans"** (report to it): logging on, all sensors,
  every 5 s, one file a day, tray items, web server local only, no clicking; admin steps as commands
  for the user. Facts: the store's
  `win-configs/2026-12-30-hardware-monitor-logs-forever-on-both-pcs.md`. Not the wider monitoring
  design. PC decisions that wait for the user go on Crowley; keep heavy runs to 2 test workers.
  - Merged into develop (#32), not released. The monitor can't listen on one address, so a firewall
    rule closes its port.
  - Left: "win-configs" was asked to turn `librehardwaremonitor` on in its overrides.toml; then
    absorb it here and the user runs `spowse windows.configure-hardware-monitor` in an admin
    terminal (a second time for tray items where a PC has no log). The old PC gets it with a release.
    Then check: rows written, port closed from outside, settings kept after a restart.

## Open

- No checker reads the two Python files under `config/`; their `keyring` imports resolve only in the
  keyring tool's environment (`inv configs.check-include` names them).
- Card 32 covered two names. The others still in current files are written up in
  `plans/2026-12-25-private-names-in-published-history.md`.
- Closed by "plans" 2026-12-28. Left: the venv shim deploy (its plan), the names above, and the four
  landed plans that owe retirement (`plans/2026-12-28-roadmap.md`).

- Plans already on the remote name two private repos, mostly in `source_repo:`. For
  `plans/2026-12-25-private-names-in-published-history.md`; filing with `--for` writes such a line.

- `bootstrap.sh`'s piped uv installer is mended (2026-12-28). Its `UV_NO_MODIFY_PATH=1` was set on
  `curl`, so it never reached the installer; it is dropped, which keeps today's behaviour. Whether
  uv should leave the shell files alone on a fresh machine is open.

- Antigravity's budget for all rules is 20,000 tokens; past it rules become file pointers. Seen with
  agy 1.6.4: an empty repo gets everything inline; this repo, whose `AGENTS.md` is 30 KB, gets the
  continuation and `AGENTS.md` inline and only the path of `GEMINI.md`. Only shorter global rules or
  a shorter `AGENTS.md` change that, and shortening the global rules is for "plans" to approve.
  Nothing warns when the rules grow further.
- Cursor: nothing measured, and it has no sandbox on Windows.
