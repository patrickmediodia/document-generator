#!/usr/bin/env bash
# Runs one measurement by its name: whole_app, page or growth.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
readonly root
name="$1"
shift
if [[ "${name}" == page ]]; then
  # Playwright is among the page's packages.
  exec node "${root}/frontend/tests/speed/page.ts" "$@"
fi
export PYTHONPATH="${root}/backend/api:${root}/scripts/ci"
exec uv run --project "${root}/backend" --locked \
  python "${root}/tests/speed/${name}.py" "$@"
