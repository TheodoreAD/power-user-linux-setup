---
status: idea
updated: 2026-12-25
---

# Game settings on Linux: a counterpart to the NVIDIA app

## Context

On Windows `inv nvidia.cap-frame-rate` limits every game through the driver. On Linux no such global
limit was found in the NVIDIA driver (595), and no single tool covers what the NVIDIA app does.
Nothing is installed yet: the machine that prompted this has no games on it.

Looked up on 2026-12-25, all three released within the year:

- **MangoHud** (MIT): frame limit and an overlay with frame rate and temperatures, for Vulkan and
  OpenGL games, native ones included. Ubuntu 24.04's own package is 0.6.9.1; the latest release is
  0.8.4. Flathub has it as a Vulkan layer for Flatpak apps.
- **GOverlay** (GPL-3.0): a window for MangoHud's settings. AppImage and Flatpak, so no apt.
- **LACT** (MIT): fan curves, undervolting, power and monitoring for NVIDIA, AMD and Intel. Needs a
  root service.

What works without installing anything, in `~/.config/environment.d/`, read at login:

- `DXVK_CONFIG="dxvk.maxFrameRate=30;dxgi.maxFrameRate=30;d3d9.maxFrameRate=30"` for Direct3D 8 to
  11 under Proton or Wine. The option's name differs by DXVK version.
- `VKD3D_FRAME_RATE=30` for Direct3D 12.

[PITFALL: `DXVK_FRAME_RATE`, which many guides name, is no longer in DXVK's source.]

[UNVERIFIED: that these limits hold in a running game. They were read from the projects' source and
docs only.]

## Open questions

[NEEDS CLARIFICATION: one command for both systems, such as `games.cap-frame-rate`, or a Linux one
beside `nvidia.cap-frame-rate`?]

[NEEDS CLARIFICATION: how does MangoHud get in without apt on the host, for games that don't run
from Flatpak?]

## Recommended direction

Start when there is a game to test with. Everything stays optional, off in `setup.toml` until asked
for.

1. A Linux command that writes the two settings above, and removes them for 0.
2. MangoHud and GOverlay as optional packages, then the limit in MangoHud, so native games are
   covered too.
3. LACT separately, with the work on power use, because it needs root.
4. Try each in a Proton game and a native one.
