#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Everything below this line is a download whose failure is opaque: on a corporate network the
# error arrives from whichever tool made the request — a bare `curl: (7)`, or a uv resolver error
# three screens down — naming neither the blocked host nor what to do about it. So ask first, on
# whatever python3 is already on PATH, and print the diagnosis before the failure rather than
# after it. Nothing is installed to make this possible: tasks/netdoctor.py is standard-library
# only for exactly this moment, and uv — which owns every other Python on the machine — does not
# exist yet three lines further down.
#
# Which python3 that is depends on the run. On a *first* bootstrap it is the distro's (3.12 on
# 24.04), which is what the module's version floor is set by. On every later run it is uv's,
# because `uv_python_set_default` puts ~/.local/bin/python3 ahead of /usr/bin/python3 (see
# setup.toml). Either satisfies the floor; only the first run constrains it.
#
# Advisory on purpose: a probe is not authoritative about a network that might allow the real
# request through a route it can't see, and refusing to bootstrap on its say-so would be worse
# than a confusing error. Skip it entirely with PULSE_SKIP_PREFLIGHT=1.
if [ "${PULSE_SKIP_PREFLIGHT:-}" = "1" ]; then
  :
elif command -v python3 &> /dev/null; then
  if ! python3 "${SCRIPT_DIR}/tasks/netdoctor.py" --quick --timeout 3; then
    echo ""
    echo "Continuing anyway — the report above is advisory. Ctrl-C now if you'd rather fix it first."
    sleep 5
  fi
else
  # Every real Ubuntu install has python3 (cloud-init depends on it, and the WSL rootfs is built
  # from the cloud image); a stripped container base image is the exception. Say so rather than
  # skipping silently — and don't apt-install one for this, which would put a second system-wide
  # Python on a machine where uv owns them.
  echo "Skipping the network preflight: no python3 on PATH (a minimal container image)."
  echo "Run 'inv net.check' after this finishes if downloads misbehave."
fi

if command -v apt-get &> /dev/null; then
  missing=()
  command -v curl &> /dev/null || missing+=(curl)
  command -v gpg &> /dev/null || missing+=(gnupg)
  command -v sudo &> /dev/null || missing+=(sudo)
  # git: `uv tool install 'repo-tasks @ git+https://…'` below shells out to it, and so does every
  # `git-clone` package later. A stock ubuntu:24.04 base has no git, so docker/Dockerfile's bake
  # died here with uv's "Git executable not found" — after a two-minute Python download.
  command -v git &> /dev/null || missing+=(git)
  dpkg -s ca-certificates &> /dev/null 2>&1 || missing+=(ca-certificates)

  if [ ${#missing[@]} -gt 0 ]; then
    echo "Installing OS prerequisites: ${missing[*]}..."
    if [ "$(id -u)" -eq 0 ]; then
      apt-get update && apt-get install -y "${missing[@]}"
    elif command -v sudo &> /dev/null; then
      sudo apt-get update && sudo apt-get install -y "${missing[@]}"
    else
      echo "Missing: ${missing[*]}, and no sudo available to install them." >&2
      echo "Install manually (as root, or with sudo already configured) and re-run." >&2
      exit 1
    fi
  fi
fi

SETUP_TOML="${SCRIPT_DIR}/setup.toml"

# Read Python versions from setup.toml.
UV_PYTHON_DEFAULT=$(grep '^\s*uv_python_default\s*=' "${SETUP_TOML}" | sed 's/.*"\(.*\)".*/\1/')
UV_PYTHON_EXTRA=$(grep '^\s*uv_python_extra\s*=' "${SETUP_TOML}" | grep -o '"[^"]*"' | tr -d '"')
UV_PYTHON_SET_DEFAULT=$(grep '^\s*uv_python_set_default\s*=' "${SETUP_TOML}" | grep -o 'true\|false')

# Whether to install the shared repo-tasks tool (brings inv/invoke with it) or bare invoke —
# unattended default from setup.toml's [settings], overridable per run with --repo-tasks/
# --invoke-only, or by answering the interactive prompt below when run from a terminal.
INSTALL_REPO_TASKS=$(grep '^\s*install_repo_tasks\s*=' "${SETUP_TOML}" | grep -o 'true\|false')
INSTALL_REPO_TASKS="${INSTALL_REPO_TASKS:-true}"

FORCE_INSTALL_REPO_TASKS=""
for arg in "$@"; do
  case "${arg}" in
    --invoke-only) FORCE_INSTALL_REPO_TASKS=false ;;
    --repo-tasks) FORCE_INSTALL_REPO_TASKS=true ;;
  esac
done

if ! command -v uv &> /dev/null; then
  echo "Installing uv..."
  # Downloaded, then run: piped into sh, a server's error page runs as the script.
  uv_installer="$(mktemp)"
  curl -fsSL --retry 3 --retry-all-errors https://astral.sh/uv/install.sh -o "${uv_installer}"
  sh "${uv_installer}"
  rm -f "${uv_installer}"
  export PATH="${HOME}/.local/bin:${PATH}"
else
  echo "uv already installed: $(uv --version)"
fi

echo "Installing Python ${UV_PYTHON_DEFAULT}..."
if [ "${UV_PYTHON_SET_DEFAULT:-true}" = "false" ]; then
  uv python install "${UV_PYTHON_DEFAULT}"
else
  uv python install "${UV_PYTHON_DEFAULT}" --default
fi

for version in ${UV_PYTHON_EXTRA}; do
  echo "Installing Python ${version}..."
  uv python install "${version}"
done

if [ -n "${FORCE_INSTALL_REPO_TASKS}" ]; then
  INSTALL_REPO_TASKS="${FORCE_INSTALL_REPO_TASKS}"
elif [ -t 0 ]; then
  default_prompt="Y/n"
  [ "${INSTALL_REPO_TASKS}" = "false" ] && default_prompt="y/N"
  echo ""
  echo "This machine can install the shared repo-tasks tool alongside invoke — one daily-driver"
  echo "task runner every repo in the personal repo family shares (not a per-repo pinned"
  echo "dependency). Skip this if you only want PULSE's own machine setup."
  read -r -p "Install repo-tasks? [${default_prompt}] " reply
  case "${reply}" in
    [yY]*) INSTALL_REPO_TASKS=true ;;
    [nN]*) INSTALL_REPO_TASKS=false ;;
    *) ;; # keep setup.toml's default
  esac
fi

if [ "${INSTALL_REPO_TASKS}" = "true" ]; then
  echo "Installing repo-tasks, which brings inv/invoke with it (Python ${UV_PYTHON_DEFAULT})..."
  # `@main` holds its releases. Without a ref this takes the default branch, which is where its work
  # goes on, so a published `stable` would install unreleased code.
  uv tool install --python "${UV_PYTHON_DEFAULT}" --force --with-executables-from invoke \
    'repo-tasks @ git+https://github.com/TheodoreAD/repo-tasks@main'
else
  echo "Installing invoke (Python ${UV_PYTHON_DEFAULT})..."
  uv tool install --python "${UV_PYTHON_DEFAULT}" --force invoke --with python-dotenv
fi

echo ""
echo "Bootstrap complete. Run 'inv --list' to see available tasks."
