---
status: idea
updated: 2026-12-23
---

# Secrets on Windows and Linux: what needs one, and its whole life

## Context

The user, 2026-12-23: _"all the secrets should be in the os store, accessed as cleanly as possible
through whatever tool needs them, and contributed with keycloak or whatever other scripted ways we
can do. we need to understand what will require secrets, and the entire lifecycle of secrets on both
win and linux"_. "Keycloak" is read here as `keyring`, the command this repo already installs.

This plan owns the inventory and the lifecycle. The rule for our own tools exists
(`config/agents-md/research.md`, "Giving a tool an API key or another secret"), and so does the
Linux side of docker, helm and uv (`contributing/credential-storage.md`).

Four agents on the cheapest model read the tools' source for the inventory. Checked again here: `gh`
login, Git Credential Manager's missing default, and the helper look-up in docker and oras. The rest
is their reading, file and line known.

## The two stores

- **Windows Credential Manager** — unlocked by signing in, always there. **An entry holds at most
  1,280 characters** when written through `keyring` (measured; 1,281 fails with "The stub received
  bad data"), so a long token may not fit.
- **Secret Service on Linux** — GNOME's keyring, unlocked by a graphical sign-in. In WSL and on a
  server it exists but stays locked until somebody types its password. `docs/wsl.md` has the
  decision not to unlock it automatically.

What either gives: nothing readable on a stolen disk, in a backup or by another account. **What
neither gives: protection from a program running as the user**, which can ask the store without a
prompt. So how much a token may do, and how long it lives, still matters.

## What needs a secret

**Uses the OS store on both systems:**

- **`gh`** — in: `gh auth login --with-token` on stdin. Out: `gh auth logout`, which also revokes
  its own login, not a personal token. **When the store fails, that command writes the token to a
  plain file and says nothing.**
- **`glab`** — in: `glab auth login --stdin`. Out: `glab auth logout`, no revocation. Warns when it
  falls back; `GLAB_USE_KEYRING=true` makes it fail instead.
- **Copilot CLI** — signs in through the browser. Asks before using a plain file. Logging out
  doesn't revoke.
- **Px** (company proxy) — `keyring set Px <user>`.
- **`gog`** — the store by itself on Windows; on Linux without one it changes to an encrypted file.
- **`jira-cli`** — reads `jira-cli` / `<login>` from the store and never writes it, so `keyring set`
  is the way in.

**Can use it, once told to:**

- **docker, helm** — `credsStore`. On Windows that is `wincred`, whose program Docker publishes with
  a `checksums.txt`; Scoop has no package for it. In: `docker login --password-stdin`. No
  revocation, except for a browser login to Docker Hub.
- **Codex** — `cli_auth_credentials_store = "keyring"` in its `config.toml`; the default is a plain
  file. In: `codex login --with-api-key` on stdin.
- **Git over HTTPS** — Git Credential Manager. On Linux it has no default store and stops until
  `credential.credentialStore` is `secretservice`.
- **uv** — `keyring-provider = "subprocess"`, set already. `uv auth login` writes a plain file
  unless a preview feature is on, so it is not used.
- **Terraform** — only through a `credentials_helper` program, which somebody has to write.
- **kubectl** — an `exec` entry that names a command. Otherwise the token is in the kubeconfig.

**Cannot:**

- **Claude Code** — its login is a plain file on Windows and Linux (`~/.claude/.credentials.json`);
  only macOS uses the system's store. `apiKeyHelper` fetches an API key by command, but that is
  another way of paying, not the subscription. Logging out revokes the login.
- **npm** — `~/.npmrc`. It can hold `${NPM_TOKEN}` instead of the token, for a wrapper to fill in
  that one process.
- **gcloud, gmailctl, opencode, atuin** — their own files. `gcloud auth revoke` revokes.
- **Gemini CLI** — an API key goes to the store, the Google login to a plain file unless a setting
  says otherwise.

**SSH keys** are files by nature; the secret is the passphrase. See the next section.

## SSH: the passphrase in the store, and no agent

The user, 2026-12-23: _"the problem with the git one is, i think, it can't access windows' secrets
store. i recall having to pick the windows one for some reason in another setup."_ True of the
agent: it keeps keys in memory only, so it is empty after every restart.

**It isn't needed.** Tried in the Windows VM as a user without admin, after a real restart with no
agent running and nothing typed. The key's passphrase was random and existed only in Windows
Credential Manager; `SSH_ASKPASS`, with `SSH_ASKPASS_REQUIRE=force`, named a small program that
reads it from there:

- Windows' own `ssh` connected in 0.8 s, `git ls-remote` in 1.4 s, Git's `ssh` in 2.9 s the first
  time.
- The same program fills an agent, with `ssh-add`, where one is wanted: 0.4 s, then 0.2 s for each
  connection.
- `ssh-keygen` asks it for a new key's passphrase too, so no passphrase is ever on a command line.

What the program has to get right:

- **File the passphrase under the key's file name, not its path.** The programs spell the path
  differently.
- **Answer only a question about a known key's passphrase**, and fail otherwise. Host key and
  password questions come through the same door.
- **An unknown key must still reach a person**: hand over to the dialog or the terminal, which
  `config/askpass-zenity.sh` does on Linux today.

An old socket file stops Git's agent from starting after a restart, one more reason to do without.

[UNVERIFIED: the same on Linux. The mechanism is OpenSSH's own and `keyring` reads the Secret
Service, but it was not run there. On a GNOME desktop the keyring already unlocks SSH keys.]

## The life of a secret

1. **Made** — on the machine that uses it, one for each machine, with the least it needs and an end
   date where the service has one. A lost PC is then one thing to revoke.
2. **Put in** — through the tool's own login where it has one, else `keyring set <service> <name>`.
   Both read a pipe; a value never goes on a command line, into a file or into a transcript.
3. **Used** — read at the moment of the call.
4. **Checked** — is it there, does the store answer, and did a tool leave one in a plain file. Names
   only, never a value.
5. **Replaced** — the new one is put in and tried before the old one is revoked.
6. **Moved to a new PC** — not at all: made again there. Neither store is copied or backed up by us.
7. **Removed** — revoked at the service first, then deleted here. Most tools' logout only deletes.

## Open questions

- [DECISION: Bitwarden holds what can't be made again. User, 2026-12-23: _"i use bitwarden."_]
- [DECISION: A tool that can only keep its secret in a plain file is **in quarantine** until the
  user decides about it. User, 2026-12-23: _"it's ok for claude if there's no alternative, it could
  be even for others, but we keep them in quarantine until we decide"_. Claude Code is let through.]
- [NEEDS CLARIFICATION: Which quarantined tools are let through? See the next section.]
- [UNVERIFIED: WSL using the Windows store. A distro can start Windows programs, so
  `docker-credential-wincred.exe` or Git Credential Manager could serve both sides, without the
  Linux keyring that stays locked there.]

## Quarantine

Read here as: spowse doesn't install the tool on a new PC, doesn't sign in to it, and the check
names the file. Nothing is removed where it is in use already.

- **Let through** — Claude Code.
- **Waiting** — npm's token, gcloud, gmailctl, opencode, atuin, and Gemini CLI's Google login.
- **Only until its setting is written** — Codex and Terraform, which can use the store.

## Bitwarden

From its documentation and packages, 2026-12-23; nothing was run.

- **For** recovery codes, keys somebody else issued, and anything needed on a second PC. Everything
  else is made again on each PC.
- **From Scoop** (`main/bitwarden-cli`, the plain program with a hash), **never from npm**: that
  package carried malware for 93 minutes on 2026-04-22, and only that route was affected.
- **In**: `bw get password <item>` prints one value, for `keyring set` to read. The master password
  is typed by a person every time. It, the session key and the API key are never stored by us.
- **Its desktop app is also an SSH agent.** Keys then live in the vault and it can ask before each
  use, but the app has to be open and unlocked. On Windows it takes the place of Windows' own agent
  and needs Git to use Windows' `ssh`, which may be the setup the user remembers. Not chosen: the
  passphrase in the store works with nothing running.

## Recommended direction

1. ~~**The SSH helper**~~, done on Windows 2026-12-23: `spowse_askpass/`, `tasks/ssh.py`, and
   `docs/ssh.md`, "On native Windows". The helper itself passed on Linux too, with an unlocked GNOME
   keyring; there ssh still uses `askpass-zenity`, and switching it is the next decision, since the
   desktop unlocks SSH keys already. Host keys of GitHub and GitLab could be put in place too: a
   first connection stops to ask, and an agent's shell has nobody to answer.
2. **docker and helm on Windows**: install `docker-credential-wincred` with its checksum and set
   `credsStore`, as the Linux task does. Then try WSL with the same program.
3. **One list of the secrets** a machine uses, in the config directory and without values: service,
   name, which tool, how it gets in, where to revoke it. `inv secrets.check` walks it, tries the
   store, and looks for the plain files named above. `inv secrets.put`, which can take a value from
   Bitwarden, and `secrets.remove` follow.
4. **Settings that force the store**: Codex, `glab`, Git Credential Manager on Linux; after
   `gh auth login`, a check that no token landed in its file.
5. **Correct `contributing/credential-storage.md`**: helm now uses oras 2.7.1, which looks for the
   helper first and falls back to a plain file without a word. Only an explicit `credsStore` fails.
6. Close out: the inventory and the lifecycle become a page in `docs/`, this plan retires.
