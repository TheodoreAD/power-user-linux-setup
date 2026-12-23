---
status: in-progress
updated: 2026-12-23
---

# Containers and Kubernetes from Windows, without Docker Desktop

## Context

The user, 2026-12-23: _"kind running from windows, only docker on wsl. this is trying to get windows
usable as a dev env without docker desktop."_ And: _"don't get stuck on what we did before, use
critical thinking and experiment ... always think of how we can have the best UX. this is the age
where people expect tools to work seamlessly."_

**It works.** On 2026-12-23 hekate's whole stack was created, built, deployed and tested end to end
from Windows, with only the Docker engine in WSL: `inv tilt.ci` ended with every workload healthy.
Nothing on Windows was configured for it. How to use it is in `docs/docker.md`, "From Windows, with
the engine in WSL"; the code is `tasks/docker_pipe.py` and `docker.connect-windows` in
`tasks/docker.py`.

## How Windows reaches the engine

[DECISION: **A relay on Docker's own named pipe**, written here in standard-library Python. It
serves `\\.\pipe\docker_engine`, where every Docker tool looks by default, and carries each
connection through `wsl.exe -e docker system dial-stdio`. No port, no certificates, no
`DOCKER_HOST`, no change to the engine, no admin.]

What it beat:

- **`tcp://127.0.0.1:2375`**, the usual advice and `win-configs`' old plan: any program on the PC
  gets root in WSL. With certificates it is safe and needs a certificate authority and three
  variables.
- **`ssh://`**: an SSH server in WSL, and `ctlptl` then wants `socat`.
- **An alias for `wsl docker`**: `kind` and `tilt` start `docker.exe` themselves.
- **`wslc`, Microsoft's own**: kind can't use it, and its maintainers closed the request.

Each of the other ways would also have needed something for folder mounts, since the engine refuses
`C:\code` with `invalid mode`. The relay sees the request and translates it.

## The serious problems, found by trying

1. **Windows folders can't be mounted.** Solved in the relay, for `-v`, `--mount`, compose and
   volumes.
2. **`ctlptl` can't create a cluster.** On Windows it takes every local engine for Docker Desktop,
   `tcp://127.0.0.1` included, and stops when Docker Desktop's settings can't be read
   (`pkg/docker/docker.go` and `Restart` in `pkg/cluster/machine.go`, v0.9.6). Hekate now uses
   `kind` alone, on every OS.
3. **Tilt's `helm_resource` extension** runs `py -3`, which only python.org's installer brings.
   Hekate renders its one chart with `helm template`.
4. **Quotes.** Invoke uses `cmd.exe` on Windows, where a single quote is an ordinary character.
5. **WSL stops when nobody uses it.** The relay's waiting connection keeps it awake while containers
   run.

[UNVERIFIED: whether these are the problems the user remembers. The old notes don't name any.]

## Measured, 2026-12-23

On the development PC, with WSL's defaults:

- `docker ps` takes 0.1 to 0.15 s, 20 at once all succeed, and an unknown distro is reported in 0.2
  s.
- The cluster is ready 34 s after it is asked for. From stopped, `inv tilt.ci` finishes in about two
  minutes, tests included. Before two fixes in hekate it failed there: components crashed instead of
  waiting for each other, and Tilt took the pods from before the stop for failures.
- The stack comes up in 85 s with nothing built yet, and `tilt.ci` takes 47 s on a running cluster.
- **2 GB is enough for the cluster.** Hekate's stack passes with the node limited to 2 GB and uses
  about 1.5 GB of it, nothing killed for memory. Docker itself, the registry and image builds come
  on top, so 4 GB for WSL is a careful guess; `.wslconfig` was not changed to prove it.

## Still to test

In the Windows VM of `plans/2026-12-23-spowse-on-windows-and-test-vms.md`, as the user without
admin:

1. `inv docker.connect-windows` itself. Its sign-in entry in the registry was never written on the
   development PC, only the relay was run by hand. Does endpoint security accept a `Run` entry?
2. A real WSL stop and a restart of Windows, then `docker ps` and a cluster.
3. `docker login` with `wincred` as the credential store.
4. `networkingMode=mirrored`, a VPN, and a company proxy.
5. File watching and speed on files under `C:`.
6. Testcontainers, and an IDE's Docker panel.

[DEFERRED: report `ctlptl`'s and `helm_resource`'s Windows problems to their projects. That
publishes under the user's name, so it is theirs to decide.]

[DEFERRED: tell podman-style WSL setups apart. Only an engine reached by `docker` in the distro is
supported.]

## What this may never become

[DECISION: **Spowse is never a dependency of another project.** The user, 2026-12-23: _"we can't ask
people to use spowse, which is very heavy, to use our other projects. spowse should never become a
dependency for other projects to work, only something that helps."_]

So the relay is one way to have a working `docker` on Windows, beside Docker Desktop, and no project
of ours may ask for it. Whether it becomes a small package of its own, and what to do about `ctlptl`
and Tilt's `helm_resource`, is in repo-tasks' plan `2026-12-23-kind-and-tilt-on-every-os.md`. A `py`
command from spowse would only hide the `helm_resource` problem on machines that have spowse, so it
is not the fix.

## Recommended direction

Run the list above once the VM exists. Then take `win-configs`' "WSL and Docker" section out, since
`docs/docker.md` replaces it, and retire this plan.
