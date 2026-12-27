---
status: in-progress
updated: 2026-12-28
---

# Could apm replace `npx skills`, and drive MCP servers, hooks and plugins too?

## Context

The user, 2026-12-20:

> if the skill isn't installed in the user home, the tab shouldn't appear. we could add a suggestion
> to install it via npx skills or apm. BTW we need a plan to see if we could replace npx skills with
> apm and what the effect of that is, at work npx skills is disallowed because of the marketplace
> aspects. not sure how apm works. i made apm work at work, but i only need something that handles
> the skill lifecycle, and not necessarily the marketplace part, i'm sure we can publish skills to
> marketplaces if we need to separately from the local machine skill
> installation/uninstallation/update etc.

The user, 2026-12-28:

> do a serious trial for making apm the driver. i like the idea of installing mcps and other things
> too. i'd like to know how it installs mcps, and if it has anything to do with uv for python

> also, gettings hooks in would be very nice, we have some hooks for claude, and plugins help with
> lsp servers

> i don't care how hard it is to change our setup

The trial never touches the real install. It stops after a design.

## Progress

- [x] Skills: install, update, local edits, selection, pins, frozen install, roll back. Windows and
      WSL Ubuntu 24.04.
- [ ] MCP servers, hooks, plugins, LSP, instructions: run on both, results being read.
- [ ] Migration design.

## Next step

Read the scenario results, rerun what hung on Windows, then write the findings and the design here.
