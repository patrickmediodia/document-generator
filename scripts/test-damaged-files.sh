#!/bin/sh
# Tries many damaged files with numbers that no pull request tries: 200000, or
# DAMAGE_FILES of them, from the block of the CI run's number, or of 1.
set -eu

unset CDPATH
cd "$(dirname "$0")/../backend"
export DAMAGE_FILES="${DAMAGE_FILES:-200000}"
# No other run has these numbers. A failure says which one repeats it.
export DAMAGE_FIRST=$((${GITHUB_RUN_NUMBER:-1} * DAMAGE_FILES))
exec uv run --locked python -m pytest api/tests/word/test_damaged_uploads.py
