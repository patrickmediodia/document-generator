#!/bin/sh
# Downloads browsers for Playwright, once the browser tests' packages are there.
# Usage: install-browsers.sh [--system-packages] BROWSER...
# --system-packages also installs, as root, what the browsers need on Ubuntu.
# Each download is stopped when it hangs, and tried again.
set -eu

unset CDPATH
cd "$(dirname "$0")/../../tests/e2e"

# Runs the package step with a retry option only on hosted Ubuntu.
install_packages() {
  set -- 'the system packages' ./node_modules/.bin/playwright install-deps "$@"
  if [ "${GITHUB_ACTIONS:-}" = true ] && [ -r /etc/os-release ] \
    && grep -Fqx 'ID=ubuntu' /etc/os-release \
    && grep -Fqx 'VERSION_ID="24.04"' /etc/os-release; then
    set -- --retry-ubuntu "$@"
  fi
  # All of it runs as root, so that stopping ends the package manager too.
  sudo env "PATH=${PATH}" ../../scripts/ci/download.sh "$@"
}

if [ "${1:-}" = --system-packages ]; then
  shift
  install_packages "$@"
fi
exec ../../scripts/ci/download.sh 'the browsers' \
  npx playwright install --only-shell "$@"
