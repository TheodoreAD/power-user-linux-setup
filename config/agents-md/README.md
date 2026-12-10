# `~/.agents/AGENTS.md` fragments

The assembled `~/.agents/AGENTS.md` is built from the fragments in this directory, in `order`. Each
one owns a single subject, and contributes exactly the `##` cluster named after it:

| **order** | **fragment**               | **cluster**                    | **platforms**  |
| --------- | -------------------------- | ------------------------------ | -------------- |
| **5**     | `preamble.md`              | (title, assembly note, legend) | linux, windows |
| **10**    | `agent-knowledge.md`       | Agent instructions & knowledge | linux, windows |
| **11**    | `agent-knowledge.linux.md` | (supplement of the above)      | linux          |
| **20**    | `git.md`                   | Git & commits                  | linux, windows |
| **21**    | `git.linux.md`             | Git & commits (supplement)     | linux          |
| **22**    | `git.windows.md`           | Git & commits (supplement)     | windows        |
| **30**    | `bash.md`                  | Bash & tool use                | linux, windows |
| **31**    | `bash.linux.md`            | Bash & tool use (supplement)   | linux          |
| **32**    | `bash.windows.md`          | Bash & tool use (supplement)   | windows        |
| **40**    | `research.md`              | Research & design              | linux, windows |
| **41**    | `research.linux.md`        | Research & design (supplement) | linux          |
| **50**    | `verification.md`          | Verification                   | linux, windows |
| **51**    | `verification.linux.md`    | Verification (supplement)      | linux          |
| **60**    | `collaboration.md`         | Collaboration & output         | linux, windows |

Each fragment contributes whole `##` sections; the assembler never merges at the rule level, so no
cluster is split across two fragments. With one cluster per fragment that holds by construction.

**The one exception is a platform supplement**, `<parent>.<platform>.md`. It holds the rules of its
parent's cluster that are true on one platform only (the ssh keyring, sudo, zsh and the Bash tool on
Linux; PowerShell on Windows), as `###` rules with no `##` heading of its own. It sits at the order
right after its parent, so its rules land under the parent's heading. Every fragment declares its
`platforms` in `setup.toml` and the assembler drops the ones that leave out this machine, so a
supplement is how one cluster says different things per platform without a rule living half in two
places. A rule true on both platforms belongs in the parent, never in two supplements.

Design, rationale, and the rule-by-rule triage behind the split:
`plans/2026-08-26-agent-artifact-authoring-decoupling.md`, "Design — the assembled
`~/.agents/AGENTS.md`". Each rule's evidence and the admission criteria for a new one stay in
`contributing/global-agents-md.md`.

## Which fragment a rule belongs in

**What the rule is about** — the subject, not what it depends on. A rule about staging a commit goes
in `git.md` whether or not it names an `inv` task; a rule about choosing a Bash tool goes in
`bash.md` whether or not it names Claude Code's.

This is deliberate. Roughly ten of the rules are a portable principle wearing a local instantiation
("About to commit" is universal and names `inv quality.precommit`), and a rule may not live half in
one fragment and half in another — so filing by dependency would force each of those to a side and
misdescribe it. Dependency is a label instead, which a rule can carry without moving.

## Labels: what a rule assumes

A rule heading may end with a bracketed label. Two shapes, and no others:

- `[Claude Code]` — the rule describes one harness and does not transfer to another. These are
  deliberate and stay; the expectation is that a second harness gets its own rules alongside, not
  that these get generalised into vagueness.
- `[needs <thing>]` — the rule holds because PULSE installed that thing, and stops being true if it
  is removed. Where `<thing>` is a bare name it must be a `[packages.*]` entry in `setup.toml`, so
  the claim stays checkable; it may also name a file or a mechanism, as the sudo and ssh rules do.

No label means the rule assumes neither and holds anywhere. `tests/unit/test_agents_md.py` enforces
the vocabulary and that a package-shaped label names a package that exists.

The point of a checkable label is that something checks it:

```shell
inv ai.check-rule-prerequisites   # read-only
```

It reads every `[needs …]` label and reports any rule whose package is undeclared, disabled, or
excluded by `PULSE_EXCLUDE_TAGS` — the case where a rule keeps asserting into every session
something this machine no longer provides. Config-level by design: whether the binary is physically
present is `inv verify.all`'s job, and leaving that out is what lets this run without invoking
anything.

The half of that which is deterministic — does `setup.toml` declare the package, and not as
`enabled = false` — is also a unit test, so the quality gate and CI catch it on the commit that
breaks it. The rest stays on-demand on purpose: a container or WSL profile excluding the `dev` tag
makes `[needs direnv]` legitimately false, and a gate that failed on that would break `inv setup`
for a machine that is configured correctly.

## Editing

Edit a fragment, then `inv deploy.all --name agents-md`. Never edit `~/.agents/AGENTS.md` directly:
it is regenerated in full from these fragments, so nothing at the destination is a source of truth.

A hand-edit there is caught rather than clobbered — `deploy.classify` compares the file against what
PULSE last wrote, and `deploy.deploy` prints the diff and asks, defaulting to keeping your version —
but the edit still only exists on that one machine until it is ported back into a fragment here.
That protection is the deploy manifest's, not the markers': unlike `~/.zshrc`, where
`util.ensure_block` writes one region into a file the user owns, this whole file is PULSE-owned and
rewritten end to end. The `<!-- PULSE::agents-md/<stem> -->` markers are provenance — they say which
fragment to go edit for a given section — not an ownership boundary.
