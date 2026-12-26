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
speed=../tests/speed
uv run --locked ruff check --config pyproject.toml . "$plugins" "$checkers" \
  "$speed"
# What may not import what, for the folders that have rules of their own.
uv run --locked ruff check --config word-imports.toml --select TID251 \
  api/app/word
uv run --locked ruff check --config converter-imports.toml --select TID251 \
  converter
uv run --locked ruff format --config pyproject.toml --check . "$plugins" \
  "$checkers" "$speed"
uv run --locked ruff check --config pyproject.toml --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 . "$plugins" "$checkers" \
  "$speed"
# The speed scripts use the container checks.
export MYPYPATH="$checkers"
uv run --locked mypy api/app api/tests "$plugins" "$checkers" converter \
  "$speed"
# Tests import the modules beside them by bare name, so Pylint searches every
# folder of tests.
test_folders="$(find api/tests converter/tests -name '*.py' \
  -exec dirname {} \; | sort -u | paste -sd: -)"
PYTHONPATH="$PWD/../scripts:$PWD/../scripts/ci:api:$test_folders" \
  uv run --locked pylint \
  --load-plugins=pylint_plugins api/app api/tests "$plugins" "$checkers" \
  converter "$speed"
