#!/bin/bash
# Refreshes the research library at $RESEARCH_HOME, then checks it, through the research-library
# skill's own script, so there is one implementation of what a refresh means.
#
# Until 2026-11-30 this was its own loop: `git fetch --depth 1` and a hard reset for every clone. It
# read no provenance, so it cut a clone deepened on purpose back to depth 1, with no warning.
# `library.py update` refreshes each entry at the depth its SOURCE.md records. `library.py check`
# then reports what a refresh cannot see, such as a clone pinned to a tag that never moves. The check
# only reports: an unrelated thin provenance file must not fail a refresh that worked.
#
# Arguments go to `update`: entry names to refresh only those, or --dry-run.
set -u

: "${RESEARCH_HOME:=${HOME}/research}"
export RESEARCH_HOME
# The library's location is this repo's to deploy (the RESEARCH_HOME export), so creating it is
# too. library.py refuses a root that does not exist, so a typo in RESEARCH_HOME is not silently
# turned into a new, empty library.
mkdir -p "${RESEARCH_HOME}"/{repos,docs,pages}
library="${HOME}/.agents/skills/research-library/scripts/library.py"

if [ ! -f "$library" ]; then
  echo "research-update: ${library} not found." >&2
  echo "  It comes from the research-library skill, installed by inv ai.install-skills." >&2
  exit 1
fi

python3 "$library" update "$@"
status=$?
python3 "$library" check
exit "$status"
