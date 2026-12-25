#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
npm --prefix frontend test -- --coverage
cd backend
uv run --locked python -m pytest -rs --cov --cov-report=term \
  --cov-report=html --cov-report=json \
  tests ../scripts/pylint_plugins/tests ../scripts/ci/tests
