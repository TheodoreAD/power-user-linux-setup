---
status: idea
updated: 2026-12-27
---

# Two settings files on the Windows machine differ from the repo's

`inv deploy.status`, 2026-12-27, after the release of 0.2.0: `~/.config/herdr-app/settings.json` and
`~/.config/wezterm/wezterm.lua` differ "from its source, either edited here, or the source moved
on". `gf-setup` left both as they are.

Next: compare each line by line, say which lines only the machine has and since when, and ask the
user one question for each file with a real difference: take the machine's into the repo, or the
repo's onto the machine. Overwrite nothing before that.

Also from the retired deploy-drift plan of 2026-11-29: compare the live `estro-issues.svg` with the
repo's copy.
