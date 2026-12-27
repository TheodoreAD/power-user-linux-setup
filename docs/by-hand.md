# By hand

Everything on a new machine that only you can do: type a password, approve in a browser, click, log
out or reboot. Follow your column from the top: [plain Linux](#plain-linux) or [WSL](#wsl), then
[only if you use it](#only-if-you-use-it).

Each step says how you see that it worked, what stops working without it, and whether an agent can
start it for you. An agent can only do that once it is signed in, which is why the sign-in to Claude
Code comes early. Until then you type the commands.

`inv setup` ends by printing the next step that is still missing for the shell, your identity, Git,
SSH and GitHub, and prints the one after it when you run it again. It doesn't check the rest of this
page.

Run the `inv` commands inside the checkout: `cd ~/.local/share/power-user-linux-setup`, unless you
chose another place. `spowse` runs the same machine tasks from any folder.

## Plain Linux

For an Ubuntu 24.04 desktop.

### 1. Only if the screen stays black at boot: `nomodeset`

- **When**: installing or first starting Ubuntu, on some NVIDIA hardware.
- **Do**: at the boot menu (GRUB) press `e`, add `nomodeset` at the end of the line that starts with
  `linux`, press `F10`. To keep it, see [troubleshooting.md](troubleshooting.md).
- **Worked**: the desktop appears.
- **Without it**: no picture.
- **Agent**: no.

### 2. Run the installer and answer it

- **When**: first, in a terminal.
- **Do**:
  ```shell
  curl -fsSL https://raw.githubusercontent.com/TheodoreAD/power-user-linux-setup/stable/install.sh \
    -o /tmp/pulse-install.sh && bash /tmp/pulse-install.sh
  ```
- **If it says `curl: command not found`**: `sudo apt install curl`, then the same again.
- **It asks**: your password for `sudo` (nothing shows as you type); "Install repo-tasks?" and "Run
  it now?" (Enter says yes to both); before each set of agent skills, whether to install it (Enter
  says yes). On a later run, "skip this phase?".
- **Worked**: the run ends with a box of next steps.
- **Without it**: nothing is installed.
- **Agent**: no, there is none yet.

### 3. Log out and in

- **When**: after `inv setup` finishes.
- **Do**: log out of the desktop and in again. A new terminal window is not enough for all of it.
- **Worked**: `echo $SHELL` ends in `zsh`, and `docker run hello-world` works without `sudo`.
- **Without it**: your shell settings, the `docker` group and the language setting don't apply.
- **Agent**: no.

If the new terminal asks whether to update Oh My Zsh, either answer is fine.

### 4. Sign in to Claude Code

- **Do**: `claude auth login`, then approve in the browser. If no page opens, open the address the
  terminal prints, and paste the code back if the page shows one.
- **Worked**: `claude auth status` shows you signed in.
- **Without it**: no agent, so you type every later command yourself.
- **Agent**: no. Every later step can be asked for in a prompt.

Codex and Copilot CLI are installed only if you enable them, and each has its own sign-in.

### 5. Say who you are

- **Do**: `inv identity.init` and answer: name, email, projects folder, GitHub or GitLab, and the
  email put on commits. Then `inv git.configure git.apply-settings`.
- **Worked**: `git config --global user.name` prints your name.
- **Without it**: no Git identity and no SSH keys.
- **Agent**: yes. The questions need a terminal, so give the agent the answers and it writes
  `~/.config/power-user-linux-setup/identity.toml` itself, from `config/identity.toml.example`.

### 6. Make SSH keys and choose their passphrases

- **Do**: `inv ssh.create-keys ssh.configure ssh.add`.
- **It asks**: a new passphrase for each key, twice, then once more to load it. A window asks, even
  when you run it in a terminal.
- **Worked**: `inv ssh.check` ends with "this shell's agent holds keys".
- **Without it**: `git push` and `ssh` fail with `Permission denied (publickey)`.
- **Agent**: yes. You only type in the windows.

### 7. Sign in to GitHub and give it the key

- **Do**:
  ```shell
  gh auth login --web --git-protocol ssh --scopes admin:public_key
  ```
  Type the code from the terminal into the browser page and approve. If it offers to upload your SSH
  key, say yes. If it didn't offer:
  ```shell
  gh ssh-key add ~/.ssh/<your key>.pub --title "$(uname -n)"
  ```
  `ls ~/.ssh/*.pub` shows the name.
- **Worked**: `ssh -T git@github.com` greets you by name, and `gh auth status` shows your account.
- **Without it**: no push to GitHub, and no `gh`.
- **Agent**: it can start the command and pass you the code; you type it and approve. Not yet tried
  from an agent.

For GitLab: `inv tools.enable glab`, then `glab auth login --hostname gitlab.com`
([gitlab.md](gitlab.md)).

### 8. Turn on the GNOME extensions

- **Do**: in a terminal of the desktop, `inv gnome.install-extensions`, click **Install** on any
  window GNOME opens, then log out and in.
- **Worked**: `inv gnome.status` lists them as active.
- **Without it**: stock Ubuntu desktop.
- **Agent**: no. This repo doesn't let agents change a running desktop.

`inv screenshot.enable`, for the screenshot keys ([shortcuts.md](shortcuts.md)), is the same case.

### 9. Get a JetBrains IDE

- **Do**: `jetbrains-toolbox`, sign in to your JetBrains account, install the IDE, start it once and
  close it. For PyCharm then `inv ide.configure-pycharm`.
- **Worked**: PyCharm shows the CaskaydiaCove font.
- **Without it**: no IDE, or the default font.
- **Agent**: it can open Toolbox and run the last command; you sign in and click.

Other apps with their own sign-in, whenever you first open them: Chrome, VS Code, Claude's desktop
app.

## WSL

Ubuntu 24.04 inside Windows. Steps 1 and 2 are on the Windows side.

### 1. Turn WSL on, once per PC

- **Do**: in PowerShell **as administrator**, `wsl --install --no-distribution`, approve Windows'
  prompt, reboot.
- **Worked**: `wsl --version` prints a version.
- **Without it**: no distro.
- **Agent**: no, it needs the admin window.

### 2. Set up Windows' side

- **Do**: install this repo on Windows with the commands at the top of
  [`install.py`](https://github.com/TheodoreAD/power-user-linux-setup/blob/master/install.py), open
  a new terminal, run `gh auth login --web --git-protocol ssh --scopes admin:public_key`, then
  create the distro from the checkout on Windows, `~\.local\share\power-user-linux-setup`:
  ```powershell
  uv run invoke wsl-distro.install
  ```
  It asks nothing: the user is `dev`, and its `sudo` needs no password.
- **Worked**: `uv run invoke wsl-distro.check` passes.
- **Without it**: you can install a distro by hand instead, but then the distro keeps its own
  secrets (see [the keyring window](#the-keyring-window)) and asks for its `sudo` password.
- **Agent**: yes, one on Windows, except for your approval in the browser.

What else Windows itself needs by hand is in
[win-configs' list](https://github.com/TheodoreAD/win-configs/blob/main/docs/by-hand.md).

On a company network, set `.wslconfig` first
([wsl.md](wsl.md#corporate-networks-most-of-the-answer-is-on-the-windows-side)).

### 3. Run the installer inside the distro

- **Do**: open the distro (`wsl` in a terminal) and run the two-line installer from step 2 of
  [plain Linux](#2-run-the-installer-and-answer-it).
- **It asks**: "Install repo-tasks?", "Run it now?", "Override WSL's own DNS?" (Enter says **no**,
  which is right unless you know you need it), "Proceed?", and each agent skill.
- **Worked**: it ends with a box of next steps.
- **Without it**: nothing is installed.
- **Agent**: no. The questions need a terminal.

### 4. Restart WSL if it says so

- **When**: the run printed that `/etc/wsl.conf` just changed.
- **Do**: in Windows, `wsl.exe --shutdown`, open the distro again, `inv wsl.install`. This stops
  every distro and everything running in them.
- **Worked**: `inv wsl.check` shows no problem with systemd.
- **Without it**: services and the language setting don't work.
- **Agent**: only one on Windows, after you have saved your work.

Then open a new terminal, so that you are in `zsh`.

### 5. Choose the terminal font on Windows

- **Do**: in your Windows terminal's settings, choose the font **CaskaydiaCove NFM**. The Windows
  install of step 2 put it there. Without that step: `scoop bucket add nerd-fonts`, then
  `scoop install nerd-fonts/CascadiaCode-NF-Mono`, in Windows.
- **Worked**: the prompt shows icons, not boxes.
- **Without it**: boxes in place of icons.
- **Agent**: it can install the font and edit the terminal's settings file.

### 6. Sign in to Claude Code

- **Do**: `claude auth login` in a terminal opened after the installer finished, then approve in the
  page that opens in your Windows browser ([wsl.md](wsl.md#web-pages-and-sign-ins-open-in-windows)).
  In a distro set up before that, run `inv wsl.use-windows-browser` once.
- **If no page opens**, or the page after you approve cannot reach `localhost`: copy the address the
  terminal prints into any Windows browser, and paste the code that page shows into the terminal.
- **Worked**: `claude auth status` shows you signed in.
- **Without it**: no agent in this distro.
- **Agent**: an agent already signed in on Windows can start it for you; you approve. Not yet tried.

The sign-in is kept in `~/.claude/.credentials.json`, not in the keyring.

### 7. Say who you are, and make SSH keys

As steps 5 and 6 of [plain Linux](#5-say-who-you-are). The difference: where Windows' side is set
up, keys get random passphrases that Windows keeps, so **nothing asks**.

### 8. Give GitHub the distro's key

Where Windows' side is set up, `gh` here uses the Windows sign-in, so there is nothing to sign in
to:

```shell
gh ssh-key add ~/.ssh/<your key>.pub --title "WSL"
```

If it says a permission is missing, run `gh auth refresh -h github.com -s admin:public_key` **in
Windows** and approve in the browser. Without Windows' side, follow step 7 of
[plain Linux](#7-sign-in-to-github-and-give-it-the-key).

- **Worked**: `ssh -T git@github.com` greets you by name.
- **Without it**: no push from the distro.
- **Agent**: yes; you approve in the browser if asked.

For editing, use VS Code on Windows with its WSL extension
([wsl.md](wsl.md#ides-edit-from-windows-instead)).

## The keyring window

It is a window that asks for a password for a _keyring_.

**When you may cancel it**: when you did not just ask something to save a secret, for example when a
browser inside WSL raised it, and Claude Code never needs it; type a password only when you yourself
are storing a secret with a tool such as `glab`, Codex or `inv proxy.install`.

**Whether it comes back**: a cancelled one can return the next time something wants the keyring, and
a keyring you did create is locked again after every start of WSL, except for the tools moved to
Windows' store (`inv secrets.use-windows-store`, part of setup), which asks nothing.

Which tools moved and which did not: [secrets.md](secrets.md#in-wsl-the-windows-store). On a plain
Linux desktop, logging in unlocks the keyring.

## Only if you use it

Each is for either column. Where it says `sudo`, a desktop asks for your password in a window or the
terminal.

| **Step**                             | **Do**                                                            | **By hand**                                        | **Worked**                |
| ------------------------------------ | ----------------------------------------------------------------- | -------------------------------------------------- | ------------------------- |
| **Reach your machines from outside** | `spowse tailscale.setup` ([remote-access.md](remote-access.md))   | browser sign-in, same account on every device      | `spowse tailscale.status` |
| **Phone, and syncing folders**       | [remote-access.md](remote-access.md#on-an-android-phone)          | app sign-in, scanning a code, Android settings     | the checks on that page   |
| **A server of your own**             | `inv ssh.forward`                                                 | the server's password, once                        | `ssh <alias>` asks none   |
| **Company proxy**                    | `inv proxy.install` ([corporate-proxy.md](corporate-proxy.md))    | your proxy login password                          | `inv proxy.check`         |
| **Company certificates**             | `inv certs.install` ([certs.md](certs.md))                        | `sudo` password                                    | `inv certs.check`         |
| **Container registry**               | `docker login`, `helm registry login`                             | registry password or token                         | `Login Succeeded`         |
| **Google Cloud**                     | `inv tools.enable gcloud`, `gcloud init` ([gcloud.md](gcloud.md)) | browser sign-in, pick a project                    | `gcloud auth list`        |
| **Other tokens**                     | `inv secrets.put <service> <name>` ([secrets.md](secrets.md))     | type the value; Bitwarden asks its master password | `inv secrets.check`       |
| **Webex, Citrix**                    | [webex.md](webex.md), [citrix.md](citrix.md)                      | sign-in in the app                                 | the app connects          |
| **A prompt you don't like**          | `p10k configure` ([zsh.md](zsh.md#the-prompt))                    | answer its questions                               | the new prompt            |

After an upgrade of the kernel or the NVIDIA driver, reboot; check first as
[troubleshooting.md](troubleshooting.md) says.
