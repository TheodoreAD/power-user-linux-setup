---
status: idea
updated: 2026-12-23
---

# Containers and Kubernetes from Windows, without Docker Desktop

## Context

The user, 2026-12-23: _"add to the list trying to use all the containerization tools with docker
forwarded on a socket (or whatever trick we were trying to do in winconfigs or this machine) from
wsl. this is important to know, there were serious problems with it."_ And: _"kind running from
windows, only docker on wsl. this is trying to get windows usable as a dev env without docker
desktop."_

So: `docker`, `docker compose`, `kind`, `kubectl`, `helm`, `ctlptl` and `tilt` all run as Windows
programs, and only the Docker engine runs in WSL. It is tried in the Windows VM of
`plans/2026-12-23-spowse-on-windows-and-test-vms.md`, never on the development PC first.

**Where it stands.** `win-configs`' README has a target and four steps for it, dated 2026-11-23: the
engine listening on `tcp://127.0.0.1:2375`, and `DOCKER_HOST` set on Windows. It was never finished.
The engine in WSL runs now, but only on its own Unix socket, `DOCKER_HOST` isn't set, and Windows'
`docker` looks for Docker Desktop's pipe, so nothing on Windows reaches it.

[UNVERIFIED: which serious problems the user met. Neither the notes, the Git history nor the
sessions on the Windows machine say. The list below is what others report and what our own notes
measured, so whatever the user remembers should be added to it.]

## Ways for Windows to reach the engine

| **Way**                         | **What it takes**                                                       | **Worth**                                                                     |
| ------------------------------- | ----------------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| **TCP with certificates, 2376** | A systemd override, a small certificate authority, three user variables | First choice. Described for this exact setup in November 2026                 |
| **TCP without, 2375**           | A systemd override and `DOCKER_HOST`                                    | Simplest, and **any program on the PC gets root in WSL**. For comparison only |
| **SSH, `ssh://`**               | An SSH server in WSL and a key                                          | Second choice. ctlptl then sees a remote engine and needs `socat`             |
| **A named pipe relay**          | A program that joins Windows' pipe to WSL's socket, kept running        | Closest to Docker Desktop. One more thing to run and explain to IT            |
| **`wsl docker …` as an alias**  | Nothing; the profile has it today                                       | Not enough: `kind` and `tilt` start `docker.exe` themselves                   |
| **`wslc`, Microsoft's own**     | WSL 2.9.3 or newer                                                      | Watch it. kind can't use it, and its maintainers closed the request           |

The engine must get its addresses from the systemd override or from `daemon.json`, never both, or it
doesn't start. `ctlptl` treats `tcp://127.0.0.1:<port>` as local, so the first two ways need no
`socat`.

## Known problems, each one a test

1. **WSL stops when nobody uses it.** Measured here in November 2026: about 20 seconds after the
   last `wsl.exe` session ends, even with services running. The engine and the cluster go with it.
   Holding a session open with `conhost --headless wsl -e sleep infinity` kept it alive, and costs
   its memory. Does a cluster survive a stop and a start?
2. **Folder mounts.** `docker run -v C:\code:/app` names a Windows path to an engine that runs in
   Linux. Try `C:\`, `/mnt/c/…` and a path inside WSL, and compose with relative paths. No guide
   covers it.
3. **File watching and speed** on files under `/mnt/c`. Tilt watches on the Windows side and copies
   files in, so it may avoid this.
4. **Ports** — a published port, `kubectl port-forward`, and kind's API server, which gets a random
   port. Again with `networkingMode=mirrored`, where others report breakage.
5. **Credentials** — `docker login` from Windows without `docker-credential-desktop`. `wincred` is
   the candidate.
6. **`buildx` and `compose`** have to be put into `~/.docker/cli-plugins` by hand.
7. **A VPN or a company proxy**, for the engine's downloads and for name lookups in the cluster.
8. **Testcontainers**, which some report needs its cleanup container switched off.
9. **What needs admin.** Nothing should, once WSL is there. To be proven as the standard user.

## The tests

In order, each on a fresh copy of the VM where WSL is already on.

1. **docker**: version, run, build, compose with a mount and a port, login, buildx.
2. **kind**, one node, no registry: create, `kubectl get nodes`, load an image, a deployment, a
   service, a port-forward, logs, exec, `helm install` of something small, delete.
3. **The same after WSL has stopped and started again.**
4. **ctlptl and tilt**, with hekate: `inv cluster.apply`, then `inv tilt.ci`. It is a real stack:
   NATS, Postgres, Apicurio, SeaweedFS, Grafana, its own two services, a registry on port 5005, live
   file copying and a test from end to end that runs on Windows.

**How small can it be?** Hekate's pods ask for about 1.3 GB together and may use up to 3.8 GB,
Kubernetes itself not counted. Give WSL 6, 4 and then 3 GB through `.wslconfig`, and note where it
stops becoming healthy and how long it takes. Without Grafana it asks for 128 MB less. kind's own
advice is 8 GB for a virtual machine.

Hekate's own doctor can't pass on Windows yet, because of how it quotes one command, and creating
the cluster depends on it. That is filed for hekate. Until it is fixed, the test calls
`ctlptl apply` and `tilt ci` directly.

## Open questions

- [NEEDS CLARIFICATION: What were the serious problems the user ran into, and with which way of
  connecting?]

## Recommended direction

1. After the Windows VM exists and WSL runs in it: test 1, with certificates over TCP.
2. Tests 2 and 3. If kind can't be made reliable, stop there and say so.
3. Test 4 with less and less memory.
4. What works becomes spowse tasks: the engine's side in `tasks/docker.py`, the Windows side beside
   the Scoop packages. The findings go to `docs/wsl.md` and `docs/docker.md`, and `win-configs`'
   section goes.
