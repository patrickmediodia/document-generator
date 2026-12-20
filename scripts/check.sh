#!/bin/sh
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
npm --prefix frontend run check
cd backend
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked python -m pytest
