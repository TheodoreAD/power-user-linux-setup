# AI tools

What PULSE does for coding agents. The short version: it installs one agent, and it writes the
instructions and skills **every** agent reads, in the cross-tool locations they all look at — so
whichever agent you choose, it starts on this machine already knowing how this machine works.

You choose the tools. This repo's job is to make the machine good for whichever ones you choose.

## Which agents get installed

Claude Code, on Linux and native Windows. The others are off until you ask for one:

```shell
inv tools.list-optional        # everything that is off by default, agents and other tools
inv tools.enable codex         # on for this machine from now on, and installed
```

- **`codex`** — OpenAI's Codex CLI.
- **`copilot-cli`** — GitHub Copilot CLI.
- **`grok-build`** — Grok Build, which Cursor became on 2026-11-30. It answers to `grok` and `agent`
  and replaces the Cursor CLI, which its makers call legacy now.
- **`antigravity-cli`** — Google's Antigravity CLI, `agy`.
- **`opencode`** — opencode.

Gemini CLI is missing because it only comes from npm. On native Windows `inv setup` installs the
skills but writes no Claude Code settings; `inv ai.install-skills` does both.

## What PULSE installs

| Tool               | How                                                                                            |
| ------------------ | ---------------------------------------------------------------------------------------------- |
| Claude Code        | `[packages.claude-code]` — the native self-updating installer                                  |
| Claude desktop app | `[packages.claude-desktop]` — a community Debian repackage, on machines with a desktop (`gui`) |

That is the whole list, and it is deliberately short: an agent is a personal choice, and installing
one is a single command in every case. See [Package catalog](packages.md) for everything else this
repo installs, and `contributing/ai-tooling.md` in the repo for install notes on the other agents,
editor extensions and local model runners — Ollama, Aider, Goose, Gemini CLI, Continue.dev, Cline,
Copilot, Cursor, Windsurf and Tabby.

## The part that is not Claude-specific

Two conventions do the work, and neither belongs to any one vendor:

- **`AGENTS.md`** — the cross-tool instructions file. PULSE assembles `~/.agents/AGENTS.md` from the
  fragments in `config/agents-md/` and deploys it once.
- **`.agents/skills/`** — the cross-tool location for Agent Skills. PULSE installs every skill it
  declares into `~/.agents/skills/`, once.

Both halves live under `~/.agents/`, which is nobody's vendor directory. Every other path below is a
shim for an agent that does not read the cross-tool one, and a shim is written only for an agent
that is installed — the absence of `~/.codex/` is how PULSE knows Codex is not, so nothing is
created for it.

| Agent                         | Reads the instructions from                          | Finds the skills in               |
| ----------------------------- | ---------------------------------------------------- | --------------------------------- |
| Claude Code                   | `~/.claude/CLAUDE.md`, a copy                        | `~/.claude/skills/<name>`, a copy |
| Codex                         | `~/.codex/AGENTS.md`, a copy                         | `~/.agents/skills`, natively      |
| GitHub Copilot                | `~/.copilot/copilot-instructions.md`, a copy         | `~/.agents/skills`, natively      |
| Gemini CLI                    | `~/.gemini/GEMINI.md`, a copy                        | `~/.agents/skills`, natively      |
| Antigravity CLI               | `~/.gemini/GEMINI.md`, and a plugin for the rest     | not checked                       |
| Goose, Warp, Cline, Kimi Code | `~/.agents/AGENTS.md`, natively                      | `~/.agents/skills`, natively      |
| opencode, Zed, Crush, Amp     | a vendor path PULSE does not write yet, see the plan | `~/.agents/skills`, natively      |

**The instruction shims are copies, not symlinks.** Claude Code skips a symlinked
`~/.claude/CLAUDE.md` in some sessions, opencode reads that same file as its fallback, and Windows
cannot make a file link without privileges — a copy behaves the same everywhere. `inv verify.all`
checks each copy's content against the real file, and `inv deploy.all --name agents-md` rewrites
them; install an agent later and the same command adds its copy.

**Antigravity keeps only the first 24,000 bytes** of `~/.gemini/GEMINI.md`. The same command writes
the rest into the rule files of a plugin, `~/.gemini/config/plugins/global-rules`, where Antigravity
is installed.

**The skills are installed once per folder.** [APM](https://github.com/microsoft/apm), at the one
version `[packages.apm]` pins, writes each skill to `~/.agents/skills/`, which every agent in the
table except Claude Code reads, and a copy to `~/.claude/skills/<name>`, and touches no other
agent's directory. `~/.claude/skills` stays a real directory because Claude Code keeps skills synced
from a claude.ai account there. PULSE writes APM's list, `~/.apm/apm.yml`, from `setup.toml`: change
that, not the list.

### In a repo

- **`AGENTS.md` at the root, and no `CLAUDE.md`.** Claude Code reads `AGENTS.md` itself since
  2.1.277, but only while no `CLAUDE.md` exists in the directory or above it. Codex, Copilot,
  opencode, Cursor, Zed and the rest read it natively; Gemini CLI does once `context.fileName` lists
  it.
- **Skills authored in `skills/<name>/`, installed per clone.** repo-tasks' `inv dev-env.setup` runs
  `agents.install-skills`, which has the `skills` CLI copy each one into `.agents/skills/` — the
  directory every agent surveyed reads except Claude Code — and link it from `.claude/skills/` for
  Claude Code, as a junction on Windows. `.agents/skills/`, `.claude/skills/` and `skills-lock.json`
  are gitignored: no symlink is committed, and trying another skill in the project with
  `npx skills add` changes nothing git tracks.

The survey behind both tables — fourteen agents, each checked against its source or its vendor's
docs — is `plans/2026-11-25-agents-md-and-agents-skills-as-the-only-source.md`, with the per-vendor
install notes in `contributing/ai-tooling.md`.

### Keeping skills current

`inv ai.install-skills` installs what `setup.toml` lists and removes what it no longer lists,
without moving a skill to a newer version; `inv ai.update-skills` does that, from each skill's
source. `inv upgrade --apply` runs it, and `inv self.update` offers that. None of it is part of
`inv setup`, which reproduces the machine rather than taking whatever upstream released today.

**A skill file edited by hand is named, and kept.** An update that would replace it changes nothing
at all. Move the change into the skill's own repo, or run `inv ai.install-skills --replace-edited`,
which moves your version into `~/.local/state/power-user-linux-setup/skills-backup/` and installs
the published one.

**What checks a skill, somebody else's too:** APM scans for hidden Unicode characters and refuses
the whole install on a critical one, and records the commit and a hash of every file. It looks up no
reputation rating, unlike the `skills` CLI, so read a skill before adding its source: an installed
skill runs with the agent's full permissions.

**Moving from the `skills` CLI happens by itself**, on the first `inv ai.install-skills`. The CLI's
copies of the listed sources are moved into the same backup folder, and moved back if APM doesn't
install them. Skills from other sources stay with the CLI.

**Going back:** set `enabled = false` on `[packages.apm]`, in `setup.toml` or for one machine in
`~/.config/power-user-linux-setup/overrides.toml`, then `inv ai.install-skills`. APM's skills are
removed and the `skills` CLI installs them again.

!!! note

    Reading the file is not the same as PULSE installing or configuring the agent. Only Claude Code
    gets all three today — installed, instructed, and skills found. The others get the instructions
    and the skills if they are present, which is the cheap and useful part.

## See also

- [Claude Code](claude-code.md) — the statusline, the instructions file, skills, and the permission
  settings
- [CLI allowlist](cli-allowlist.md) — generating agent permission rules from the real `--help`
  output of every CLI installed here, so read-only commands stop prompting
- [Package catalog](packages.md) — everything else this repo installs
