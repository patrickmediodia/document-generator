#!/bin/sh
# Downloads browsers for Playwright, once the browser tests' packages are there.
# Usage: install-browsers.sh [--system-packages] BROWSER...
# --system-packages also installs, as root, what the browsers need on Ubuntu.
# Each download is stopped when it hangs, and tried again.
set -eu

unset CDPATH
cd "$(dirname "$0")/../../tests/e2e"
if [ "${1:-}" = --system-packages ]; then
  shift
  # All of it runs as root, so that stopping ends the package manager too.
  sudo env "PATH=${PATH}" ../../scripts/ci/download.sh 'the system packages' \
    ./node_modules/.bin/playwright install-deps "$@"
fi
exec ../../scripts/ci/download.sh 'the browsers' \
  npx playwright install --only-shell "$@"
