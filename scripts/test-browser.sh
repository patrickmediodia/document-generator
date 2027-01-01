#!/bin/sh
# Builds the page and runs the browser tests.
set -eu

unset CDPATH
cd "$(dirname "$0")/../frontend"
npm run build
if ! git diff --exit-code HEAD -- src/routeTree.gen.ts; then
  echo "Run npm run build in frontend/ and commit src/routeTree.gen.ts." >&2
  exit 1
fi
# Only CI has every browser. Its WebKit needs Ubuntu's libraries.
if [ -z "${CI:-}" ] && [ "$#" -eq 0 ]; then
  set -- --project=chromium --project=development
fi
cd ../tests/e2e
exec ../../scripts/ci/playwright.sh test "$@"
