#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/../frontend"
npm run build
exec ./node_modules/.bin/playwright test "$@"
