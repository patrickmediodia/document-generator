#!/bin/sh
# Builds the app's container and checks it as people run it.
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
exec uv run --project backend --locked python tests/container/check_container.py "$@"
