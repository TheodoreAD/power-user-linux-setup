---
status: in-progress
updated: 2026-12-22
source_repo: personal/ataraxia
source_session: 9ec3dcb2-c87c-4443-a52a-039451688a46.jsonl
source_moment: 2026-12-19T23:45:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Api keys live in the os credential store

## Context

A cross-repo preference of the user's that the global instructions do not hold yet: an API key is
kept in the operating system's credential store, never in a file or a repo. It came up while
deciding how a tool of ours would pay for model calls from the subscription's API credit. It is
recorded in the filing repo's docs/dev/knowledge.md, which only that repo's sessions read.

## Evidence

- The user, 2026-12-19, answering where an API key should live (a file under `~/.config` had been
  proposed): "the api keys should live in the os store via keychain".
- The transcript is `source_session` above, in the filing repo's sessions; search it for the quoted
  phrase.
- No key is stored anywhere yet: "i think i've claimed the $100 api stuff already, but didn't store
  an api key anywhere."

## Open questions

- [DECISION: the `keyring` package on every machine, read at the moment of the call. With no usable
  store the tool stops and prints the fix; no file and no environment variable as a fallback.
  Another vendor's program uses its own key command, and only without one gets the key in that one
  child process's environment. Decided 2026-12-22 by the session "Finish skills, herdr, and v0.1.0
  handover" on the owner's delegation, not by the owner: asked, they answered "this should go to the
  orchestrating agent and the agent that is building the orchestration skill". (decided 2026-12-22)]
  - The question as it stood: which store on each machine, and through what? Proposed: the `keyring`
    Python package (Windows Credential Manager, macOS Keychain, Secret Service on Linux), read at
    the moment of the call and never exported to the environment. A headless Linux or WSL session
    may have no Secret Service running; say what happens there.

## Recommended direction

Written 2026-12-22. The rule is live on the Windows machine, deployed there the same day from
`master` at e078619 by another session; the `keyring` command it names is not installed yet:

- the rule, `config/agents-md/research.md`, "Giving a tool an API key or another secret", with its
  evidence under the same heading in `contributing/global-agents-md.md`;
- `[packages.python-keyring]` in `setup.toml` covers Windows too, and a `config_files` mapping can
  name its own `platforms`, because uv reads its config from another path there.

**Left, in this order:**

1. **Install the `keyring` command on the Windows machine**: `inv python.install-tools`, from the
   main checkout once it can be pulled. Not from a worktree or a scratch clone: the task also
   installs `spowse` as editable, which would then point at that copy. The checkout is behind
   `master` and holds another session's uncommitted files, which the owner has been asked about.
2. **On the Linux machine**, after a pull there: `inv deploy.all --name agents-md`, then
   `inv python.install-tools`.
3. **One sentence in `docs/configuration.md`** on `platforms` inside a `config_files` mapping. That
   file is one of the uncommitted ones; `setup.toml`'s header has the field meanwhile.
4. **Retire this plan.** Whether Windows Credential Manager answers over SSH stays open in the
   evidence section and doesn't hold the plan.
