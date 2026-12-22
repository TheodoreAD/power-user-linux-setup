---
status: idea
updated: 2026-12-20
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

- [NEEDS CLARIFICATION: which store on each machine, and through what? Proposed: the `keyring`
  Python package (Windows Credential Manager, macOS Keychain, Secret Service on Linux), read at the
  moment of the call and never exported to the environment. A headless Linux or WSL session may have
  no Secret Service running; say what happens there.]

## Recommended direction

Add a short rule to the global instructions' fragment on tool configuration: a secret is read from
the OS credential store through one named mechanism, never from a file under the XDG config
directory, never committed, never printed. Name the mechanism once the question above is answered,
and say how a tool of ours reports a missing key (the command to store it).
