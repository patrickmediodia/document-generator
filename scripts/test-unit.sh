#!/bin/sh
# Runs the tests of the page and the backend, with coverage.
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
case "$#:${1-}" in
  0: | 1:page)
    # A worker measuring coverage needs much memory, so limit their number.
    npm --prefix frontend test -- --coverage --maxWorkers=4
    if [ "$#" -eq 1 ]; then
      exit 0
    fi
    ;;
  1:backend)
    export PYTHONPATH="$PWD/scripts/ci${PYTHONPATH:+:$PYTHONPATH}"
    set -- -p unit_diagnostics
    ;;
  2:backend)
    case "$2" in
      1/2 | 2/2) ;;
      *)
        echo 'Usage: ./scripts/test-unit.sh backend [1/2|2/2]' >&2
        exit 2
        ;;
    esac
    export PYTHONPATH="$PWD/scripts/ci${PYTHONPATH:+:$PYTHONPATH}"
    # Not a hidden file, which upload-artifact would leave out.
    export COVERAGE_FILE="$PWD/coverage/backend/coverage.data"
    set -- -p unit_diagnostics -p unit_shard --shard="$2" \
      --shard-lists="$PWD/coverage/backend"
    ;;
  *)
    echo 'Usage: ./scripts/test-unit.sh [page|backend [1/2|2/2]]' >&2
    exit 2
    ;;
esac

cd backend
# A process for each processor of CI's computer. They share out the tests as
# they go, because the tests take very different times.
uv run --locked python -m pytest "$@" -rs --numprocesses=4 --dist=worksteal \
  --cov --cov-report=term \
  --cov-report=html --cov-report=json \
  api/tests ../scripts/pylint_plugins/tests ../scripts/ci/tests
