---
status: idea
updated: 2026-12-26
description: "Git must never open a login window or wait for a password: a quick no, on Linux and in WSL, set by spowse."
---

# Git never asks for a login

## The user's words, 2026-12-26

> i keep getting git credential helper popups from time to time. don't we use ssh? why do we keep
> getting that? can we disable it so agents get a fast answer that no credentials come from that
> route? could we have this in spowse?

## What is known

- The popups are on the Windows machine and come from Git for Windows; that is mended in win-configs
  (its plan 2026-12-26-git-never-opens-a-login-window.md, which has the findings).
- **For spowse**: the same promise on Linux and in WSL. Git there may ask in the terminal, through
  an askpass program with a window (`SSH_ASKPASS`, `GIT_ASKPASS`, `core.askPass`), or through a
  helper; in WSL also through the Windows credential manager, if a `credential.helper` points to it.

## Found from the Windows side, 2026-12-26

Read or tried in WSL (Ubuntu-24.04), with `echo` as the askpass, so no window could open.

- git there is 2.43.0 and **ignores `credential.interactive=false`**: the askpass still ran. What
  silences Windows' git is not enough here.
- WSL sets `SSH_ASKPASS` to `~/.local/bin/askpass-zenity`, a window. git falls back to it when no
  helper answers.
- **An empty `core.askPass` stops that fallback** (tried with `GIT_TERMINAL_PROMPT=0`: git fails
  with `terminal prompts disabled`). `GIT_ASKPASS`, if set, still wins over `core.askPass`.
- No credential helper and no `core.askPass` are configured there.
- win-configs delivers its settings to every git through `GIT_CONFIG_COUNT`/`KEY_0`/`VALUE_0` as
  `include.path` to a small file (`git/no-login.gitconfig`: empty `credential.helper`,
  `interactive = false`), which also holds with an empty home folder. That file has no `askPass`
  line; Linux needs one.

## Steps

1. Look what this repo sets today for git and for askpass (`spowse_askpass` is a program of ours:
   what is it for, and does it stay for sudo only?).
2. One setting that holds for every git, also under an empty home folder: no helper,
   `GIT_TERMINAL_PROMPT=0`, no askpass for git. Take over what win-configs found to work.
3. A check in the setup's own status command: a private https address fails within two seconds; a
   public one works.

Model: Sonnet on medium, after the Windows side is done.
