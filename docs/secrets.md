# Secrets

Every password, token and key on this machine belongs in the operating system's credential store,
and the tool that needs it reads it from there at the moment of use: Windows Credential Manager on
Windows, the GNOME keyring (the Secret Service) on Linux.

```shell
inv secrets.check                                        # what is missing, and what sits in a plain file
inv secrets.put <service> <name>                         # asks for the value and stores it
inv secrets.put <service> <name> --bitwarden <item>      # takes it from Bitwarden instead
inv secrets.remove <service> <name>                      # deletes it here, after you revoked it
```

`secrets.check` prints names and paths, never a value. It also names each SSH key without a
passphrase. `secrets.put` keeps a list of names in `~/.config/power-user-linux-setup/secrets.toml`,
so the check can say what is gone; add `--revoke <address>` to be shown later where to revoke it.

## What the store protects against

A stolen disk, a backup and another account can't read it. **A program you run yourself can**,
without a question. So give a token as few rights as it needs, and an end date where the service has
one.

- **On Windows** it is open whenever you are signed in. An entry holds at most 1,280 characters.
- **On a Linux desktop** signing in opens it. On a server, and in WSL where Windows has no spowse,
  it stays locked until somebody types its password; see [wsl.md](wsl.md), "The secret store, and
  unlocking it".

## In WSL: the Windows store

`inv secrets.use-windows-store` makes a distro keep its secrets in Windows Credential Manager. It is
part of `inv setup` in WSL, and does nothing where Windows doesn't have spowse. Nothing has to be
unlocked, services included, and there is one place for the secrets of both sides.

- **Moved over**: everything built on `keyring` (uv, Px, `inv secrets.*`), docker, helm, and SSH
  passphrases. SSH keys made in WSL are its own, with entries of their own, named after the distro.
- **`gh`** in WSL uses the login of `gh` on Windows, asked for at each call.
- **Still in the distro's own keyring**: `glab`, Copilot CLI, Codex, `jira-cli` and `gog`, which
  speak to nothing else. That keyring gets a long random password, which Windows' store keeps, and
  it starts unlocked with that. Nobody types or sees it. A keyring that has a password of your own
  already is left alone, and stays locked until you type it.
- **What was in the Linux keyring stays there.** Put it in again, or sign in again.
- **It needs** Windows' `PATH` in WSL, which is the default, and permission to start Windows
  programs from it, which a company may take away.

## How each tool gets its secret

**In the store by themselves:**

- **`gh`** — `gh auth login`. When the store fails it can write the token to a plain file without
  saying so, which `secrets.check` finds.
- **`glab`** — `glab auth login --stdin`. `GLAB_USE_KEYRING=true` makes it fail instead of using a
  file.
- **Copilot CLI** — signs in through the browser, and asks before it uses a plain file: refuse.
- **Px**, the company proxy — `inv proxy.install`, or `inv secrets.put Px <login>`.
- **`jira-cli`** — `inv secrets.put jira-cli <login>`.

**In the store once this repo has set them up:**

- **SSH keys** — the passphrase is in the store; see [ssh.md](ssh.md).
- **docker and helm** — `inv docker.configure-credential-store`, on Windows part of `inv setup`.
  Then `docker login` and `helm registry login` as usual.
- **uv** — reads the store through `keyring`. Don't use `uv auth login`, which writes a plain file.

**In the store after a setting of your own:**

- **Codex** — `cli_auth_credentials_store = "keyring"` in `~/.codex/config.toml`, before signing in.
  `inv tools.enable codex` writes it.
- **kubectl** — an `exec` entry in the kubeconfig that names a command. Otherwise the token is in
  it.

**In quarantine**, because they can only use a plain file:

- npm's token, gcloud, gmailctl, opencode, atuin, Terraform, Grok Build, and Gemini CLI's Google
  login.
- `secrets.check` shows them on every run but doesn't fail because of them.
- **Claude Code** is the one let through: only on macOS does it use the store.

## The life of a secret

1. **Make** it on the machine that uses it, one for each machine. A lost PC is then one thing to
   revoke.
2. **Put it in** through the tool's own login, or `inv secrets.put`. Never on a command line, which
   other programs and the shell's history can see.
3. **Check** with `inv secrets.check`.
4. **Replace** it by putting in the new one and trying it before the old one is revoked.
5. **On a new PC**, make a new one. Neither store is copied.
6. **Revoke** it at the service first, then delete it here. Most logouts only delete.

## Bitwarden

It is for what can't be made again: recovery codes, and keys somebody else gave you. Its command
line asks for your master password each time, and nothing here stores that or the session.

Install it with `scoop install main/bitwarden-cli` on Windows, or from Bitwarden's own downloads.
**Never from npm**: that package carried malware for a while in April 2026.
