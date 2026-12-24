#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/../frontend"
npm run build
# Only CI has every browser. Its WebKit needs Ubuntu's libraries.
if [ -z "${CI:-}" ] && [ "$#" -eq 0 ]; then
  set -- --project=chromium --project=development
fi
exec ./node_modules/.bin/playwright test "$@"
