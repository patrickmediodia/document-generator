#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
uv run --project backend --locked python scripts/ci/check_noqa.py
uv run --project backend --locked python scripts/ci/check_test_scopes.py
uv run --project backend --locked python scripts/ci/check_shell.py
uv run --project backend --locked python scripts/ci/generate_api.py --check
npm --prefix frontend run check
cd backend
plugins=../scripts/pylint_plugins
checkers=../scripts/ci
converter=../converter
speed=../tests/speed
uv run --locked ruff check --config pyproject.toml . "$plugins" "$checkers" \
  "$converter" "$speed"
uv run --locked ruff format --config pyproject.toml --check . "$plugins" \
  "$checkers" "$converter" "$speed"
uv run --locked ruff check --config pyproject.toml --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 . "$plugins" "$checkers" \
  "$converter" "$speed"
# The speed scripts use the container checks.
export MYPYPATH="$checkers"
uv run --locked mypy app tests "$plugins" "$checkers" "$converter" "$speed"
PYTHONPATH="$PWD/../scripts:$PWD/$checkers" uv run --locked pylint \
  --load-plugins=pylint_plugins app tests "$plugins" "$checkers" \
  "$converter" "$speed"
