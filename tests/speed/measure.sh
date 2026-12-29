#!/usr/bin/env bash
# Runs whole_app, page, capacity, growth or people. Only people takes an app
# address. The page and capacity measurements need Node.js 22.18 or later.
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
