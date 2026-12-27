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
- **Kept in quarantine** by the user, 2026-12-23 (_"keep all in quarantine"_) — npm's token, gcloud,
  gmailctl, opencode, atuin, Terraform, and Gemini CLI's Google login. Grok Build joins them: its
  login is `~/.grok/auth.json`. For Gemini `GEMINI_FORCE_ENCRYPTED_FILE_STORAGE=true` tries the
  store first; not tried here.

## WSL uses the Windows store

- [DECISION: WSL uses the Windows store. User, 2026-12-23: _"yes. can we use only the windows store
  in wsl instead of the linux one, or would that not make sense?"_. It makes sense, and is built:
  `inv secrets.use-windows-store`, `config/wsl/`, `docs/secrets.md`.]

Only is not quite possible: `glab`, Copilot CLI, Codex, `jira-cli` and `gog` speak to a Secret
Service and nothing else. No ready program offers Windows' store as one (searched 2026-12-23).
Writing it is an option if one of them is needed in WSL.

They work with the distro's own keyring, as on plain Linux, once it is unlocked. Tried with Codex
and a made-up key, on Ubuntu and in WSL, 2026-12-23: the login lands in the keyring and in no file.
With the keyring locked it fails, and in WSL a window asks for the keyring's password.

### Its own keyring, without a password to type

The user, 2026-12-23: _"can't we use sudoless wsl that doesn't need a paswword, or something?"_

The keyring's password has nothing to do with sudo, which `inv wsl-distro.install` already makes
passwordless. A keyring with an empty password never asks, but is then a readable file.

**Built, 2026-12-27**: a random password that nobody knows, made by `inv secrets.use-windows-store`
and kept in the Windows store. The distro's own `gnome-keyring-daemon.service` starts with it,
through a drop-in. (A service that ran `gnome-keyring-daemon --unlock` beside it failed: that starts
a second daemon and does not reach the running one. D-Bus starts a locked one of its own as well, so
it is told to use the service.) `docs/wsl.md` ruled out an unattended unlock because the password
would lie in the clear on the same disk as the keyring; here Windows encrypts it with the user's
sign-in. A keyring that exists already with another password is left alone.

## Open questions

- [UNVERIFIED: Where opencode keeps its database, and that a real Bitwarden login works with
  `secrets.put --bitwarden`: that needs the user's own account.]
- [NEEDS CLARIFICATION: Should Linux's ssh use `spowse-askpass` too? It passed there with an
  unlocked GNOME keyring. Recommended: leave it, since the desktop unlocks SSH keys already.]

## Recommended direction

1. Bitwarden for real, with the user there to type the master password.
2. Close out: the decisions above move to `contributing/credential-storage.md`, this plan retires.
