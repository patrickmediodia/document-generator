#!/usr/bin/env bash
# Runs one measurement by its name: whole_app, page, growth or people. people
# takes the address of a running app. page needs Node.js 22.18 or later.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
readonly root
name="$1"
shift
if [[ "${name}" == page ]]; then
  # Playwright is among the browser tests' packages.
  exec node "${root}/tests/e2e/speed/page.ts" "$@"
fi
export PYTHONPATH="${root}/backend/api:${root}/tests/container"
exec uv run --project "${root}/backend" --locked \
  python "${root}/tests/speed/${name}.py" "$@"
