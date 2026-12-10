### Installing a tool on this machine [needs setup.toml]

Never as a one-off manual step: `curl | bash`, a release tarball into `~/.local/bin`,
`gh extension install`. Every tool is a `[packages.<name>]` entry in `power-user-linux-setup`'s
`setup.toml`, installed by its `inv` task, or the machine silently diverges from its own setup and
the next machine never gets it. Look for a maintained PyPI wrapper first (`shellcheck-py`,
`shfmt-py`, `actionlint-py`, `act-bin` — `method = "uv-tool"`) before any other method, so setup
stays one mechanism deep.

A tool a repo's quality gate or test tasks run also goes in that repo's dependency group — the
user-wide install is for the human at the shell, the group is what CI and consumers resolve.
