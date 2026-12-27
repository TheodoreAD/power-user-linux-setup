---
status: blocked on a run on a new machine
updated: 2026-12-28
source_repo: personal/ataraxia
source_session: 4f49e640-affb-4426-9b31-5cf4ffb616e1.jsonl
source_moment: 2026-12-26T18:11:00Z
source_plan: # the filing repo's plan that owns this decision, or blank if it reports a fact
---

# Everything the user has to do by hand, on one page

**The user, 2026-12-26, in their words**: "make sure to document all the manual stuff ineed to do".
Just before, on signing in to Claude Code in WSL: "did i have to do something special about keyring
on wsl?"

## What is there

- docs/index.md, "Manual steps": eight rows (GRUB, SSH key, `gh auth login`, GNOME, PyCharm, p10k,
  JetBrains, Scala). It says nothing of WSL, of Claude Code's sign-in, of the keyring or of signing
  in to anything else.
- docs/wsl.md, "The secret store, and unlocking it"; docs/secrets.md, "In WSL: the Windows store"
  and "How each tool gets its secret". Detailed, but one has to know to look there.
- `tasks/next_steps.py`, by its name and by another plan, prints what comes next after a setup (not
  read).

## What happened, 2026-12-26, Ubuntu-24.04 in WSL

1. `claude auth login` opened Chrome inside WSL, not the browser of Windows. The page was white,
   which the user cannot look at.
2. A keyring prompt came up. The user did not answer it, and it was not needed: Claude Code wrote
   its sign-in to `~/.claude/.credentials.json`, mode 0600, and `~/.local/share/keyrings` is empty.
   That the prompt was Chrome's is likely and not proven.
3. The login shell offered an oh-my-zsh update, which the user let run.
4. What worked: `claude auth login` started without a login shell, with `BROWSER` set to a small
   script that starts `google-chrome` with a throwaway `--user-data-dir`, `--password-store=basic`,
   `--force-dark-mode` and `--enable-features=WebContentsForceDark`.
5. `command -v spowse` found nothing in a plain shell of that distro. Whether it keeps its secrets
   in the Windows store was not looked at.

## Wanted

1. **One list of everything only a person can do**, in the order it comes up on a new machine, for
   plain Linux and for WSL: what, when, the exact command or click, how one sees that it worked, and
   what stops working without it. Go through the docs and tasks for every sign-in, password prompt,
   unlock, browser approval, reboot or logout, and check each against the code, not the prose. The
   section "Manual steps" is its place, unless a page of its own reads better; then the section
   points there.
2. **The keyring, answered in two sentences at that place**: when a prompt may be cancelled, when
   not, and whether it comes back after each start of WSL.
3. **Claude Code's sign-in in WSL**, with a way that opens a dark page or the browser of Windows.
   Look up whether a setting or an `inv` task can do it for good; propose it, and build it only if
   it is small.
4. **The Windows side**: look whether win-configs has such a list; if not, file a plan there, and
   link the two. Don't edit that repo from here.
5. `next_steps.py` names the same steps, from one source if that is cheap.

**The user works only through prompts**, so each step also says whether an agent can open it for
them, leaving only the click or the password.

Model: Sonnet on medium.

## Done, 2026-12-26

The page is `docs/by-hand.md`, and docs/index.md "Manual steps" points to it. `next_steps.py` points
to it too, and `tests/unit/test_next_steps.py` fails when a command it prints is not on the page.

### What asks, step by step

- **`nomodeset`**: docs/troubleshooting.md.
- **Installer questions**: `install.sh` ("Run it now?"), `bootstrap.sh` ("Install repo-tasks?"),
  `tasks/util.py` `ensure_sudo` (password), `tasks/ai.py` `_install_skill` (each skill),
  `tasks/phases.py` (skip).
- **Log out and in**: `tasks/zsh.py` `set_default_shell`, `tasks/docker.py` `configure` (group),
  `tasks/system.py` `set_locale`.
- **WSL DNS and "Proceed?", restart**: `tasks/wsl.py` `install` and `fix`.
- **`wsl --install`, `dev` user with passwordless sudo**: `tasks/wsl_distro.py`.
- **Identity wizard**: `tasks/identity.py` `init`.
- **SSH passphrases**: `tasks/ssh.py` `create_keys` and `add`; `setup.toml`
  `[packages.askpass-zenity]`; none with Windows' store (`tasks/secret.py` `use_windows_store`).
- **GitHub**: `tasks/next_steps.py`; `config/wsl/gh.sh`.
- **GNOME**: `tasks/gnome.py`; not part of `inv setup`.
- **JetBrains**: docs/ide.md; `tasks/ide.py`.
- **Tailscale**: `tasks/tailscale.py`. **Proxy password**: `tasks/proxy.py`. **Server password**:
  `tasks/ssh.py` `forward`. **Bitwarden**: `tasks/secret.py` `_from_bitwarden`.

### Seen in the distro Ubuntu-24.04, read only

- Its checkout is from before the Windows store (no `tasks/secret.py`), so it keeps its own secrets.
  `~/.local/share/keyrings` is empty and no `keyringrc.cfg` exists.
- Claude Code's sign-in is in `~/.claude/.credentials.json`, mode 0600.
- `spowse` is in `~/.local/bin`: zsh and bash find it, a bare `sh` does not.

## Left

The form of the `BROWSER` line in docs/by-hand.md, WSL step 6, is proven. The driving session tested
it in Ubuntu-24.04 with a stand-in browser and a config folder of its own: `claude auth login`
starts a `BROWSER` whose path holds spaces and brackets, and hands it the address as one argument.

[UNVERIFIED: that Edge itself then opens the page.]

[UNVERIFIED: no sign-in step has been tried as started by an agent, and no step of the page has been
followed on a new machine. The GNOME install dialog and the second-time behaviour of a cancelled
keyring window were not observed.]

### The permanent setting for WSL's browser, built 2026-12-26

**The user, 2026-12-26, in their words**: "yes, always open wsl sign-ins in my windows browser. is
that a problem?" Built as `inv wsl.use-windows-browser` (part of `inv wsl.install`); docs/wsl.md,
"Web pages and sign-ins open in Windows", says what it does and what does not follow it.

- **Not `wslview`** (wslu 3.2.3, Ubuntu's): it puts the address inside a double-quoted PowerShell
  `Start "…"`, so `$(…)` in an address runs as code, and it opens any file path.
- **The wrapper** passes the address to a fixed PowerShell command in an environment variable.
- **Tried in Ubuntu-24.04**: with a stand-in, zsh, bash, `xdg-open` and `webbrowser` deliver it
  whole; the real PowerShell receives spaces, quotes, `%`, `$(…)` and non-ASCII as text; Windows
  reaches a WSL listener on `localhost`; one real tab, "Example Domain", opened from a start with no
  shell and an empty environment.

[UNVERIFIED: a real sign-in through it. Claude Code there was signed in already and stayed so.]

[UNVERIFIED: that the address bar of that one real tab held `?a=1&b=2` too. Only the window title
was read.]

The distro's own checkout, at the old default `~/projects/power-user-linux-setup`, was
fast-forwarded to the published task with `spowse self.update`, and `spowse wsl.use-windows-browser`
reports `ok` there. `inv setup` was not run, so the rest of what that pull brought is not applied.

[DEFERRED: one source for `next_steps.py` and the page. It needs a table of steps in code, a render
task with its gate check, and a state check for each step, which only shell, identity, Git, SSH, gh
and Claude Code (`claude auth status`) have. About 200 lines. The test above covers drift of the
command names.]

[UNVERIFIED: docs/docker.md says a new terminal is enough for the `docker` group. On a desktop it
usually takes a new login; the page says log out and in.]

[UNVERIFIED: docs/wsl.md unlocks the keyring with the "login password", but the `dev` user that
`wsl-distro.install` makes has none. The keyring's password is whatever was chosen when it was
made.]

win-configs has no such list: filed there as `2026-12-26-windows-by-hand-list.md`.
