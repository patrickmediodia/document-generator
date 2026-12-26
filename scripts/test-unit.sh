#!/bin/sh
# Runs the tests of the page and the backend, with coverage.
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
# A worker that measures coverage needs much memory, so their number is bounded.
npm --prefix frontend test -- --coverage --maxWorkers=4
cd backend
# A process for each processor of CI's computer. They share out the tests as
# they go, because the tests take very different times.
uv run --locked python -m pytest -rs --numprocesses=4 --dist=worksteal \
  --cov --cov-report=term \
  --cov-report=html --cov-report=json \
  api/tests ../scripts/pylint_plugins/tests ../scripts/ci/tests
