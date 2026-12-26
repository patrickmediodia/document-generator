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
uv run --locked ruff check --config pyproject.toml . "$plugins" "$checkers"
# What may not import what, for the folders that have rules of their own.
uv run --locked ruff check --config word-imports.toml --select TID251 \
  api/app/word
uv run --locked ruff check --config converter-imports.toml --select TID251 \
  converter
uv run --locked ruff format --config pyproject.toml --check . "$plugins" \
  "$checkers"
uv run --locked ruff check --config pyproject.toml --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 . "$plugins" "$checkers"
uv run --locked mypy api/app api/tests "$plugins" "$checkers" converter
# Pylint finds the tests' helper modules where pytest does.
helpers="$(uv run --locked python -c 'import tomllib
settings = tomllib.load(open("pyproject.toml", "rb"))
print(":".join(settings["tool"]["pytest"]["ini_options"]["pythonpath"]))')"
PYTHONPATH="$PWD/../scripts:$helpers" uv run --locked pylint \
  --load-plugins=pylint_plugins api/app api/tests "$plugins" "$checkers" \
  converter
