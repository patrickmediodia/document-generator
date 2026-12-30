#!/bin/sh
# Runs a download in CI, stopping one that hangs and trying it again.
# Usage: download.sh [--retry-ubuntu] WHAT COMMAND...
set -eu

# For each attempt.
seconds="${DOWNLOAD_SECONDS:-180}"
retry_ubuntu=false
if [ "$1" = --retry-ubuntu ]; then
  retry_ubuntu=true
  shift
fi
what="$1"
shift

# Runs the command, and ends it and all it started when the time is up.
attempt() {
  if [ "$(id -u)" -ne 0 ]; then
    timeout --kill-after=10s "${seconds}" "$@"
    return
  fi
  # A package manager can start programs that a signal to the command does not
  # reach. Ending a unit of its own ends them all, which also frees its locks.
  set -- systemd-run --wait --pipe --quiet --collect \
    --property=RuntimeMaxSec="${seconds}" --property=TimeoutStopSec=10 \
    --setenv=PATH="${PATH}" --setenv=DEBIAN_FRONTEND=noninteractive \
    --working-directory="${PWD}" "$@"
  if [ "$retry_ubuntu" = true ] && [ "$number" -gt 1 ]; then
    /usr/bin/python3 -I "$(dirname "$0")/retry_ubuntu.py" "$@"
  else
    "$@"
  fi
}

for number in 1 2 3; do
  if attempt "$@"; then
    exit 0
  fi
  echo "::warning::Attempt ${number} to download ${what} failed or hung."
  if [ "$(id -u)" -eq 0 ]; then
    # Finishes packages that a stopped installer left half set up.
    retry_ubuntu=false attempt dpkg --configure -a || true
  fi
done
echo "::error::Could not download ${what}: all 3 attempts failed or hung."
exit 1
