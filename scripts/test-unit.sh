#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
# A worker that measures coverage needs much memory, so their number is bounded.
npm --prefix frontend test -- --coverage --maxWorkers=4
cd backend
uv run --locked python -m pytest -rs --cov --cov-report=term \
  --cov-report=html --cov-report=json \
  tests ../scripts/pylint_plugins/tests ../scripts/ci/tests
