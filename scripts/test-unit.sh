#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
npm --prefix frontend test
cd backend
uv run --locked python -m pytest -rs tests ../scripts/pylint_plugins/tests ../scripts/ci/tests
