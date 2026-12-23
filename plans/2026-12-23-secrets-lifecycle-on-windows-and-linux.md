---
status: in-progress
updated: 2026-12-23
---

# Secrets on Windows and Linux: what needs one, and its whole life

## Context

The user, 2026-12-23: _"all the secrets should be in the os store, accessed as cleanly as possible
through whatever tool needs them, and contributed with keycloak or whatever other scripted ways we
can do. we need to understand what will require secrets, and the entire lifecycle of secrets on both
win and linux"_. "Keycloak" is read here as `keyring`, the command this repo already installs.

The inventory and the lifecycle are in `docs/secrets.md` since 2026-12-23, and this plan holds what
is still open. The rule for our own tools exists (`config/agents-md/research.md`, "Giving a tool an
API key or another secret"), and so does the Linux side of docker, helm and uv
(`contributing/credential-storage.md`).

Built 2026-12-23, and tried in the Windows VM without admin: SSH passphrases (`docs/ssh.md`), docker
and helm, the host keys of GitHub and GitLab, and `inv secrets.check`, `put` and `remove`
(`tasks/secret.py`).

## Decisions

- [DECISION: Bitwarden holds what can't be made again. User, 2026-12-23: _"i use bitwarden."_]
- [DECISION: A tool that can only keep its secret in a plain file is **in quarantine** until the
  user decides about it. User, 2026-12-23: _"it's ok for claude if there's no alternative, it could
  be even for others, but we keep them in quarantine until we decide"_. Claude Code is let through.]

## Quarantine

`inv secrets.check` names these files and doesn't fail because of them. Installing the tools is not
blocked: having gcloud or atuin is no secret, signing in is, and that is the user's own step.
gcloud, atuin and glab are off by default in `setup.toml` anyway.

- **Let through** — Claude Code.
- **Waiting** — npm's token, gcloud, gmailctl, opencode, atuin, Terraform, and Gemini CLI's Google
  login. For Gemini `GEMINI_FORCE_ENCRYPTED_FILE_STORAGE=true` tries the store first; not tried
  here.

## WSL can use the Windows store

Tried in the Windows VM, 2026-12-23, from a fresh Ubuntu-24.04 distro with nothing set up in it:

- **`docker-credential-wincred.exe`** stored, read and erased an entry, 0.5 s for the first. Docker
  runs `docker-credential-<credsStore>`, so `"credsStore": "wincred.exe"` in the distro names it.
- **`keyring.exe`** did the same. Its output ends in CRLF, so a reader strips both characters.

Nothing has to be unlocked, unlike the GNOME keyring there. It works through Windows' `PATH`, which
WSL adds by default (`appendWindowsPath`), and starts Windows programs, which a company may turn
off.

## Open questions

- [NEEDS CLARIFICATION: Should spowse in WSL use the Windows store? Recommended: yes, when the
  distro's own store doesn't answer and the Windows program does, for docker, helm, uv and
  `inv secrets.*`. One place for each secret on that PC. Without an answer WSL stays as it is.]

- [NEEDS CLARIFICATION: Which quarantined tools are let through?]
- [UNVERIFIED: Where opencode keeps its database, and that a real Bitwarden login works with
  `secrets.put --bitwarden`: that needs the user's own account.]
- [NEEDS CLARIFICATION: Should Linux's ssh use `spowse-askpass` too? It passed there with an
  unlocked GNOME keyring. Recommended: leave it, since the desktop unlocks SSH keys already.]

## Recommended direction

1. WSL with the Windows store, once decided.
2. Bitwarden for real, with the user there to type the master password.
3. Close out: the decisions above move to `contributing/credential-storage.md`, this plan retires.
