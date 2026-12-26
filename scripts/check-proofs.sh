#!/bin/sh
# Builds the Lean proof, checks it again and compares the app with the model.
# With a number, compares that many random documents of each kind from a new
# seed.
set -eu

unset CDPATH
cd "$(dirname "$0")/.."
unset FIELD_MODEL_DOCUMENTS
if [ "$#" -gt 0 ]; then
  export FIELD_MODEL_DOCUMENTS="$1"
fi
cd tests/proofs
lake build
# On many threads it takes gigabytes of memory, and longer.
LEAN_NUM_THREADS=1 lake env leanchecker FieldCodes
export FIELD_MODEL="${PWD}/.lake/build/bin/fieldcodes"
cd ../../backend
uv run --locked python -m pytest api/tests/word/rules/test_field_model.py -rsP
