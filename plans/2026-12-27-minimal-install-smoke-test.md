---
status: idea
updated: 2026-12-27
---

# A minimal test with real installs

## Context

The user, 2026-12-27, on testing releases: "perhaps we could have a minimal test with real installs
for just a few of the things that are usually installed to smoke test". Full installs on clean
machines stay for significant changes (`CONTRIBUTING.md`, "Releasing").

What CI already installs for real: `install.sh --bootstrap-only` on every push
(`install-smoke.yml`), and a whole headless `inv setup` in a container on a pull request into
`master` and on a tag (`devcontainer.yml`). Nothing installs on Windows.

## Recommended direction

One job on `windows-latest`, in the shared gates so that it also runs on a release:

- `install.py` on the commit under test, up to the bootstrap.
- A few usual packages through `inv scoop.install-packages`, narrowed to `git`, `pwsh` and `uv`.
- `inv deploy.all --name agents-md` and `--name venv-shims`, then `inv verify.all` on just these.

Not WSL: GitHub's Windows runners are a poor host for it, and it stays a test run by hand.

## Open questions

- How to narrow `inv scoop.install-packages` to a few names: tags exclude, they do not select.
- Whether `install.py` accepts a local checkout as its source, as `install.sh --repo-url` does.
