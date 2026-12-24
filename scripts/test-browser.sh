#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/../frontend"
npm run build
uv run --project ../backend --locked python ../scripts/ci/check_page_size.py dist
# Only CI has every browser. Its WebKit needs Ubuntu's libraries.
if [ -z "${CI:-}" ] && [ "$#" -eq 0 ]; then
  set -- --project=chromium --project=development
fi
exec ./node_modules/.bin/playwright test "$@"
