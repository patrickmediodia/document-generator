#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/../frontend"
exec ./node_modules/.bin/playwright test "$@"
