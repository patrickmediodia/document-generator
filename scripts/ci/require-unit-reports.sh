#!/bin/bash
# Require both suites to pass and supply distinct coverage artifact IDs.
set -eu

if [[ "$PAGE" != success || "$BACKEND" != success ]]; then
  echo 'Both unit suites must pass. Check the page and backend jobs.' >&2
  exit 1
fi

if [[ ! "$PAGE_ID" =~ ^[1-9][0-9]*$ || ! "$BACKEND_ID" =~ ^[1-9][0-9]*$ || "$PAGE_ID" == "$BACKEND_ID" ]]; then
  echo 'Check that each unit job uploaded its own coverage report.' >&2
  exit 1
fi
