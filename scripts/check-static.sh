#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
npm --prefix frontend run check
cd backend
plugins=../scripts/pylint_plugins
uv run --locked ruff check --config pyproject.toml . "$plugins"
uv run --locked ruff format --config pyproject.toml --check . "$plugins"
uv run --locked mypy app tests "$plugins"
PYTHONPATH="$PWD/../scripts" uv run --locked pylint \
  --load-plugins=pylint_plugins app tests "$plugins"
