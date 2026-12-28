#!/bin/sh
# Builds the page and runs the browser tests.
set -eu

unset CDPATH
cd "$(dirname "$0")/../frontend"
npm run build
# Only CI has every browser. Its WebKit needs Ubuntu's libraries.
if [ -z "${CI:-}" ] && [ "$#" -eq 0 ]; then
  set -- --project=chromium --project=development
fi
cd ../tests/e2e
exec ./node_modules/.bin/playwright test "$@"
