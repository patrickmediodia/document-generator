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
uv run --locked ruff format --config pyproject.toml --check . "$plugins" "$checkers"
uv run --locked ruff check --config pyproject.toml --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 . "$plugins" "$checkers"
uv run --locked ruff format --config pyproject.toml --check \
  --extension rules:python ../.codex/rules/*.rules
uv run --locked ruff check --config pyproject.toml \
  --config 'builtins = ["prefix_rule"]' --select E4,E7,E9,E501,F \
  --extension rules:python ../.codex/rules/*.rules
uv run --locked mypy app tests "$plugins" "$checkers"
PYTHONPATH="$PWD/../scripts" uv run --locked pylint \
  --load-plugins=pylint_plugins app tests "$plugins" "$checkers"
