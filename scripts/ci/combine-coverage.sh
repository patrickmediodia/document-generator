#!/bin/bash
# Combines the backend's coverage from both shards into one set of reports.
set -euo pipefail

unset CDPATH
cd "$(dirname "$0")/../.."
shards="${PWD}/$1"
mkdir -p coverage/backend
cd backend

cover() {
  uv run --locked python -m coverage "$@"
}

cover combine "${shards}/1/.coverage" "${shards}/2/.coverage"
cover html
cover json
cover report
