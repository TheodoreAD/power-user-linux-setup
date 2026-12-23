#!/bin/sh
# In WSL: the GitHub CLI of this distro, signed in as the one on Windows. gh can only use a Linux
# credential store there, which is locked, and then writes its token to a plain file. The token goes to
# this one process and nowhere else. A GH_TOKEN of your own wins.
if [ -z "${GH_TOKEN}${GITHUB_TOKEN}" ]; then
  GH_TOKEN="$(gh.exe auth token 2> /dev/null | tr -d '\r\n')"
  if [ -n "${GH_TOKEN}" ]; then export GH_TOKEN; else unset GH_TOKEN; fi
fi
exec /usr/bin/gh "$@"
