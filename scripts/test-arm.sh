#!/bin/sh
# Runs the tests whose results depend on the processor. CI runs them on ARM.
set -eu

unset CDPATH
cd "$(dirname "$0")/../backend"
exec uv run --locked python -m pytest \
  api/tests/word/isolation/test_system_calls.py \
  api/tests/processing/test_checking.py \
  api/tests/processing/test_filling_process.py
