# Contributing

Repo-development notes for anyone working on power-user-linux-setup itself — not needed just to
_use_ it (see the [docs site](https://theodoread.github.io/power-user-linux-setup/) for that).

## Dev environment & tests

See [tests/README.md](tests/README.md): `inv dev-env.setup` once after cloning (`uv sync` +
`direnv allow`), then plain `pytest` (or `inv test.unit`) — no `uv run` prefix, no manual
activation. Tests live in `tests/unit/`; there is deliberately no integration tier (see
`tests/README.md`).

## Code quality

This repo lints/formats Python with [ruff](https://docs.astral.sh/ruff/) and formats
JSON/TOML/Markdown/YAML/Dockerfile with [dprint](https://dprint.dev/), both declared in the `dev`
dependency group. `ruff.toml`/`pyrightconfig.json`/`dprint.json`/`pytest.ini`/`.editorconfig` are
all committed. `pytest.ini`, `pyrightconfig.json` and `.editorconfig` are still pulled whole from
[`repo-tasks`](https://github.com/TheodoreAD/repo-tasks)'s canonical copies (`inv configs.pull`).
Ruff, dprint and pyrefly are **layered** (since repo-tasks v0.12.0): the shipped profile is
`.repo-tasks/<tool>-base.*`, rewritten by a pull and never edited here, and the root `ruff.toml`,
`dprint.json` and `pyrefly.toml` extend it and hold only this repo's own choices. `inv doctor` asks
each tool what it loaded, and `inv configs.migrate` moved this repo, once. `inv configs.diff` checks
for drift without writing anything; a genuine local tuning here gets promoted back into
`repo-tasks`' shipped baseline via that repo's own `inv configs.promote` (see
[`contributing/repo-family-architecture.md`](contributing/repo-family-architecture.md), and
[`contributing/quality-tooling.md`](contributing/quality-tooling.md) for why each tool is tuned the
way it is). `dprint.json` still lists its plugins in `[packages.dprint]` in `setup.toml` too — keep
the two in sync by hand, since `setup.toml` drives what actually gets installed on this machine
independent of `configs.pull`.

Don't call `ruff`/`dprint` directly — always go through the `inv quality.*` tasks below. They bake
in required flags (see the note below) and keep the tools' invocation in one place instead of
scattered across every contributor's/agent's memory of the right command line.

```shell
inv quality.precommit   # fix, check, build the docs — the one command before calling a change done
```

That's `fix` (fix everything auto-fixable), then `check` (verify clean), then `docs.build` — each of
the first two in turn a `pre=`-chain of the individual `<category>_check` / `<category>_apply` tasks
(`_check` never writes, `_apply` fixes what's auto-fixable):

```shell
inv quality.check   # lint_check + format_check + type_check + shell_check + shell_format_check +
                     # workflow_check + dockerfile_check + link_check + deps_check +
                     # untested_modules + unit — CI-style gate, no changes written
inv quality.fix      # lint_apply + format_apply + shell_format_apply — fixes everything auto-fixable
```

Individually, in the `quality` namespace: `lint-check`, `lint-apply`, `format-check`,
`format-apply`, `type-check`, `verify-types`, `shell-check`, `shell-format-check`,
`shell-format-apply`, `workflow-check`, `dockerfile-check`. Four members of the `check` chain live
in other namespaces and are invocable there: `inv docs.link-check`, `inv test.untested-modules`,
`inv test.unit`, and `inv deps.check` — published here like every other `repo-tasks` namespace, so a
gate failure on lock drift can be re-run on its own to see what it objected to.

> [!NOTE]
> `dprint fmt`/`dprint check` need `--config-discovery=ignore-descendants` (already baked into the
> `inv quality.*` tasks) — without it, dprint's config-discovery walks into
> `cli-allowlist/rules/dprint.json` (the allowlist pipeline's classification-rules file for the
> `dprint` _tool_, an unrelated file that happens to share dprint's own config filename) and
> misreads it as a nested sub-project config.

> [!WARNING]
> When adding a new `!!! NOTE`/`!!! WARNING` mkdocs admonition to `docs/*.md`, put a **blank line**
> between the `!!! TYPE` marker and its indented body. Without one, dprint's markdown plugin parses
> the body as a lazy paragraph continuation and strips its indentation on format — silently breaking
> the admonition into a plain paragraph (mkdocs-material then renders the literal `!!!
> TYPE` text
> instead of a callout box, and `dprint check`/`ruff`/pytest all stay green since nothing about this
> is a lint error). Unrelated to `markdown.textWrap`, which is `"always"` — hard-wrap prose at the
> markdown `lineWidth` of 100. Don't change it to `"never"`, which does not mean "leave wrapping
> alone" but "never insert a line break", i.e. join every paragraph onto one line. See
> [`contributing/quality-tooling.md`](contributing/quality-tooling.md).

## Docs site

The published site is built from `docs/` and `mkdocs.yml` by [zensical](https://zensical.org/),
which `.github/workflows/publish_on_push.yml` runs as `zensical build --strict` when a release
reaches `master`, so the site describes the released version. Locally:

```shell
inv docs.serve        # zensical serve — live reload while writing
inv docs.build        # zensical build --strict, the exact version and command CI runs
inv docs.clean        # remove the built site/
```

`zensical` is not a dependency of `repo-tasks`. It is pinned once, in this repo's `pyproject.toml` —
the `docs` dependency group, which `[tool.uv] default-groups` makes part of an ordinary `uv sync`,
so `inv dev-env.setup` installs it and direnv's `.venv/bin` puts it ahead of anything on `PATH`. The
Pages workflow resolves the same pin from `uv.lock`
(`uv run --only-group docs --frozen zensical build --strict`), so a green local build is a green
deploy.

> [!NOTE]
> Until 2026-09-04 the pin was declared twice — a `requirements-docs.txt` only CI read, against
> `[packages.zensical]` in `setup.toml` installing it unpinned machine-wide — and the two drifted.
> Measured 2026-09-02: a generated table cell containing `[certs]` — a bare bracket, which markdown
> reads as a link reference — passed locally on zensical 0.0.57 and failed CI's pinned 0.0.44 with
> `unresolved link reference`. `setup.toml`'s entry stays, for other repos and for the human at the
> shell; inside this repo the venv's copy wins, which is the point.

The built `site/` is gitignored.

**Shape of a page.** Every `docs/*.md` page opens with one line naming what the page is for, before
any heading, admonition or URL, and ends with a `## See also` of two to four links chosen for what a
reader of that page wants next. Diagrams are mermaid fences, never image files — the rationale and
the render check are in [`contributing/zensical.md`](contributing/zensical.md). The nav in
`mkdocs.yml` groups pages by topic, not by audience or by whose machine they came from; the comments
on the `nav:` tree say why each group is where it is. A page that describes one machine's hardware
or a vendor app still lives in `docs/`, categorised, because search is how those pages get found.

> [!WARNING]
> A scripted edit across many pages needs an eyes-on pass over the result. The 2026-09-02 sweep that
> added the opener line to 38 pages dropped the blank line after it, so dprint folded the next block
> into the paragraph — inlining the admonition on `kubernetes.md`/`gcloud.md` and the autolinks on
> `golang.md`/`rust.md`/`js.md`. `inv quality.precommit` and `zensical build --strict` both stayed
> green; the admonition warning above already says why. It was caught by reading the files, and
> confirmed fixed in the built HTML rather than in the source.

> [!NOTE]
> **Renaming a heading is an anchor change, and the gate catches it now** — as of 2026-09-04 there
> is no manual step. `inv quality.precommit` runs `inv docs.link-check`, which resolves the fragment
> as well as the file against the union of what python-markdown and github.com would emit as a slug,
> and then builds the site with `zensical build --strict` behind it. The build is in `precommit` and
> not in `quality.check`, because it writes `site/` and `check` is the read-only half.
>
> The two checks have different reach and the difference matters here: `--strict` only walks
> `docs_dir`, so an anchor written in this file, `AGENTS.md`, `contributing/*.md` or `plans/*.md` is
> covered by `link-check` alone. CI runs both — `ci.yml`'s `docs` job on every push _and_ pull
> request, `publish_on_push.yml` when a release reaches `master`.
>
> Why nothing else can see this class of break, and the two red deploys it cost before either check
> existed, are under "Renaming a heading is an anchor change" in
> [`contributing/zensical.md`](contributing/zensical.md) — linked without a fragment on purpose,
> since `docs_dir` is `docs/` and `--strict` never builds this file or that one.

## Naming a task

`inv <namespace>.<task>` should read as an imperative command — the namespace is the subject, the
task is the action. `inv apt.install-base` is "apt: install base"; `inv zsh.fix-history` is "zsh:
fix history".

The full convention lives in the **`invoke-task-conventions-taudelta` skill**, authored in
[`agent-skills`](https://github.com/TheodoreAD/agent-skills) and installed to `~/.agents/skills/` by
`inv ai.install-skills` so it reaches every repo in the family, not just this one. Read it before
adding or renaming a task. In short: task names lead with a verb; community conventions (`status`,
`list`, `version`, `check`, `diff`) beat the rule; and a namespace that is itself the action
(`setup`, `verify`, `clean`, `deploy`, `test`) takes a scope leaf instead — `verify.all`,
`deploy.all`, `test.unit`.

Renaming a task is a code change, not a string change: the Python function name changes with the CLI
name, and `tasks/setup.py`/`tasks/wsl.py` reference task functions directly in their phase lists.
The skill's rename checklist covers the rest of the blast radius.

## Design notes

`docs/*.md` is published to the public site (`docs_dir: docs` in `mkdocs.yml`) — it's for people
_using_ this tool, not developing it. Longer implementation/design write-ups that don't belong there
live in [`contributing/`](contributing/) instead, one file per topic, never published:

- [`contributing/cli-allowlist.md`](contributing/cli-allowlist.md) — the CLI permission allowlist
  pipeline's full design rationale (companion to the trimmed
  [`docs/cli-allowlist.md`](docs/cli-allowlist.md)).
- [`contributing/zensical.md`](contributing/zensical.md) — everything verified (as opposed to
  documented) about how the zensical docs-site engine actually behaves; read before a version bump.
- [`contributing/research-library.md`](contributing/research-library.md) — design rationale for the
  shared `$RESEARCH_HOME` cross-project reference store.
- [`contributing/certs.md`](contributing/certs.md) — the corporate-CA-bundle feature's QA/fixture
  playbook (companion to [`docs/certs.md`](docs/certs.md)).
- [`contributing/repo-family-architecture.md`](contributing/repo-family-architecture.md) — what each
  of `power-user-linux-setup`/`repo-tasks`/`scaffoldapy` actually owns, the decision rule for where
  new shared work between them goes, and why the shared task runner is a global `uv tool` install.
- [`contributing/deploy.md`](contributing/deploy.md) — why every path this repo writes under `~`
  goes through `tasks/deploy.py`, the five-state classifier and its manifest, and the pitfalls hit
  building it (companion to the "Whole-file configs" section of
  [`docs/configuration.md`](docs/configuration.md)).
- [`contributing/verify.md`](contributing/verify.md) — every gotcha `inv verify.all`'s first
  implementation pass hit, and how testing (not review) caught each one.
- [`contributing/quality-tooling.md`](contributing/quality-tooling.md) — why each quality tool was
  picked and tuned the way it is (basedpyright, ruff, dprint, shellcheck/shfmt), and the traps that
  only showed up once the config met real code.
- [`contributing/chrome-ozone.md`](contributing/chrome-ozone.md) — every measured dead end in
  forcing Chrome onto X11, and why `inv chrome.status` reports rather than repairs (companion to
  [`docs/chrome.md`](docs/chrome.md)).
- [`contributing/credential-storage.md`](contributing/credential-storage.md) — the survey behind
  `inv docker.configure-credential-store`, why helm needs no package of its own, and why an existing
  plaintext entry silently suppresses every tool's secure default.

If you're about to write a "why this is built this way" section in `docs/`, it probably belongs in
`contributing/` instead — add a new per-topic file there and list it above. Exception: if the
writeup is documentation for a skill, it belongs inside that skill's own `references/` directory, so
it travels with the skill instead of staying behind in whichever repo happened to author it. That is
why most skills now live in [`agent-skills`](https://github.com/TheodoreAD/agent-skills) rather than
here; `contributing/` keeps only rationale about this repo's own mechanisms, which never leaves it.

**No skill is authored here any more** — there is no `skills/` directory. The last two moved
2026-08-28, and what stayed behind is the pattern to copy when a skill and a local mechanism are
entangled: `contributing/research-library.md` documents the `$RESEARCH_HOME` machinery this repo
deploys (the env var, the `research-update` script, the read grant), while the conventions for
_using_ a research library travel with the skill. Anything that would travel goes in the skill's
`references/`; anything that only makes sense on a machine running this repo stays here.

## Branches and releases

This repo works by gitflow, with [semantic versions](https://semver.org/).

- **`develop`** takes the work, and is the branch GitHub shows. A change comes in by pull request;
  plans, notes and very small fixes may be pushed directly. It may be broken for a while.
- **`master`** holds what was released. It moves by a release or a hotfix only, through a pull
  request merged with a merge commit.
- **`stable`** is a tag. It names the latest release that passed its tests, and it is what every
  installer and every installed machine follows. Only CI moves it.

### What a version number promises

Nobody imports this repo, so the promise is made to a machine that already has it, and whose owner
runs `spowse self.update` and then `inv setup`.

- **Minor, 0.2.3 to 0.3.0: anything may change, and it may break something.** That is what a version
  below 1.0 means. If the owner has to act, or something they may rely on is gone, the release notes
  say so first. Examples: a step to do by hand after the update; a new, removed or renamed package,
  task or option of `spowse`, key in `setup.toml` or variable `PULSE_…`; a deployed file with other
  contents; another default.
- **Patch, 0.2.3 to 0.2.4: only repairs.** What was promised now works, and nobody has to act.
  Documentation and internals are patches too.
- **1.0.0** comes when the owner of this repo decides it. From then on, what breaks something is a
  major version.

Tasks that only exist inside this checkout (`quality`, `catalog` and the others that `spowse` does
not show) promise nothing. In doubt, take the larger part.

`develop` holds the next version as `X.Y.0.dev0`, which is never a released number.

### Releasing

A release is asked for by the owner. Each task prints the next one.

1. `inv gitflow.release-start --bump minor` cuts `release/X.Y.0` from `develop`, and
   `inv gitflow.release-push` puts it on GitHub. Fixes are committed on that branch.
2. Test as much as the change calls for. The unit tests and CI are there to catch crashes and what
   regular changes break, so a routine release needs them green and no more. Install on clean
   machines when a test failed, or when the change is significant, which the agent releasing judges:
   the installers, the bootstrap, what `inv setup` installs or in what order, anything that asks for
   sudo or input. The installs are `install.sh --ref release/X.Y.0` in a Linux VM or in WSL, and
   `install.py --ref release/X.Y.0` in a Windows VM, each with a real `inv setup`; pick the ones the
   change or the failure calls for. No CI covers a GNOME desktop or Windows. **Run them one at a
   time, and beside no other heavy run**: together they take more than the machine can safely give.
3. `inv gitflow.release-finish` opens the pull request into `master`, where CI builds the container
   too. Merge it with a merge commit.
4. `inv gitflow.release-finalize` tags `vX.Y.Z` on `master` and opens the pull request that brings
   the release back into `develop`; merge that with a merge commit as well. **The tag publishes**:
   it starts `devcontainer.yml`, which moves `stable` once its gates pass. Check with
   `git ls-remote --tags origin stable`.
5. Release notes: the `release-herald` skill drafts them from the pull requests.

A published tag is never moved or deleted, and `stable` never goes back. So a bad release is
repaired by the next patch: `inv gitflow.hotfix-start --bump patch` starts from `master` and carries
the repair alone. If the gates fail on a tag for a reason that is not the code, such as a network
failure, run the workflow again on that tag: `gh workflow run devcontainer.yml --ref vX.Y.Z`.

Nothing here runs on a schedule, and nobody has to remember a release: whoever finishes work that is
worth releasing offers it to the owner.
